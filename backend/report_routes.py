"""Relatórios clínicos: correção de texto, rascunho do prontuário, ciclo de
vida (rascunho -> revisado -> finalizado -> adendo) e exportação em PDF.

Regras deste módulo:
- IA honesta: correção/rascunho usam LLM só se houver chave configurada
  (llm_provider); sem chave, motor local de regras / modelo estruturado
  preenchido apenas com dados reais do prontuário. A resposta sempre diz
  qual motor gerou (``engine``/``engine_label``/``model``). Nada é simulado.
- Rascunho gerado nunca inventa diagnóstico/conduta: faltas viram marcadores
  ``[preencher: ...]`` e a conduta é sempre marcador para o(a) fono.
- Finalizado é imutável: PUT/DELETE retornam 409; correções posteriores só
  via adendo. Revisar/finalizar/adendar é exclusivo do titular (doctor) e
  exige atestação explícita (``attestation: true``).
- Tudo escopado por clínica (tenant_filter) + permissão ``clinical`` +
  verificação de posse do paciente, como nas demais rotas clínicas.
"""
import html as html_lib
import io
import re
import uuid
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

import core
from core import (
    BRT_TZ, User, get_current_user, log_audit_access, require_doctor,
    require_permission, stamp_tenant, tenant_filter, verify_patient_ownership,
)
from llm_provider import llm_draft_report, llm_suggest_corrections
from text_correction import suggest_corrections

report_router = APIRouter()

STATUS_LABELS = {"draft": "Rascunho", "reviewed": "Revisado",
                 "finalized": "Finalizado"}
LOCAL_DRAFT_LABEL = "modelo estruturado local"
LOCAL_CORRECT_LABEL = "motor local de regras (sem IA)"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# HTML: sanitização + texto puro
# ---------------------------------------------------------------------------
_ALLOWED_TAGS = {"h1", "h2", "h3", "h4", "p", "br", "b", "strong", "i", "em",
                 "u", "s", "ul", "ol", "li", "blockquote", "span", "div"}
_VOID_TAGS = {"br"}
_ALLOWED_STYLE_PROPS = {"text-align", "font-size", "font-weight",
                        "font-style", "text-decoration", "line-height"}


def _clean_style(style: str) -> str:
    kept = []
    for decl in (style or "").split(";"):
        if ":" not in decl:
            continue
        prop, value = decl.split(":", 1)
        prop, value = prop.strip().lower(), value.strip().lower()
        if prop in _ALLOWED_STYLE_PROPS and re.fullmatch(
                r"[a-z0-9 .%\-]+", value):
            kept.append(f"{prop}: {value}")
    return "; ".join(kept)


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "iframe", "object", "embed"):
            self._skip_depth += 1
            return
        if self._skip_depth or tag not in _ALLOWED_TAGS:
            return
        style = _clean_style(dict(attrs).get("style", ""))
        attr = f' style="{html_lib.escape(style, quote=True)}"' if style else ""
        self.out.append(f"<{tag}{attr}>" + ("" if tag in _VOID_TAGS else ""))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "iframe", "object", "embed"):
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth or tag not in _ALLOWED_TAGS or tag in _VOID_TAGS:
            return
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if not self._skip_depth:
            self.out.append(html_lib.escape(data))


def sanitize_html(content_html: str) -> str:
    parser = _Sanitizer()
    parser.feed(content_html or "")
    parser.close()
    return "".join(parser.out).strip()


class _TextExtractor(HTMLParser):
    _BLOCK = {"p", "div", "h1", "h2", "h3", "h4", "li", "blockquote", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self._BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self._BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(content_html: str) -> str:
    parser = _TextExtractor()
    parser.feed(content_html or "")
    parser.close()
    text = "".join(parser.parts)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return "\n".join(line.strip() for line in text.split("\n")).strip()


def text_to_html(text: str) -> str:
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text or "") if p.strip()]
    return "".join(
        f"<p>{html_lib.escape(p).replace(chr(10), '<br>')}</p>"
        for p in paragraphs)


def normalize_content(content_html: Optional[str], content_text: Optional[str],
                      legacy_content: Optional[str]) -> (str, str):
    """Aceita content_html/content_text novos ou o `content` legado."""
    raw_html = content_html
    if raw_html is None and legacy_content:
        raw_html = (legacy_content if "<" in legacy_content
                    else text_to_html(legacy_content))
    if raw_html is None and content_text:
        raw_html = text_to_html(content_text)
    clean_html = sanitize_html(raw_html or "")
    plain = (content_text or "").strip() or html_to_text(clean_html)
    return clean_html, plain


# ---------------------------------------------------------------------------
# PDF (reportlab): conversor HTML simples -> flowables
# ---------------------------------------------------------------------------
def _pdf_safe(text: str) -> str:
    # Helvetica (WinAnsi) cobre acentos do pt-BR; descarta o resto (emoji etc.)
    return text.encode("cp1252", "ignore").decode("cp1252")


class _PdfBuilder(HTMLParser):
    """h1-h4/p/div/blockquote/li viram Paragraph; b/i/u/span inline."""

    _BLOCK_SIZES = {"h1": 17, "h2": 14, "h3": 12, "h4": 11, "p": 11,
                    "div": 11, "blockquote": 11, "li": 11}

    def __init__(self, styles):
        super().__init__(convert_charrefs=True)
        self.styles = styles
        self.flowables = []
        self._stack: List[dict] = []   # blocos abertos
        self._list_stack: List[dict] = []
        self._inline: List[str] = []   # tags inline abertas no bloco atual

    # -- helpers --
    def _block_style(self, tag, attrs):
        from reportlab.lib.enums import (TA_CENTER, TA_JUSTIFY, TA_LEFT,
                                         TA_RIGHT)
        from reportlab.lib.styles import ParagraphStyle
        align = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT,
                 "justify": TA_JUSTIFY}
        style_attr = dict(attrs).get("style", "")
        alignment = TA_JUSTIFY if tag == "p" else TA_LEFT
        font_size = self._BLOCK_SIZES.get(tag, 11)
        for decl in style_attr.split(";"):
            if ":" not in decl:
                continue
            prop, value = [p.strip().lower() for p in decl.split(":", 1)]
            if prop == "text-align" and value in align:
                alignment = align[value]
            elif prop == "font-size":
                m = re.match(r"([\d.]+)\s*(px|pt)?", value)
                if m:
                    size = float(m.group(1))
                    font_size = size * 0.75 if m.group(2) == "px" else size
        return ParagraphStyle(
            f"blk-{tag}-{len(self.flowables)}", parent=self.styles["Normal"],
            fontName="Helvetica-Bold" if tag in ("h1", "h2", "h3", "h4")
            else "Helvetica",
            fontSize=font_size, leading=font_size * 1.45,
            alignment=alignment,
            leftIndent=18 if tag in ("li", "blockquote") else 0,
            spaceBefore=10 if tag in ("h1", "h2", "h3") else 2,
            spaceAfter=6 if tag in ("h1", "h2", "h3", "p") else 2)

    def _flush(self):
        if not self._stack:
            return
        block = self._stack.pop()
        markup = "".join(block["parts"]).strip()
        if not markup:
            return
        if block["tag"] == "li":
            lst = self._list_stack[-1] if self._list_stack else {"kind": "ul", "n": 0}
            if lst["kind"] == "ol":
                lst["n"] += 1
                markup = f"{lst['n']}. {markup}"
            else:
                markup = f"• {markup}"
        from reportlab.platypus import Paragraph
        try:
            self.flowables.append(Paragraph(markup, block["style"]))
        except Exception:
            plain = re.sub(r"<[^>]+>", "", markup)
            self.flowables.append(Paragraph(html_lib.escape(plain),
                                            block["style"]))

    # -- parser events --
    def handle_starttag(self, tag, attrs):
        if tag in ("ul", "ol"):
            self._list_stack.append({"kind": tag, "n": 0})
            return
        if tag in self._BLOCK_SIZES:
            if self._stack and self._stack[-1]["tag"] in ("p", "div", "li"):
                self._flush()
            self._stack.append({"tag": tag, "parts": [],
                                "style": self._block_style(tag, attrs)})
            return
        if not self._stack:
            self._stack.append({"tag": "p", "parts": [],
                                "style": self._block_style("p", [])})
        parts = self._stack[-1]["parts"]
        if tag in ("b", "strong"):
            parts.append("<b>"); self._inline.append("</b>")
        elif tag in ("i", "em"):
            parts.append("<i>"); self._inline.append("</i>")
        elif tag == "u":
            parts.append("<u>"); self._inline.append("</u>")
        elif tag == "br":
            parts.append("<br/>")
        elif tag == "span":
            style_attr = dict(attrs).get("style", "")
            m = re.search(r"font-size:\s*([\d.]+)\s*(px|pt)?", style_attr)
            if m:
                size = float(m.group(1)) * (0.75 if m.group(2) == "px" else 1)
                parts.append(f'<font size="{size:.1f}">')
                self._inline.append("</font>")
            else:
                self._inline.append("")

    def handle_endtag(self, tag):
        if tag in ("ul", "ol"):
            if self._list_stack:
                self._list_stack.pop()
            return
        if tag in self._BLOCK_SIZES:
            # fecha inlines pendentes do bloco
            while self._inline:
                closer = self._inline.pop()
                if closer and self._stack:
                    self._stack[-1]["parts"].append(closer)
            if self._stack and self._stack[-1]["tag"] == tag:
                self._flush()
            return
        if self._inline:
            closer = self._inline.pop()
            if closer and self._stack:
                self._stack[-1]["parts"].append(closer)

    def handle_data(self, data):
        if not data.strip() and not self._stack:
            return
        if not self._stack:
            if not data.strip():
                return
            self._stack.append({"tag": "p", "parts": [],
                                "style": self._block_style("p", [])})
        self._stack[-1]["parts"].append(
            html_lib.escape(_pdf_safe(data)))


def html_to_flowables(content_html: str, styles) -> list:
    builder = _PdfBuilder(styles)
    builder.feed(sanitize_html(content_html))
    builder.close()
    while builder._stack:
        builder._flush()
    return builder.flowables


def build_report_pdf(*, title: str, content_html: str, patient_name: str,
                     status: str, report_date: str,
                     addenda: Optional[List[dict]] = None) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    finalized = status == "finalized"
    status_label = STATUS_LABELS.get(status, status)
    buffer = io.BytesIO()

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#666666"))
        footer = (f"{_pdf_safe(patient_name)} · {_pdf_safe(title)} · "
                  f"{report_date} · {status_label}")
        if not finalized:
            footer += " · Rascunho — não finalizado"
        canvas.drawString(doc.leftMargin, 28, _pdf_safe(footer)[:130])
        canvas.drawRightString(A4[0] - doc.rightMargin, 28,
                               f"Página {doc.page}")
        if not finalized:
            canvas.setFillColor(colors.HexColor("#D9534F"))
            canvas.setFont("Helvetica-Bold", 42)
            try:
                canvas.setFillAlpha(0.10)
            except Exception:
                pass
            canvas.translate(A4[0] / 2, A4[1] / 2)
            canvas.rotate(35)
            canvas.drawCentredString(0, 0, _pdf_safe("RASCUNHO — NÃO FINALIZADO"))
        canvas.restoreState()

    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=48,
                            bottomMargin=48, leftMargin=56, rightMargin=56,
                            title=_pdf_safe(title))
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("rep-title", parent=styles["Normal"],
                                 fontName="Helvetica-Bold", fontSize=17,
                                 leading=22, spaceAfter=8)
    meta_style = ParagraphStyle("rep-meta", parent=styles["Normal"],
                                fontName="Helvetica", fontSize=10.5,
                                leading=15, textColor=colors.HexColor("#333333"))
    story = [
        Paragraph(html_lib.escape(_pdf_safe(title)), title_style),
        Paragraph(f"<b>Paciente:</b> {html_lib.escape(_pdf_safe(patient_name))}",
                  meta_style),
        Paragraph(f"<b>Data:</b> {html_lib.escape(report_date)} &nbsp; "
                  f"<b>Status:</b> {html_lib.escape(status_label)}"
                  + ("" if finalized else " (rascunho — não finalizado)"),
                  meta_style),
        Spacer(1, 14),
    ]
    story.extend(html_to_flowables(content_html, styles))
    for addendum in addenda or []:
        story.append(Spacer(1, 14))
        at = str(addendum.get("at") or "")[:10]
        author = addendum.get("author_name") or addendum.get("author") or ""
        story.append(Paragraph(
            f"<b>Adendo</b> — {html_lib.escape(_pdf_safe(str(author)))} · "
            f"{html_lib.escape(at)}", meta_style))
        story.extend(html_to_flowables(
            addendum.get("content_html") or text_to_html(addendum.get("text", "")),
            styles))
    if not story[4:]:
        story.append(Paragraph("[sem conteúdo]", meta_style))
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return buffer.getvalue()


def _pdf_response(pdf: bytes, title: str) -> Response:
    filename = re.sub(r"[^A-Za-z0-9_-]+", "_", title or "relatorio").strip("_")
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{filename or "relatorio"}.pdf"'})


# ---------------------------------------------------------------------------
# Rascunho a partir do prontuário (somente dados reais)
# ---------------------------------------------------------------------------
_FORMAT_TITLES = {
    "relatorio": "Relatório fonoaudiológico",
    "relatório": "Relatório fonoaudiológico",
    "parecer": "Parecer fonoaudiológico",
    "declaracao": "Declaração",
    "declaração": "Declaração",
    "encaminhamento": "Encaminhamento",
    "evolucao": "Relatório de evolução fonoaudiológica",
    "evolução": "Relatório de evolução fonoaudiológica",
    "avaliacao": "Relatório de avaliação fonoaudiológica",
    "avaliação": "Relatório de avaliação fonoaudiológica",
}


def _esc(value: Any) -> str:
    return html_lib.escape(str(value))


def _age_from_birth_date(birth_date: Optional[str]) -> Optional[int]:
    try:
        born = date.fromisoformat(str(birth_date)[:10])
    except (ValueError, TypeError):
        return None
    today = datetime.now(BRT_TZ).date()
    return today.year - born.year - ((today.month, today.day)
                                     < (born.month, born.day))


def _fmt_date(value: Any) -> str:
    raw = str(value or "")[:10]
    try:
        return date.fromisoformat(raw).strftime("%d/%m/%Y")
    except ValueError:
        return raw


async def collect_record_data(user: User, patient: dict) -> (dict, List[str]):
    """Dados estruturados do prontuário + descrição das fontes usadas.

    Só lê coleções da própria clínica (tenant_filter) e só campos clínicos
    relevantes — nada de notas privadas, financeiro ou dados de contato.
    """
    patient_id = patient["patient_id"]
    sources: List[str] = []
    data: Dict[str, Any] = {"paciente": {}, "evolucoes_soap": [],
                            "protocolos": [], "plano_terapeutico": None,
                            "anamneses": []}

    p = data["paciente"]
    if patient.get("name"):
        p["nome"] = patient["name"]
    if patient.get("birth_date"):
        p["data_nascimento"] = patient["birth_date"]
        age = _age_from_birth_date(patient["birth_date"])
        if age is not None:
            p["idade_anos"] = age
    if patient.get("chief_complaint"):
        p["queixa_principal"] = patient["chief_complaint"]
    if patient.get("otorrhoea_diagnosis"):
        p["diagnostico_otorrinolaringologico_registrado"] = \
            patient["otorrhoea_diagnosis"]
    if patient.get("profession_vocal_demand"):
        p["demanda_vocal_profissional"] = patient["profession_vocal_demand"]
    sources.append("Cadastro do paciente (nome"
                   + (", data de nascimento" if p.get("data_nascimento") else "")
                   + (", queixa principal" if p.get("queixa_principal") else "")
                   + ")")

    records = await core.db.records.find(
        tenant_filter(user, {"patient_id": patient_id})
    ).sort("session_date", 1).to_list(100)
    for r in records[-15:]:  # últimas 15 evoluções, em ordem cronológica
        entry = {"data": r.get("session_date"),
                 "presenca": r.get("attendance") or "presente"}
        for field, label in (("subjective", "subjetivo"),
                             ("objective", "objetivo"),
                             ("assessment", "avaliacao"),
                             ("plan", "plano"),
                             ("absence_reason", "motivo_falta")):
            if r.get(field):
                entry[label] = r[field]
        data["evolucoes_soap"].append(entry)
    if data["evolucoes_soap"]:
        dates = [e["data"] for e in data["evolucoes_soap"] if e.get("data")]
        sources.append(
            f"Evoluções SOAP: {len(data['evolucoes_soap'])} registro(s)"
            + (f" de {_fmt_date(dates[0])} a {_fmt_date(dates[-1])}"
               if dates else ""))

    protocols = await core.db.protocols.find(
        tenant_filter(user, {"patient_id": patient_id})).to_list(50)
    for proto in protocols:
        entry = {"protocolo": proto.get("protocol_key"),
                 "data": proto.get("date"), "escore": proto.get("score")}
        if proto.get("summary"):
            entry["resumo"] = proto["summary"]
        if proto.get("domains"):
            entry["dominios"] = proto["domains"]
        data["protocolos"].append(entry)
    if data["protocolos"]:
        sources.append("Protocolos registrados: " + ", ".join(
            f"{e['protocolo']} ({_fmt_date(e['data'])})"
            for e in data["protocolos"]))

    plans = await core.db.therapeutic_plans.find(
        tenant_filter(user, {"patient_id": patient_id})
    ).sort("created_at", -1).to_list(10)
    plan = next((pl for pl in plans if pl.get("status") == "active"),
                plans[0] if plans else None)
    if plan:
        goals = await core.db.therapeutic_goals.find(
            tenant_filter(user, {"plan_id": plan["plan_id"]})
        ).sort("created_at", 1).to_list(100)
        data["plano_terapeutico"] = {
            "titulo": plan.get("title"), "status": plan.get("status"),
            "inicio": plan.get("start_date"),
            "reavaliacao_prevista": plan.get("reassessment_date"),
            "criterio_alta": plan.get("discharge_criterion"),
            "objetivos": [{
                "descricao": g.get("description"), "prazo": g.get("term"),
                "linha_base": g.get("baseline"),
                "criterio_meta": g.get("target_criterion"),
                "data_limite": g.get("deadline"), "status": g.get("status"),
                "notas_progresso": g.get("progress_notes"),
            } for g in goals],
        }
        sources.append(
            f"Plano terapêutico ({plan.get('status') or 'sem status'}) "
            f"com {len(goals)} objetivo(s)")

    anamneses = await core.db.anamneses.find(
        tenant_filter(user, {"patient_id": patient_id})
    ).sort("created_at", -1).to_list(20)
    for ana in anamneses:
        answers = {k: v for k, v in (ana.get("answers") or {}).items()
                   if v not in (None, "", [], {})}
        data["anamneses"].append({"area": ana.get("area"),
                                  "status": ana.get("status"),
                                  "respostas": answers})
    if data["anamneses"]:
        sources.append("Anamnese: " + ", ".join(
            f"{a['area']} ({a['status']})" for a in data["anamneses"]))

    return data, sources


def build_structured_draft(data: dict, report_format: str,
                           user: User) -> (str, str):
    """Modelo estruturado local: preenche só dados reais; o resto é
    marcador [preencher: ...]. Conduta/conclusão nunca é gerada."""
    patient = data["paciente"]
    base_title = _FORMAT_TITLES.get((report_format or "").strip().lower(),
                                    "Relatório fonoaudiológico")
    title = f"{base_title} — {patient.get('nome') or 'Paciente'}"
    parts: List[str] = [f"<h2>{_esc(base_title)}</h2>"]

    parts.append("<h3>Identificação</h3>")
    ident = []
    ident.append(f"<strong>Paciente:</strong> "
                 f"{_esc(patient.get('nome') or '[preencher: nome do paciente]')}")
    if patient.get("data_nascimento"):
        line = (f"<strong>Data de nascimento:</strong> "
                f"{_esc(_fmt_date(patient['data_nascimento']))}")
        if patient.get("idade_anos") is not None:
            line += f" ({patient['idade_anos']} anos)"
        ident.append(line)
    else:
        ident.append("[preencher: data de nascimento]")
    if patient.get("demanda_vocal_profissional"):
        ident.append("<strong>Demanda vocal/profissional:</strong> "
                     f"{_esc(patient['demanda_vocal_profissional'])}")
    ident.append(f"<strong>Data do relatório:</strong> "
                 f"{datetime.now(BRT_TZ).strftime('%d/%m/%Y')}")
    parts.append("".join(f"<p>{line}</p>" for line in ident))

    parts.append("<h3>Queixa principal</h3>")
    if patient.get("queixa_principal"):
        parts.append(f"<p>{_esc(patient['queixa_principal'])}</p>")
    else:
        parts.append("<p>[preencher: queixa principal relatada]</p>")
    if patient.get("diagnostico_otorrinolaringologico_registrado"):
        parts.append(
            "<p><strong>Diagnóstico otorrinolaringológico registrado no "
            f"prontuário:</strong> "
            f"{_esc(patient['diagnostico_otorrinolaringologico_registrado'])}</p>")

    parts.append("<h3>Histórico (anamnese)</h3>")
    if data["anamneses"]:
        for ana in data["anamneses"]:
            parts.append(f"<p><strong>Anamnese — {_esc(ana['area'])} "
                         f"({_esc(ana['status'])}):</strong></p>")
            if ana["respostas"]:
                items = "".join(
                    f"<li><strong>{_esc(k.replace('_', ' '))}:</strong> "
                    f"{_esc(v)}</li>"
                    for k, v in ana["respostas"].items())
                parts.append(f"<ul>{items}</ul>")
            else:
                parts.append("<p>[preencher: respostas da anamnese]</p>")
    else:
        parts.append("<p>[preencher: histórico clínico / anamnese — "
                     "nenhuma anamnese registrada no prontuário]</p>")

    parts.append("<h3>Evolução nas sessões (SOAP)</h3>")
    if data["evolucoes_soap"]:
        for entry in data["evolucoes_soap"]:
            head = _fmt_date(entry.get("data")) or "[sem data]"
            if entry.get("presenca") == "falta":
                parts.append(f"<p><strong>{_esc(head)} — falta.</strong> "
                             f"{_esc(entry.get('motivo_falta') or '')}</p>")
                continue
            lines = [f"<strong>{_esc(head)}</strong>"]
            for field, label in (("subjetivo", "S"), ("objetivo", "O"),
                                 ("avaliacao", "A"), ("plano", "P")):
                if entry.get(field):
                    lines.append(f"<strong>{label}:</strong> "
                                 f"{_esc(entry[field])}")
            parts.append("<p>" + "<br>".join(lines) + "</p>")
    else:
        parts.append("<p>[preencher: evolução das sessões — nenhuma "
                     "evolução SOAP registrada no prontuário]</p>")

    parts.append("<h3>Protocolos aplicados</h3>")
    if data["protocolos"]:
        items = []
        for proto in data["protocolos"]:
            line = f"<strong>{_esc(str(proto['protocolo']).upper())}</strong>"
            if proto.get("data"):
                line += f" ({_esc(_fmt_date(proto['data']))})"
            if proto.get("escore") is not None:
                line += f" — escore: {_esc(proto['escore'])}"
            if proto.get("resumo"):
                line += f" — {_esc(proto['resumo'])}"
            items.append(f"<li>{line}</li>")
        parts.append("<ul>" + "".join(items) + "</ul>")
    else:
        parts.append("<p>[preencher: protocolos aplicados e resultados — "
                     "nenhum protocolo registrado no prontuário]</p>")

    parts.append("<h3>Plano terapêutico</h3>")
    plan = data["plano_terapeutico"]
    if plan:
        if plan.get("titulo"):
            parts.append(f"<p><strong>{_esc(plan['titulo'])}</strong></p>")
        meta = []
        if plan.get("inicio"):
            meta.append(f"Início: {_fmt_date(plan['inicio'])}")
        if plan.get("reavaliacao_prevista"):
            meta.append("Reavaliação prevista: "
                        f"{_fmt_date(plan['reavaliacao_prevista'])}")
        if plan.get("status"):
            meta.append(f"Status: {plan['status']}")
        if meta:
            parts.append(f"<p>{_esc(' · '.join(meta))}</p>")
        if plan["objetivos"]:
            items = []
            for goal in plan["objetivos"]:
                line = _esc(goal.get("descricao") or "")
                details = []
                if goal.get("linha_base"):
                    details.append(f"linha de base: {goal['linha_base']}")
                if goal.get("criterio_meta"):
                    details.append(f"meta: {goal['criterio_meta']}")
                if goal.get("status"):
                    details.append(f"status: {goal['status']}")
                if details:
                    line += f" ({_esc('; '.join(details))})"
                items.append(f"<li>{line}</li>")
            parts.append("<ul>" + "".join(items) + "</ul>")
        else:
            parts.append("<p>[preencher: objetivos terapêuticos]</p>")
        if plan.get("criterio_alta"):
            parts.append("<p><strong>Critério de alta registrado:</strong> "
                         f"{_esc(plan['criterio_alta'])}</p>")
    else:
        parts.append("<p>[preencher: plano terapêutico e objetivos — "
                     "nenhum plano registrado no prontuário]</p>")

    parts.append("<h3>Conclusão e conduta</h3>")
    parts.append("<p>[preencher: conclusão e conduta do(a) "
                 "fonoaudiólogo(a)]</p>")

    parts.append("<h3>Assinatura</h3>")
    professional = user.professional_name or user.name
    crfa = ""
    if user.crfa_number:
        crfa = f" — CRFa {user.crfa_number}"
        if user.crfa_state:
            crfa += f"/{user.crfa_state}"
    if professional:
        parts.append(f"<p>{_esc(professional)}{_esc(crfa)}</p>")
    else:
        parts.append("<p>[preencher: nome e registro profissional (CRFa)]</p>")

    return title, sanitize_html("".join(parts))


# ---------------------------------------------------------------------------
# Modelos de entrada
# ---------------------------------------------------------------------------
class CorrectRequest(BaseModel):
    text: str = Field(max_length=50000)
    mode: Literal["ortografia", "reescrita"] = "ortografia"


class DraftRequest(BaseModel):
    patient_id: str
    format: str = "relatorio"
    instructions: Optional[str] = Field(default=None, max_length=2000)


class ReportUpsert(BaseModel):
    patient_id: str
    title: str = Field(min_length=1, max_length=300)
    content_html: Optional[str] = Field(default=None, max_length=500000)
    content_text: Optional[str] = Field(default=None, max_length=200000)
    content: Optional[str] = Field(default=None, max_length=500000)  # legado
    format: str = "relatorio"
    status: Optional[str] = None
    origin: Literal["manual", "ia_rascunho"] = "manual"
    ai_engine: Optional[str] = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O título do relatório é obrigatório.")
        return value


class AttestationRequest(BaseModel):
    attestation: bool = False


class AddendumRequest(BaseModel):
    content_html: Optional[str] = Field(default=None, max_length=200000)
    content_text: Optional[str] = Field(default=None, max_length=100000)


class ExportUnsavedRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    content_html: str = Field(max_length=500000)
    patient_id: str


# ---------------------------------------------------------------------------
# Visão / ciclo de vida
# ---------------------------------------------------------------------------
def report_view(doc: dict, *, detail: bool = False) -> dict:
    """Normaliza leitura: legado status 'final' -> 'finalized', content ->
    content_html/content_text; expõe version_count e contagem de adendos."""
    view = dict(doc)
    view.pop("_id", None)
    status = view.get("status") or "draft"
    view["status"] = "finalized" if status == "final" else status
    if not view.get("content_html"):
        content_html, content_text = normalize_content(
            None, view.get("content_text"), view.get("content"))
        view["content_html"] = content_html
        view.setdefault("content_text", content_text)
    if not view.get("content_text"):
        view["content_text"] = html_to_text(view["content_html"])
    view["content"] = view["content_html"]  # compat. com frontend legado
    view.setdefault("origin", "manual")
    view.setdefault("ai_engine", None)
    view.setdefault("format", "relatorio")
    view.setdefault("addenda", [])
    versions = view.get("versions") or []
    view["version_count"] = len(versions)
    view["addenda_count"] = len(view["addenda"])
    if not detail:
        view.pop("versions", None)
    else:
        view["versions"] = versions
    return view


def _version_entry(version: int, user: User, status: str,
                   content_html: str) -> dict:
    return {"version": version, "saved_at": _now_iso(),
            "saved_by": user.user_id, "saved_by_name": user.name,
            "status": status, "content_html": content_html}


def _reject_direct_status(status: Optional[str]) -> None:
    """Revisado/finalizado só pelos endpoints com atestação do titular."""
    if status in ("reviewed", "finalized", "final"):
        raise HTTPException(
            status_code=409,
            detail=("Um relatório não pode ser salvo diretamente como "
                    "revisado/finalizado. Salve como rascunho e use os "
                    "endpoints de revisão e finalização (com atestação do "
                    "titular)."))
    if status not in (None, "draft"):
        raise HTTPException(status_code=422,
                            detail=f"Status inválido: {status!r}. "
                                   "Use 'draft' ao salvar.")


async def _get_report(user: User, report_id: str) -> dict:
    doc = await core.db.reports.find_one(
        tenant_filter(user, {"report_id": report_id}))
    if not doc:
        raise HTTPException(status_code=404,
                            detail="Relatório não encontrado.")
    return doc


def _require_attestation(payload: AttestationRequest) -> None:
    if payload.attestation is not True:
        raise HTTPException(
            status_code=422,
            detail=("Atestação obrigatória: confirme (attestation=true) que "
                    "você revisou o conteúdo e assume a responsabilidade "
                    "profissional pelo relatório."))


# ---------------------------------------------------------------------------
# Correção de texto e rascunho do prontuário
# ---------------------------------------------------------------------------
@report_router.post("/reports/correct")
async def correct_text(payload: CorrectRequest,
                       user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    llm_result = await llm_suggest_corrections(payload.text, payload.mode)
    if llm_result is not None:
        suggestions, model = llm_result
        return {"engine": "llm", "engine_label": f"LLM ({model})",
                "model": model, "mode": payload.mode,
                "suggestions": suggestions}
    return {"engine": "local", "engine_label": LOCAL_CORRECT_LABEL,
            "model": None, "mode": payload.mode,
            "suggestions": suggest_corrections(payload.text, payload.mode)}


@report_router.post("/reports/draft-from-record")
async def draft_from_record(payload: DraftRequest,
                            user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    patient = await verify_patient_ownership(payload.patient_id, user)
    data, sources = await collect_record_data(user, patient)

    llm_result = await llm_draft_report(data, payload.format,
                                        payload.instructions)
    if llm_result is not None:
        title, content_html, model = llm_result
        content_html = sanitize_html(content_html)
        engine, engine_label = "llm", f"LLM ({model})"
        instructions_applied = bool(payload.instructions)
    else:
        title, content_html = build_structured_draft(data, payload.format,
                                                     user)
        model = None
        engine, engine_label = "local", LOCAL_DRAFT_LABEL
        instructions_applied = False

    await log_audit_access(
        user, "RELATORIO_RASCUNHO_GERADO", payload.patient_id,
        custom_description=(
            f"Gerou rascunho de relatório a partir do prontuário "
            f"(motor: {engine_label})."))
    return {"title": title, "content_html": content_html,
            "content_text": html_to_text(content_html),
            "engine": engine, "engine_label": engine_label, "model": model,
            "origin": "ia_rascunho", "ai_engine": engine_label,
            "format": payload.format, "patient_id": payload.patient_id,
            "sources": sources,
            "instructions_applied": instructions_applied}


# ---------------------------------------------------------------------------
# CRUD + ciclo de vida
# ---------------------------------------------------------------------------
@report_router.post("/reports", status_code=201)
async def create_report(payload: ReportUpsert,
                        user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    await verify_patient_ownership(payload.patient_id, user)
    _reject_direct_status(payload.status)
    content_html, content_text = normalize_content(
        payload.content_html, payload.content_text, payload.content)
    now = _now_iso()
    doc = {
        "report_id": f"rep_{uuid.uuid4().hex[:12]}",
        "patient_id": payload.patient_id, "title": payload.title,
        "content_html": content_html, "content_text": content_text,
        "content": content_html, "format": payload.format,
        "status": "draft", "origin": payload.origin,
        "ai_engine": payload.ai_engine if payload.origin == "ia_rascunho"
        else None,
        "date": datetime.now(BRT_TZ).date().isoformat(),
        "created_at": now, "updated_at": now,
        "created_by": user.user_id, "author_user_id": user.user_id,
        "reviewed_by": None, "reviewed_at": None,
        "finalized_by": None, "finalized_at": None,
        "versions": [_version_entry(1, user, "draft", content_html)],
        "addenda": [],
    }
    stamp_tenant(doc, user)
    await core.db.reports.insert_one(doc)
    await log_audit_access(
        user, "RELATORIO_CRIADO", payload.patient_id,
        custom_description=f"Criou o relatório '{payload.title}' (rascunho).")
    return report_view(doc, detail=True)


@report_router.put("/reports/{report_id}")
async def update_report(report_id: str, payload: ReportUpsert,
                        user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await _get_report(user, report_id)
    await verify_patient_ownership(doc["patient_id"], user)
    if payload.patient_id != doc["patient_id"]:
        raise HTTPException(
            status_code=422,
            detail="O paciente de um relatório não pode ser alterado.")
    current = report_view(doc, detail=True)
    if current["status"] == "finalized":
        raise HTTPException(
            status_code=409,
            detail=("Relatório finalizado é imutável e não pode ser "
                    "editado. Registre correções como adendo."))
    _reject_direct_status(payload.status)
    content_html, content_text = normalize_content(
        payload.content_html, payload.content_text, payload.content)

    # Editar conteúdo de relatório já revisado invalida a revisão.
    changed = (content_html != current["content_html"]
               or payload.title != current["title"])
    status = current["status"]
    updates: Dict[str, Any] = {
        "title": payload.title, "content_html": content_html,
        "content_text": content_text, "content": content_html,
        "format": payload.format, "updated_at": _now_iso(),
        "date": datetime.now(BRT_TZ).date().isoformat(),
    }
    if status == "reviewed" and changed:
        status = "draft"
        updates.update({"status": "draft", "reviewed_by": None,
                        "reviewed_by_name": None, "reviewed_at": None})
    versions = list(current["versions"])
    versions.append(_version_entry(len(versions) + 1, user, status,
                                   content_html))
    updates["versions"] = versions
    await core.db.reports.update_one(
        tenant_filter(user, {"report_id": report_id}), {"$set": updates})
    doc.update(updates)
    return report_view(doc, detail=True)


@report_router.get("/reports")
async def list_reports(patient_id: Optional[str] = None,
                       user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    if patient_id:
        await verify_patient_ownership(patient_id, user)
    query = tenant_filter(user, {"patient_id": patient_id}
                          if patient_id else None)
    docs = await core.db.reports.find(query).sort("created_at", -1).to_list(200)
    return [report_view(d) for d in docs]


@report_router.get("/reports/{report_id}")
async def get_report(report_id: str,
                     user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await _get_report(user, report_id)
    await verify_patient_ownership(doc["patient_id"], user)
    return report_view(doc, detail=True)


@report_router.delete("/reports/{report_id}")
async def delete_report(report_id: str,
                        user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await _get_report(user, report_id)
    if report_view(doc)["status"] == "finalized":
        raise HTTPException(
            status_code=409,
            detail=("Relatório finalizado não pode ser excluído "
                    "(prontuário é documento legal)."))
    await core.db.reports.delete_one(
        tenant_filter(user, {"report_id": report_id}))
    await log_audit_access(
        user, "RELATORIO_EXCLUIDO", doc["patient_id"],
        custom_description=f"Excluiu o relatório '{doc.get('title')}'.")
    return {"ok": True, "msg": "Relatório deletado com sucesso"}


@report_router.post("/reports/{report_id}/review")
async def review_report(report_id: str, payload: AttestationRequest,
                        user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    require_doctor(user)
    _require_attestation(payload)
    doc = await _get_report(user, report_id)
    await verify_patient_ownership(doc["patient_id"], user)
    current = report_view(doc, detail=True)
    if current["status"] == "finalized":
        raise HTTPException(status_code=409,
                            detail="Relatório já finalizado não pode ser "
                                   "revisado novamente.")
    if current["status"] == "reviewed":
        return current  # idempotente
    versions = list(current["versions"])
    versions.append(_version_entry(len(versions) + 1, user, "reviewed",
                                   current["content_html"]))
    updates = {"status": "reviewed", "reviewed_by": user.user_id,
               "reviewed_by_name": user.name, "reviewed_at": _now_iso(),
               "updated_at": _now_iso(), "versions": versions}
    await core.db.reports.update_one(
        tenant_filter(user, {"report_id": report_id}), {"$set": updates})
    doc.update(updates)
    await log_audit_access(
        user, "RELATORIO_REVISADO", doc["patient_id"],
        custom_description=(f"Revisou e atestou o relatório "
                            f"'{doc.get('title')}'."))
    return report_view(doc, detail=True)


@report_router.post("/reports/{report_id}/finalize")
async def finalize_report(report_id: str, payload: AttestationRequest,
                          user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    require_doctor(user)
    _require_attestation(payload)
    doc = await _get_report(user, report_id)
    await verify_patient_ownership(doc["patient_id"], user)
    current = report_view(doc, detail=True)
    if current["status"] != "reviewed":
        raise HTTPException(
            status_code=409,
            detail=("Só é possível finalizar um relatório revisado "
                    f"(status atual: {STATUS_LABELS.get(current['status'], current['status'])}). "
                    "Revise e ateste antes de finalizar."))
    versions = list(current["versions"])
    versions.append(_version_entry(len(versions) + 1, user, "finalized",
                                   current["content_html"]))
    updates = {"status": "finalized", "finalized_by": user.user_id,
               "finalized_by_name": user.name, "finalized_at": _now_iso(),
               "updated_at": _now_iso(), "versions": versions}
    await core.db.reports.update_one(
        tenant_filter(user, {"report_id": report_id}), {"$set": updates})
    doc.update(updates)
    await log_audit_access(
        user, "RELATORIO_FINALIZADO", doc["patient_id"],
        custom_description=(f"Finalizou e atestou o relatório "
                            f"'{doc.get('title')}' (imutável a partir daqui)."))
    return report_view(doc, detail=True)


@report_router.post("/reports/{report_id}/addendum", status_code=201)
async def add_addendum(report_id: str, payload: AddendumRequest,
                       user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    require_doctor(user)
    doc = await _get_report(user, report_id)
    await verify_patient_ownership(doc["patient_id"], user)
    current = report_view(doc, detail=True)
    if current["status"] != "finalized":
        raise HTTPException(
            status_code=409,
            detail=("Adendo só pode ser registrado em relatório finalizado. "
                    "Relatório em rascunho/revisão deve ser editado "
                    "diretamente."))
    content_html, content_text = normalize_content(
        payload.content_html, payload.content_text, None)
    if not content_text:
        raise HTTPException(status_code=422,
                            detail="O adendo não pode ser vazio.")
    addendum = {"addendum_id": f"add_{uuid.uuid4().hex[:12]}",
                "content_html": content_html, "text": content_text,
                "author": user.user_id, "author_name": user.name,
                "at": _now_iso()}
    addenda = list(current["addenda"]) + [addendum]
    await core.db.reports.update_one(
        tenant_filter(user, {"report_id": report_id}),
        {"$set": {"addenda": addenda, "updated_at": _now_iso()}})
    doc["addenda"] = addenda
    await log_audit_access(
        user, "RELATORIO_ADENDO", doc["patient_id"],
        custom_description=(f"Registrou adendo no relatório finalizado "
                            f"'{doc.get('title')}'."))
    return report_view(doc, detail=True)


# ---------------------------------------------------------------------------
# Exportação PDF
# ---------------------------------------------------------------------------
@report_router.get("/reports/{report_id}/export.pdf")
async def export_report_pdf(report_id: str,
                            user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    doc = await _get_report(user, report_id)
    patient = await verify_patient_ownership(doc["patient_id"], user)
    view = report_view(doc, detail=True)
    report_date = _fmt_date(view.get("date")) or \
        datetime.now(BRT_TZ).strftime("%d/%m/%Y")
    pdf = build_report_pdf(
        title=view.get("title") or "Relatório",
        content_html=view["content_html"],
        patient_name=patient.get("name") or "Paciente",
        status=view["status"], report_date=report_date,
        addenda=view["addenda"])
    await log_audit_access(
        user, "RELATORIO_EXPORTADO_PDF", doc["patient_id"],
        custom_description=(f"Exportou em PDF o relatório "
                            f"'{doc.get('title')}' "
                            f"({STATUS_LABELS.get(view['status'], view['status'])})."))
    return _pdf_response(pdf, view.get("title") or "relatorio")


@report_router.post("/reports/export.pdf")
async def export_unsaved_pdf(payload: ExportUnsavedRequest,
                             user: User = Depends(get_current_user)):
    require_permission(user, "clinical")
    patient = await verify_patient_ownership(payload.patient_id, user)
    # Não salvo = não finalizado no sistema: sempre com marca de rascunho.
    pdf = build_report_pdf(
        title=payload.title, content_html=payload.content_html,
        patient_name=patient.get("name") or "Paciente", status="draft",
        report_date=datetime.now(BRT_TZ).strftime("%d/%m/%Y"))
    await log_audit_access(
        user, "RELATORIO_EXPORTADO_PDF", payload.patient_id,
        custom_description=(f"Exportou em PDF um relatório ainda não salvo "
                            f"('{payload.title}', rascunho)."))
    return _pdf_response(pdf, payload.title)
