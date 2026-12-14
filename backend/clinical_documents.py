"""Documentos fonoaudiológicos (Resolução CFFa nº 645/2021) — geração honesta.

Tipos suportados: declaração, atestado, relatório, parecer e laudo.
Regras inegociáveis deste módulo:

- CID/CIF só entram no documento se o(a) fonoaudiólogo(a) preencher os
  códigos explicitamente E marcar o consentimento de inclusão
  (``include_codes_consent``). Nada é copiado automaticamente do prontuário.
- Nenhuma conclusão clínica é inventada: parecer/laudo exigem texto do
  profissional; os demais trazem apenas fatos registrados (sessões,
  protocolos, atividades) e um espaço marcado para a síntese clínica.
- A assinatura é um espaço em branco claramente identificado. Este módulo
  NÃO gera assinatura eletrônica nem simula uma — a assinatura deve ser
  manual ou via provedor de assinatura eletrônica (ver
  docs/INTEGRATIONS-TODO.md).
"""
import html
import io
from datetime import date
from typing import Optional

DOCUMENT_TYPES = {
    "declaracao": "Declaração",
    "atestado": "Atestado",
    "relatorio": "Relatório Fonoaudiológico",
    "parecer": "Parecer Fonoaudiológico",
    "laudo": "Laudo Fonoaudiológico",
}

# Tipos cuja conclusão clínica precisa ser escrita pelo profissional.
BODY_REQUIRED_TYPES = {"parecer", "laudo"}

SIGNATURE_NOTICE = (
    "Documento gerado pelo VoxIntelligence SEM assinatura eletrônica. "
    "A assinatura abaixo deve ser feita manualmente ou por provedor de "
    "assinatura eletrônica contratado pela clínica."
)


def validate_document_request(payload: dict) -> None:
    """Valida regras CFFa 645 antes de gerar. Levanta ValueError com motivo."""
    doc_type = payload.get("document_type")
    if doc_type not in DOCUMENT_TYPES:
        raise ValueError(
            "Tipo de documento inválido. Use: " + ", ".join(sorted(DOCUMENT_TYPES)))
    if not str(payload.get("recipient") or "").strip():
        raise ValueError("Informe o destinatário do documento (ex.: escola, médico, operadora).")
    if not str(payload.get("purpose") or "").strip():
        raise ValueError("Informe a finalidade do documento.")
    codes = [str(payload.get(k) or "").strip() for k in ("cid", "cif")]
    if any(codes) and not payload.get("include_codes_consent"):
        raise ValueError(
            "CID/CIF só podem constar no documento com o consentimento "
            "explícito de inclusão (include_codes_consent=true), conforme a "
            "Resolução CFFa nº 645/2021.")
    if doc_type in BODY_REQUIRED_TYPES and not str(payload.get("body") or "").strip():
        raise ValueError(
            f"O texto clínico do {DOCUMENT_TYPES[doc_type].lower()} deve ser "
            "escrito pelo(a) fonoaudiólogo(a); o sistema não gera conclusão "
            "clínica automaticamente.")
    if doc_type == "atestado" and not (
            str(payload.get("body") or "").strip()
            or str(payload.get("reason") or "").strip()):
        raise ValueError(
            "Informe o motivo/texto do atestado; o sistema não inventa "
            "justificativa clínica.")


def _fmt_date(value) -> str:
    if not value:
        return ""
    text = str(value)[:10]
    try:
        y, m, d = text.split("-")
        return f"{d}/{m}/{y}"
    except ValueError:
        return text


def _patient_identification(patient: dict) -> str:
    parts = [f"Paciente: {patient.get('name') or '—'}"]
    if patient.get("birth_date"):
        parts.append(f"Data de nascimento: {_fmt_date(patient['birth_date'])}")
    responsible = patient.get("responsible") or {}
    if patient.get("has_responsible") and responsible.get("name"):
        rel = f" ({responsible['relationship']})" if responsible.get("relationship") else ""
        parts.append(f"Responsável legal: {responsible['name']}{rel}")
    return " · ".join(parts)


def _attendance_summary(records: list, appointments: list) -> list:
    present = [r for r in records if (r.get("attendance") or "presente") != "falta"]
    absent = [r for r in records if r.get("attendance") == "falta"]
    lines = []
    if records:
        dates = sorted(str(r.get("session_date"))[:10] for r in records if r.get("session_date"))
        lines.append(
            f"Sessões registradas em prontuário: {len(records)} "
            f"({len(present)} com presença, {len(absent)} falta(s))"
            + (f", de {_fmt_date(dates[0])} a {_fmt_date(dates[-1])}." if dates else "."))
    else:
        lines.append("Não constam evoluções de sessão registradas no período informado.")
    done = [a for a in appointments if a.get("status") == "done"]
    if appointments:
        lines.append(
            f"Agendamentos no período: {len(appointments)} "
            f"({len(done)} marcado(s) como realizado(s)).")
    return lines


def _protocol_lines(protocols: list) -> list:
    lines = []
    for p in protocols:
        score = p.get("score")
        score_text = f" — escore registrado: {score}" if score not in (None, "") else ""
        when = f" ({_fmt_date(p.get('date'))})" if p.get("date") else ""
        lines.append(f"Protocolo {str(p.get('protocol_key') or '').upper()}{when}{score_text}.")
    return lines


def build_document_sections(payload: dict, patient: dict, professional: dict,
                            records: list, appointments: list,
                            protocols: list, activities: list,
                            issued_on: Optional[date] = None) -> list:
    """Monta as seções (título, parágrafos) do documento a partir dos dados.

    ``professional``: {name, crfa_number, crfa_state}. Sem CRFa cadastrado o
    documento sai com marcador explícito — nunca com número inventado.
    """
    validate_document_request(payload)
    doc_type = payload["document_type"]
    title = DOCUMENT_TYPES[doc_type]
    issued_on = issued_on or date.today()
    prof_name = professional.get("name") or "[nome do(a) profissional não cadastrado]"
    if professional.get("crfa_number"):
        crfa = f"CRFa {professional['crfa_number']}"
        if professional.get("crfa_state"):
            crfa += f"/{professional['crfa_state']}"
    else:
        crfa = "CRFa [não cadastrado — preencher antes de assinar]"

    sections = []
    header = [
        f"Destinatário: {str(payload['recipient']).strip()}",
        f"Finalidade: {str(payload['purpose']).strip()}",
        _patient_identification(patient),
        f"Profissional: {prof_name} — {crfa}",
    ]
    if payload.get("period_start") or payload.get("period_end"):
        header.append(
            "Período de referência: "
            f"{_fmt_date(payload.get('period_start')) or 'início do acompanhamento'}"
            f" a {_fmt_date(payload.get('period_end')) or 'data de emissão'}")
    sections.append((title.upper(), header))

    body = str(payload.get("body") or "").strip()

    if doc_type == "declaracao":
        lines = [
            f"Declaro, para os devidos fins, que {patient.get('name') or 'o(a) paciente'} "
            "está em acompanhamento fonoaudiológico nesta clínica, conforme os "
            "registros abaixo.",
        ]
        lines += _attendance_summary(records, appointments)
        if body:
            lines.append(body)
        sections.append(("Declaração", lines))

    elif doc_type == "atestado":
        lines = []
        reason = str(payload.get("reason") or "").strip()
        if reason:
            lines.append(f"Motivo informado pelo(a) profissional: {reason}")
        rest_days = payload.get("rest_days")
        if rest_days not in (None, ""):
            start = _fmt_date(payload.get("start_date")) or _fmt_date(issued_on.isoformat())
            lines.append(
                f"Atesto que o(a) paciente necessita de afastamento/repouso por "
                f"{rest_days} dia(s), a partir de {start}, conforme avaliação "
                "fonoaudiológica realizada.")
        if body:
            lines.append(body)
        sections.append(("Atestado", lines))

    elif doc_type == "relatorio":
        lines = _attendance_summary(records, appointments)
        lines += _protocol_lines(protocols)
        if activities:
            done = [a for a in activities if a.get("status") == "completed"]
            lines.append(
                f"Atividades domiciliares prescritas: {len(activities)} "
                f"({len(done)} marcada(s) como concluída(s) no portal).")
        sections.append(("Dados do acompanhamento (extraídos do prontuário)", lines))
        sections.append(("Síntese do(a) profissional", [
            body or "[Síntese clínica a preencher pelo(a) fonoaudiólogo(a) "
                    "antes de assinar — o sistema não gera conclusão clínica.]"
        ]))

    elif doc_type == "parecer":
        sections.append(("Quesito / solicitação", [str(payload["purpose"]).strip()]))
        data_lines = _attendance_summary(records, appointments) + _protocol_lines(protocols)
        sections.append(("Dados considerados", data_lines))
        sections.append(("Parecer", [body]))

    elif doc_type == "laudo":
        data_lines = _attendance_summary(records, appointments) + _protocol_lines(protocols)
        sections.append(("Procedimentos e dados registrados", data_lines))
        sections.append(("Conclusão do(a) profissional", [body]))

    codes = []
    if payload.get("include_codes_consent"):
        if str(payload.get("cid") or "").strip():
            codes.append(f"CID: {str(payload['cid']).strip()}")
        if str(payload.get("cif") or "").strip():
            codes.append(f"CIF: {str(payload['cif']).strip()}")
    if codes:
        sections.append(("Classificação (incluída com consentimento registrado)",
                         [" · ".join(codes)]))

    city = str(payload.get("city") or "").strip()
    place_date = f"{city}, " if city else ""
    place_date += issued_on.strftime("%d/%m/%Y") + "."
    sections.append(("Assinatura", [
        place_date,
        "________________________________________",
        f"{prof_name} — {crfa}",
        SIGNATURE_NOTICE,
    ]))
    return sections


def sections_to_text(sections: list) -> str:
    out = []
    for title, paragraphs in sections:
        out.append(title)
        out.extend(paragraphs)
        out.append("")
    return "\n".join(out).strip() + "\n"


def sections_to_html(sections: list, document_title: str) -> str:
    """HTML imprimível (Ctrl+P → PDF) com todo o conteúdo escapado."""
    parts = [
        "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">",
        f"<title>{html.escape(document_title)}</title>",
        "<style>body{font-family:Georgia,serif;max-width:720px;margin:40px auto;"
        "padding:0 24px;line-height:1.6;color:#111}h1{font-size:20px;text-align:center}"
        "h2{font-size:15px;margin-top:28px}p{margin:8px 0;white-space:pre-wrap}"
        "@media print{body{margin:0}}</style></head><body>",
    ]
    for i, (title, paragraphs) in enumerate(sections):
        tag = "h1" if i == 0 else "h2"
        parts.append(f"<{tag}>{html.escape(title)}</{tag}>")
        for p in paragraphs:
            parts.append(f"<p>{html.escape(str(p))}</p>")
    parts.append("</body></html>")
    return "".join(parts)


def sections_to_pdf(sections: list) -> bytes:
    """PDF via reportlab (mesma infra do compilado SOAP em server.py)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    for i, (title, paragraphs) in enumerate(sections):
        style = styles["Heading1"] if i == 0 else styles["Heading3"]
        story.append(Paragraph(html.escape(title), style))
        for p in paragraphs:
            story.append(Paragraph(html.escape(str(p)).replace("\n", "<br/>"),
                                   styles["Normal"]))
            story.append(Spacer(1, 6))
        story.append(Spacer(1, 10))
    doc.build(story)
    return buffer.getvalue()
