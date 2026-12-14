import React, { useMemo, useRef, useState } from "react";
import ReactQuill, { Quill } from "react-quill-new";
import "react-quill-new/dist/quill.snow.css";
import "./ReportEditor.css";
import { toast } from "sonner";
import api from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import {
  AlertTriangle, BadgeCheck, Check, FileDown, FilePlus2, History, ListChecks,
  Loader2, Lock, Printer, Save, ShieldCheck, Sparkles, SpellCheck, X,
} from "lucide-react";

/* ------------------------------------------------------------------ */
/* Quill format registration (once, module level).                     */
/* Style attributors (not classes) so font/size/align/line-height     */
/* travel as inline styles in content_html and survive PDF export.    */
/* ------------------------------------------------------------------ */
const FONT_WHITELIST = [
  "serif", "sans-serif", "monospace",
  "Georgia", "Times New Roman", "Arial", "Verdana", "Courier New",
];
const SIZE_WHITELIST = ["10px", "11px", "12px", "14px", "16px", "18px", "24px"];
const LINE_HEIGHT_WHITELIST = ["1", "1.15", "1.5", "1.8", "2"];

let formatsRegistered = false;
function registerReportFormats() {
  if (formatsRegistered) return;
  formatsRegistered = true;
  try {
    const FontStyle = Quill.import("attributors/style/font");
    FontStyle.whitelist = FONT_WHITELIST;
    Quill.register(FontStyle, true);

    const SizeStyle = Quill.import("attributors/style/size");
    SizeStyle.whitelist = SIZE_WHITELIST;
    Quill.register(SizeStyle, true);

    const AlignStyle = Quill.import("attributors/style/align");
    AlignStyle.whitelist = ["center", "right", "justify"];
    Quill.register(AlignStyle, true);

    const Parchment = Quill.import("parchment");
    const LineHeightStyle = new Parchment.StyleAttributor("lineheight", "line-height", {
      scope: Parchment.Scope.BLOCK,
      whitelist: LINE_HEIGHT_WHITELIST,
    });
    Quill.register(LineHeightStyle, true);
  } catch (err) {
    // Editor still works with Quill defaults if registration ever fails.
    console.error("ReportEditor: falha ao registrar formatos do Quill", err);
  }
}
registerReportFormats();

const QUILL_MODULES = {
  toolbar: [
    [{ font: [false, ...FONT_WHITELIST] }, { size: [false, ...SIZE_WHITELIST] }],
    [{ header: [1, 2, 3, false] }],
    ["bold", "italic", "underline", "strike"],
    [{ color: [] }, { background: [] }],
    [{ align: [] }, { lineheight: [false, ...LINE_HEIGHT_WHITELIST] }],
    [{ list: "ordered" }, { list: "bullet" }],
    [{ indent: "-1" }, { indent: "+1" }],
    ["blockquote"],
    ["clean"],
  ],
  history: { delay: 800, maxStack: 100, userOnly: true },
};

const QUILL_FORMATS = [
  "font", "size", "header", "bold", "italic", "underline", "strike",
  "color", "background", "align", "lineheight", "list", "indent", "blockquote",
];

/* ------------------------------------------------------------------ */
/* Shared status helpers (also used by the report list)                */
/* ------------------------------------------------------------------ */
export function normalizeReportStatus(status) {
  if (status === "final" || status === "finalized") return "finalized";
  if (status === "reviewed") return "reviewed";
  return "draft";
}

export const REPORT_STATUS_META = {
  draft: { label: "Rascunho", chipClass: "bg-amber-50 text-amber-800 ring-amber-200" },
  reviewed: { label: "Revisado", chipClass: "bg-sky-50 text-sky-800 ring-sky-200" },
  finalized: { label: "Finalizado", chipClass: "bg-emerald-50 text-emerald-800 ring-emerald-200" },
};

const FORMAT_OPTIONS = [
  { value: "clinico", label: "Relatório clínico" },
  { value: "laudo", label: "Laudo" },
  { value: "parecer", label: "Parecer" },
  { value: "encaminhamento", label: "Encaminhamento" },
  { value: "relatorio", label: "Relatório" },
];

const CATEGORY_LABELS = {
  ortografia: "Ortografia",
  pontuacao: "Pontuação",
  acentuacao: "Acentuação",
  gramatica: "Gramática",
  concordancia: "Concordância",
  regencia: "Regência",
  estilo: "Estilo",
  clareza: "Clareza",
  coesao: "Coesão",
  redacao: "Redação",
  vocabulario: "Vocabulário",
  digitacao: "Digitação",
  espacamento: "Espaçamento",
  capitalizacao: "Maiúsculas",
  reescrita: "Redação",
  repeticao: "Palavra repetida",
  crase: "Crase",
};

function engineLabel(engine, model) {
  if (!engine && !model) return null;
  const base = engine === "local"
    ? "Correção local"
    : engine === "llm"
      ? "IA"
      : engine;
  return model ? `${base} · ${model}` : base;
}

function normalizeInitialHtml(raw) {
  if (!raw) return "";
  if (/<[a-z][\s\S]*>/i.test(raw)) return raw;
  return raw.split(/\n{2,}/).map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br>")}</p>`).join("");
}

function stripHtml(html) {
  if (!html) return "";
  const doc = new DOMParser().parseFromString(html, "text/html");
  return doc.body.textContent || "";
}

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

function unwrapReport(data) {
  if (!data || typeof data !== "object") return {};
  return data.report && typeof data.report === "object" ? data.report : data;
}

function reportIdOf(report) {
  return report?.report_id ?? report?.id ?? null;
}

/** Extract a human message from an API error, including blob error bodies. */
async function apiErrorMessage(err, fallback) {
  try {
    let data = err?.response?.data;
    if (data instanceof Blob) {
      const text = await data.text();
      try { data = JSON.parse(text); } catch { data = text; }
    }
    const detail = data?.detail ?? data?.message ?? data?.error;
    if (typeof detail === "string" && detail.trim()) return detail;
    if (Array.isArray(detail) && detail.length) {
      return detail.map((d) => d?.msg || d?.message || String(d)).join("; ");
    }
    if (detail && typeof detail === "object" && detail.message) return detail.message;
    if (typeof data === "string" && data.trim() && data.length < 300) return data;
  } catch { /* fall through */ }
  if (err?.response?.status === 403) return "Você não tem permissão para esta ação.";
  if (err?.response?.status === 409) return "Conflito: o relatório foi alterado ou já está finalizado.";
  return fallback;
}

function downloadBlob(blob, filename) {
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => window.URL.revokeObjectURL(url), 4000);
}

function filenameFromDisposition(header, fallback) {
  if (!header) return fallback;
  const utf8 = header.match(/filename\*=UTF-8''([^;]+)/i);
  if (utf8) { try { return decodeURIComponent(utf8[1]); } catch { /* ignore */ } }
  const plain = header.match(/filename="?([^";]+)"?/i);
  return plain ? plain[1] : fallback;
}

/* ------------------------------------------------------------------ */
/* ReportEditor                                                        */
/*                                                                     */
/* Props: open, onOpenChange, patientId, patientName, initialReport    */
/* (null = new), onSaved() — called after any persisted change so the  */
/* list can refetch. Parent should remount per opening (key prop) so   */
/* state always starts from initialReport.                             */
/* ------------------------------------------------------------------ */
export default function ReportEditor({
  open, onOpenChange, patientId, patientName, initialReport, onSaved,
}) {
  const initial = initialReport || {};
  const [reportId, setReportId] = useState(reportIdOf(initial));
  const [title, setTitle] = useState(initial.title || "Novo Relatório");
  const [format, setFormat] = useState(initial.format || "clinico");
  const [status, setStatus] = useState(normalizeReportStatus(initial.status));
  const [contentHtml, setContentHtml] = useState(() =>
    normalizeInitialHtml(initial.content_html || initial.content || ""));
  const [plainText, setPlainText] = useState(() =>
    stripHtml(initial.content_html || initial.content || ""));
  const [origin, setOrigin] = useState(initial.origin || "manual");
  const [aiEngine, setAiEngine] = useState(initial.ai_engine || null);
  const [aiModel, setAiModel] = useState(initial.ai_model || null);
  const [sources, setSources] = useState(
    Array.isArray(initial.sources) ? initial.sources : [],
  );
  const [versions, setVersions] = useState(
    Array.isArray(initial.versions) ? initial.versions : [],
  );
  const [dirty, setDirty] = useState(false);
  const [editedAfterReview, setEditedAfterReview] = useState(false);
  const [draftBanner, setDraftBanner] = useState(false);
  const [lifecycleError, setLifecycleError] = useState(null);

  const [busy, setBusy] = useState({});
  const setBusyKey = (key, value) => setBusy((b) => ({ ...b, [key]: value }));
  const anyBusy = Object.values(busy).some(Boolean);

  // Correction flow
  const [correctOpen, setCorrectOpen] = useState(false);
  const [correctMode, setCorrectMode] = useState("ortografia");
  const [suggestions, setSuggestions] = useState([]);
  const [correctMeta, setCorrectMeta] = useState(null);

  // Draft-from-record flow
  const [draftOpen, setDraftOpen] = useState(false);
  const [draftInstructions, setDraftInstructions] = useState("");

  // Review / finalize attestation
  const [attestMode, setAttestMode] = useState(null); // 'review' | 'finalize'
  const [attested, setAttested] = useState(false);

  // Addendum + discard guard
  const [addendumText, setAddendumText] = useState("");
  const [discardOpen, setDiscardOpen] = useState(false);

  const quillRef = useRef(null);
  const pageRef = useRef(null);
  const applyingSuggestionRef = useRef(false);
  const staleToastShownRef = useRef(false);

  const isFinalized = status === "finalized";
  const statusMeta = REPORT_STATUS_META[status];
  const engineChip = engineLabel(correctMeta?.engine || aiEngine, correctMeta?.model || aiModel);
  const wordCount = useMemo(() => {
    const words = plainText.trim().split(/\s+/).filter(Boolean);
    return plainText.trim() ? words.length : 0;
  }, [plainText]);

  const pendingSuggestions = suggestions.filter((s) => s.state === "pending");
  const reviewedCount = suggestions.length - pendingSuggestions.length;

  const formatOptions = useMemo(() => {
    if (FORMAT_OPTIONS.some((o) => o.value === format)) return FORMAT_OPTIONS;
    return [...FORMAT_OPTIONS, { value: format, label: format }];
  }, [format]);

  function getQuill() {
    return quillRef.current?.getEditor?.() || null;
  }

  function markEdited() {
    setDirty(true);
    if (status === "reviewed") {
      // Editing after review invalidates the review: back to draft.
      setStatus("draft");
      setEditedAfterReview(true);
    }
  }

  function handleEditorChange(html, _delta, source, editor) {
    setContentHtml(html);
    setPlainText(editor.getText());
    if (source !== "user" || applyingSuggestionRef.current) return;
    markEdited();
    if (pendingSuggestions.length > 0) {
      // Manual edits shift offsets: pending suggestions can no longer be
      // trusted to point at the right span, so they are invalidated
      // instead of being applied blindly.
      setSuggestions((prev) => prev.map((s) =>
        s.state === "pending" ? { ...s, state: "stale" } : s));
      if (!staleToastShownRef.current) {
        staleToastShownRef.current = true;
        toast.warning("O texto foi editado: as sugestões pendentes foram invalidadas. Rode a correção novamente.");
      }
    }
  }

  /* ---------------- persistence ---------------- */

  function buildPayload() {
    const quill = getQuill();
    const html = quill ? quill.root.innerHTML : contentHtml;
    const text = quill ? quill.getText() : plainText;
    return {
      patient_id: patientId,
      title: title.trim() || "Relatório sem título",
      content: html,
      content_html: html,
      content_text: text,
      format,
      status: "draft",
      origin,
      ...(aiEngine ? { ai_engine: aiEngine } : {}),
    };
  }

  async function saveDraft({ silent = false } = {}) {
    if (reportId && !dirty && status === "reviewed") {
      if (!silent) toast.info("Relatório já salvo e revisado. Edite o texto para voltar a rascunho.");
      return reportId;
    }
    if (!title.trim()) {
      toast.error("Dê um título ao relatório antes de salvar.");
      throw new Error("title-required");
    }
    setBusyKey("save", true);
    try {
      const payload = buildPayload();
      const { data } = reportId
        ? await api.put(`/reports/${reportId}`, payload)
        : await api.post("/reports", payload);
      const saved = unwrapReport(data);
      const savedId = reportIdOf(saved) ?? reportId;
      if (savedId) setReportId(savedId);
      if (saved.status) setStatus(normalizeReportStatus(saved.status));
      else setStatus("draft");
      if (Array.isArray(saved.versions)) setVersions(saved.versions);
      setDirty(false);
      setEditedAfterReview(false);
      setLifecycleError(null);
      onSaved?.();
      if (!silent) toast.success("Rascunho salvo.");
      return savedId;
    } catch (err) {
      const msg = await apiErrorMessage(err, "Erro ao salvar o relatório.");
      toast.error(msg);
      throw err;
    } finally {
      setBusyKey("save", false);
    }
  }

  async function ensureSaved() {
    if (reportId && !dirty) return reportId;
    return saveDraft({ silent: true });
  }

  /* ---------------- correction ---------------- */

  async function runCorrection() {
    const quill = getQuill();
    const text = quill ? quill.getText() : plainText;
    if (!text.trim()) {
      toast.error("Escreva algo no relatório antes de corrigir.");
      return;
    }
    setBusyKey("correct", true);
    try {
      const { data } = await api.post("/reports/correct", { text, mode: correctMode });
      const list = Array.isArray(data?.suggestions) ? data.suggestions : [];
      setCorrectMeta({ engine: data?.engine || null, model: data?.model || null, mode: data?.mode || correctMode });
      if (data?.engine) setAiEngine(data.engine);
      if (data?.model) setAiModel(data.model);
      staleToastShownRef.current = false;
      setSuggestions(list.map((s, i) => ({
        id: s.id ?? `sug-${i}`,
        start: s.start,
        end: s.end,
        original: s.original ?? text.slice(s.start, s.end),
        suggestion: s.suggestion ?? "",
        category: s.category || null,
        reason: s.reason || null,
        state: "pending",
      })));
      setCorrectOpen(false);
      if (list.length === 0) {
        toast.success("Nenhuma correção sugerida. O texto está bom assim.");
      } else {
        toast.info(`${list.length} ${list.length === 1 ? "sugestão encontrada" : "sugestões encontradas"}. Nada foi alterado ainda — revise uma a uma.`);
      }
    } catch (err) {
      toast.error(await apiErrorMessage(err, "Erro ao corrigir o texto."));
    } finally {
      setBusyKey("correct", false);
    }
  }

  function highlightSuggestion(sug, focusEditor = false) {
    const quill = getQuill();
    if (!quill || sug.state !== "pending") return;
    const length = Math.max(0, sug.end - sug.start);
    quill.setSelection(sug.start, length, "api");
    if (focusEditor) {
      quill.focus();
      if (window.innerWidth < 1024) {
        pageRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    }
    const bounds = quill.getBounds(sug.start, length);
    if (bounds) {
      quill.root.scrollTop = Math.max(0, bounds.top - 80);
    }
  }

  /**
   * Apply one suggestion at its plain-text offsets. Offsets from the API
   * index into quill.getText(), which maps 1:1 to Quill indices (no
   * embeds in this editor). The original substring is re-validated
   * before touching the document.
   * Returns true when applied.
   */
  function applySuggestionToEditor(sug) {
    const quill = getQuill();
    if (!quill) return false;
    const current = quill.getText();
    if (current.slice(sug.start, sug.end) !== sug.original) return false;
    const length = sug.end - sug.start;
    const formats = quill.getFormat(sug.start, Math.max(1, Math.min(length, 1)));
    const inlineFormats = {};
    ["bold", "italic", "underline", "strike", "color", "background", "font", "size"]
      .forEach((key) => { if (formats[key]) inlineFormats[key] = formats[key]; });
    applyingSuggestionRef.current = true;
    try {
      if (length > 0) quill.deleteText(sug.start, length, "user");
      if (sug.suggestion) quill.insertText(sug.start, sug.suggestion, inlineFormats, "user");
      quill.setSelection(sug.start + sug.suggestion.length, 0, "api");
    } finally {
      applyingSuggestionRef.current = false;
    }
    setContentHtml(quill.root.innerHTML);
    setPlainText(quill.getText());
    return true;
  }

  function acceptSuggestion(sug) {
    if (sug.state !== "pending") return;
    if (!applySuggestionToEditor(sug)) {
      setSuggestions((prev) => prev.map((s) =>
        s.id === sug.id ? { ...s, state: "stale" } : s));
      toast.warning("O trecho mudou desde a análise; esta sugestão foi invalidada.");
      return;
    }
    markEdited();
    const delta = sug.suggestion.length - (sug.end - sug.start);
    setSuggestions((prev) => prev.map((s) => {
      if (s.id === sug.id) return { ...s, state: "accepted" };
      if (s.state !== "pending") return s;
      if (s.start >= sug.end) return { ...s, start: s.start + delta, end: s.end + delta };
      if (s.end > sug.start) return { ...s, state: "stale" }; // overlap
      return s;
    }));
  }

  function rejectSuggestion(sug) {
    setSuggestions((prev) => prev.map((s) =>
      s.id === sug.id && s.state === "pending" ? { ...s, state: "rejected" } : s));
  }

  function acceptAllSuggestions() {
    // Descending order: applying a later span never shifts earlier offsets.
    const ordered = [...pendingSuggestions].sort((a, b) => b.start - a.start);
    const appliedIds = new Set();
    const staleIds = new Set();
    ordered.forEach((sug) => {
      if (applySuggestionToEditor(sug)) appliedIds.add(sug.id);
      else staleIds.add(sug.id);
    });
    if (appliedIds.size > 0) markEdited();
    setSuggestions((prev) => prev.map((s) => {
      if (appliedIds.has(s.id)) return { ...s, state: "accepted" };
      if (staleIds.has(s.id)) return { ...s, state: "stale" };
      return s;
    }));
    if (staleIds.size > 0) {
      toast.warning(`${appliedIds.size} aplicadas; ${staleIds.size} invalidadas porque o trecho mudou.`);
    } else if (appliedIds.size > 0) {
      toast.success(`${appliedIds.size} ${appliedIds.size === 1 ? "correção aplicada" : "correções aplicadas"}.`);
    }
  }

  function rejectAllSuggestions() {
    setSuggestions((prev) => prev.map((s) =>
      s.state === "pending" ? { ...s, state: "rejected" } : s));
  }

  /* ---------------- draft from record ---------------- */

  async function runDraftFromRecord() {
    setBusyKey("draft", true);
    try {
      const { data } = await api.post("/reports/draft-from-record", {
        patient_id: patientId,
        format,
        instructions: draftInstructions.trim(),
      });
      if (!data?.content_html) {
        toast.error("O servidor não retornou o rascunho. Tente novamente.");
        return;
      }
      if (data.title) setTitle(data.title);
      setContentHtml(data.content_html);
      setPlainText(stripHtml(data.content_html));
      setSources(Array.isArray(data.sources) ? data.sources : []);
      setOrigin("ia_rascunho");
      if (data.engine) setAiEngine(data.engine);
      if (data.model) setAiModel(data.model);
      setCorrectMeta(null);
      setSuggestions([]);
      setDraftBanner(true);
      setStatus("draft");
      setEditedAfterReview(false);
      setDirty(true);
      setDraftOpen(false);
      toast.success("Rascunho gerado a partir da ficha. Revise antes de salvar.");
    } catch (err) {
      toast.error(await apiErrorMessage(err, "Erro ao gerar o rascunho a partir da ficha."));
    } finally {
      setBusyKey("draft", false);
    }
  }

  /* ---------------- lifecycle ---------------- */

  async function confirmAttestation() {
    const mode = attestMode;
    if (!mode || !attested) return;
    setBusyKey(mode, true);
    setLifecycleError(null);
    try {
      const id = await ensureSaved();
      if (!id) throw new Error("missing-id");
      const { data } = await api.post(`/reports/${id}/${mode}`, { attestation: true });
      const updated = unwrapReport(data);
      setStatus(normalizeReportStatus(updated.status || (mode === "review" ? "reviewed" : "finalized")));
      if (Array.isArray(updated.versions)) setVersions(updated.versions);
      setDirty(false);
      setEditedAfterReview(false);
      setAttestMode(null);
      setAttested(false);
      onSaved?.();
      toast.success(mode === "review"
        ? "Relatório marcado como revisado."
        : "Relatório finalizado. O documento agora é somente leitura.");
    } catch (err) {
      if (err?.message === "title-required") return;
      const statusCode = err?.response?.status;
      const detail = await apiErrorMessage(err, "Erro ao atualizar o relatório.");
      const message = statusCode === 403
        ? `Somente o profissional responsável (médico/fonoaudiólogo) pode ${mode === "review" ? "revisar" : "finalizar"} este relatório. ${detail}`
        : detail;
      setLifecycleError(message);
      toast.error(message);
    } finally {
      setBusyKey(mode, false);
    }
  }

  async function submitAddendum() {
    const text = addendumText.trim();
    if (!text || !reportId) return;
    setBusyKey("addendum", true);
    try {
      const contentHtmlAddendum = text
        .split(/\n{2,}/)
        .map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br>")}</p>`)
        .join("");
      const { data } = await api.post(`/reports/${reportId}/addendum`, {
        content_html: contentHtmlAddendum,
      });
      const updated = unwrapReport(data);
      if (updated.content_html || updated.content) {
        const html = updated.content_html || updated.content;
        setContentHtml(html);
        setPlainText(stripHtml(html));
      }
      if (Array.isArray(updated.versions)) {
        setVersions(updated.versions);
      } else {
        setVersions((prev) => [...prev, {
          type: "adendo",
          content_html: contentHtmlAddendum,
          created_at: new Date().toISOString(),
        }]);
      }
      setAddendumText("");
      onSaved?.();
      toast.success("Adendo adicionado ao relatório finalizado.");
    } catch (err) {
      toast.error(await apiErrorMessage(err, "Erro ao adicionar o adendo."));
    } finally {
      setBusyKey("addendum", false);
    }
  }

  /* ---------------- export / print ---------------- */

  async function exportPdf() {
    setBusyKey("export", true);
    try {
      const fallbackName = `${(title.trim() || "relatorio").replace(/[\\/:*?"<>|]+/g, "-")}.pdf`;
      let response;
      if (reportId && !dirty) {
        response = await api.get(`/reports/${reportId}/export.pdf`, { responseType: "blob" });
      } else {
        const quill = getQuill();
        response = await api.post("/reports/export.pdf", {
          title: title.trim() || "Relatório",
          content_html: quill ? quill.root.innerHTML : contentHtml,
          patient_id: patientId,
        }, { responseType: "blob" });
      }
      const filename = filenameFromDisposition(
        response.headers?.["content-disposition"], fallbackName);
      downloadBlob(new Blob([response.data], { type: "application/pdf" }), filename);
      toast.success("PDF gerado pelo servidor e baixado.");
    } catch (err) {
      toast.error(await apiErrorMessage(err, "Erro ao exportar o PDF."));
    } finally {
      setBusyKey("export", false);
    }
  }

  /* ---------------- close guard ---------------- */

  function requestClose(nextOpen) {
    if (nextOpen) { onOpenChange(true); return; }
    if (dirty && !isFinalized) { setDiscardOpen(true); return; }
    onOpenChange(false);
  }

  const sourceLabel = (source) => {
    if (typeof source === "string") return source;
    return source?.label || source?.title || source?.name || source?.source
      || source?.description || JSON.stringify(source);
  };

  return (
    <>
      <Dialog open={open} onOpenChange={requestClose}>
        <DialogContent className="report-dialog hide-default-close flex h-[94dvh] max-h-[94dvh] w-[96vw] max-w-6xl flex-col gap-0 overflow-hidden rounded-2xl border-stone-200 bg-stone-100 p-0 sm:rounded-3xl">
          <DialogTitle className="sr-only">Editor de relatório</DialogTitle>
          <DialogDescription className="sr-only">
            Edite o relatório, corrija a escrita com revisão sugestão a sugestão,
            salve, revise e finalize o documento.
          </DialogDescription>

          {/* Header */}
          <div className="shrink-0 border-b border-stone-200 bg-white px-4 py-3 sm:px-6">
            <div className="flex items-start gap-3">
              <div className="min-w-0 flex-1">
                <label htmlFor="report-title" className="sr-only">Título do relatório</label>
                <Input
                  id="report-title"
                  value={title}
                  disabled={isFinalized}
                  onChange={(e) => { setTitle(e.target.value); markEdited(); }}
                  placeholder="Título do relatório ou laudo"
                  className="h-11 border-transparent bg-transparent px-2 font-heading text-lg font-bold text-stone-800 shadow-none hover:border-stone-200 focus-visible:border-stone-300 sm:text-xl"
                />
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1.5 px-2 text-xs text-stone-500">
                  {patientName && <span className="font-medium text-stone-600">{patientName}</span>}
                  <span aria-live="polite">
                    {wordCount} {wordCount === 1 ? "palavra" : "palavras"}
                  </span>
                  {dirty && !isFinalized && <span className="font-medium text-amber-700">Alterações não salvas</span>}
                  <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-semibold ring-1 ${statusMeta.chipClass}`}>
                    {isFinalized && <Lock size={12} aria-hidden="true" />}
                    {statusMeta.label}
                  </span>
                  {engineChip && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 font-semibold text-indigo-800 ring-1 ring-indigo-200">
                      <Sparkles size={12} aria-hidden="true" /> {engineChip}
                    </span>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={() => requestClose(false)}
                aria-label="Fechar editor"
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-stone-500 transition-colors hover:bg-stone-100 hover:text-stone-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D46F54]"
              >
                <X size={20} aria-hidden="true" />
              </button>
            </div>

            {/* AI + document actions */}
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <label htmlFor="report-format" className="sr-only">Formato do relatório</label>
              <select
                id="report-format"
                value={format}
                disabled={isFinalized}
                onChange={(e) => { setFormat(e.target.value); markEdited(); }}
                className="h-11 rounded-xl border border-stone-300 bg-white px-3 text-sm font-medium text-stone-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#D46F54] disabled:opacity-50"
              >
                {formatOptions.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
              <Button
                type="button"
                disabled={isFinalized || anyBusy}
                onClick={() => setDraftOpen(true)}
                className="min-h-11 rounded-xl bg-indigo-600 font-bold text-white hover:bg-indigo-700"
              >
                <Sparkles size={16} aria-hidden="true" /> Rascunhar a partir da ficha
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={isFinalized || anyBusy}
                onClick={() => setCorrectOpen(true)}
                className="min-h-11 rounded-xl border-indigo-300 bg-indigo-50 font-bold text-indigo-800 hover:bg-indigo-100"
              >
                <SpellCheck size={16} aria-hidden="true" /> Corrigir escrita
              </Button>
              <div className="ms-auto flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={anyBusy}
                  onClick={exportPdf}
                  className="min-h-11 rounded-xl font-bold"
                >
                  {busy.export
                    ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                    : <FileDown size={16} aria-hidden="true" />}
                  Exportar PDF
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => window.print()}
                  className="min-h-11 rounded-xl font-bold"
                >
                  <Printer size={16} aria-hidden="true" /> Imprimir
                </Button>
              </div>
            </div>
          </div>

          {/* Scrollable body */}
          <div className="report-scroll min-h-0 flex-1 overflow-y-auto overscroll-contain">
            <div className="mx-auto flex w-full max-w-6xl flex-col gap-4 px-3 py-4 sm:px-5 lg:flex-row lg:items-start">
              <div className="min-w-0 flex-1">
                {draftBanner && (
                  <div role="status" className="mb-4 flex items-start gap-3 rounded-2xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-900">
                    <Sparkles size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
                    <div className="min-w-0 flex-1">
                      <p className="font-bold">Rascunho gerado — revise antes de finalizar</p>
                      <p className="mt-0.5 text-indigo-800">
                        O texto foi montado a partir da ficha do paciente
                        {engineChip ? ` (${engineChip})` : ""}. Confira cada informação,
                        ajuste o que for necessário e só então salve e finalize.
                      </p>
                      {sources.length > 0 && (
                        <div className="mt-2">
                          <p className="text-xs font-bold uppercase tracking-wide text-indigo-700">Fontes utilizadas</p>
                          <ul className="mt-1 list-disc space-y-0.5 ps-5 text-indigo-800">
                            {sources.map((s, i) => <li key={i}>{sourceLabel(s)}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setDraftBanner(false)}
                      aria-label="Dispensar aviso de rascunho"
                      className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-indigo-700 hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                    >
                      <X size={18} aria-hidden="true" />
                    </button>
                  </div>
                )}

                {editedAfterReview && status === "draft" && (
                  <div role="status" className="mb-4 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                    <AlertTriangle size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
                    <p>
                      <span className="font-bold">Editado após a revisão.</span>{" "}
                      O relatório voltou para rascunho; marque como revisado novamente antes de finalizar.
                    </p>
                  </div>
                )}

                {lifecycleError && (
                  <div role="alert" className="mb-4 flex items-start gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
                    <ShieldCheck size={18} className="mt-0.5 shrink-0" aria-hidden="true" />
                    <p>{lifecycleError}</p>
                  </div>
                )}

                {/* A4-like page on stone */}
                <div ref={pageRef} className="report-print-area scroll-mt-4 rounded-2xl bg-stone-200/70 p-2 sm:p-5">
                  <div className="report-print-header">
                    <h1 style={{ fontSize: 20, fontWeight: 700 }}>{title}</h1>
                    {patientName && <p>{patientName}</p>}
                  </div>
                  <div className={`report-editor ${isFinalized ? "is-readonly" : ""}`}>
                    <div className="report-page-sheet mx-auto w-full max-w-[820px] rounded-md bg-white shadow-[0_10px_36px_-14px_rgba(41,37,36,0.45)] ring-1 ring-stone-200">
                      <ReactQuill
                        ref={quillRef}
                        theme="snow"
                        value={contentHtml}
                        onChange={handleEditorChange}
                        modules={QUILL_MODULES}
                        formats={QUILL_FORMATS}
                        readOnly={isFinalized}
                        useSemanticHTML={false}
                        placeholder="Escreva o relatório aqui ou use “Rascunhar a partir da ficha” para começar de um rascunho."
                      />
                    </div>
                  </div>
                </div>

                {/* Addendum (finalized only) */}
                {isFinalized && (
                  <section aria-labelledby="addendum-title" className="mt-4 rounded-2xl border border-stone-200 bg-white p-4 sm:p-5">
                    <h3 id="addendum-title" className="flex items-center gap-2 font-heading text-base font-bold text-stone-800">
                      <FilePlus2 size={18} className="text-[#D46F54]" aria-hidden="true" />
                      Adicionar adendo
                    </h3>
                    <p className="mt-1 text-sm text-stone-500">
                      O relatório finalizado não pode ser editado. Registre complementos
                      como adendo, que fica anexado ao documento.
                    </p>
                    <label htmlFor="addendum-text" className="sr-only">Texto do adendo</label>
                    <Textarea
                      id="addendum-text"
                      value={addendumText}
                      onChange={(e) => setAddendumText(e.target.value)}
                      rows={4}
                      placeholder="Texto do adendo…"
                      className="mt-3 min-h-11 bg-stone-50"
                    />
                    <Button
                      type="button"
                      disabled={!addendumText.trim() || anyBusy}
                      onClick={submitAddendum}
                      className="mt-3 min-h-11 w-full rounded-xl bg-[#D46F54] font-bold text-white hover:bg-[#B75C46] sm:w-auto"
                    >
                      {busy.addendum
                        ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                        : <FilePlus2 size={16} aria-hidden="true" />}
                      Adicionar adendo
                    </Button>
                  </section>
                )}

                {/* Version history */}
                {versions.length > 0 && (
                  <section aria-labelledby="versions-title" className="mt-4 rounded-2xl border border-stone-200 bg-white p-4 sm:p-5">
                    <h3 id="versions-title" className="flex items-center gap-2 font-heading text-base font-bold text-stone-800">
                      <History size={18} className="text-[#D46F54]" aria-hidden="true" />
                      Histórico de versões
                    </h3>
                    <ol className="mt-3 space-y-3">
                      {versions.map((version, i) => {
                        const when = version.created_at || version.date || version.updated_at;
                        const kind = version.type || version.action || version.kind || "versão";
                        const preview = stripHtml(version.content_html || version.content || "").trim();
                        return (
                          <li key={version.id ?? i} className="rounded-xl bg-stone-50 p-3 text-sm ring-1 ring-stone-100">
                            <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                              <span className="font-bold capitalize text-stone-700">
                                {version.version ? `Versão ${version.version}` : kind}
                              </span>
                              {version.status && (
                                <span className="text-xs font-semibold text-stone-500">
                                  {REPORT_STATUS_META[normalizeReportStatus(version.status)].label}
                                </span>
                              )}
                              {when && (
                                <time className="text-xs text-stone-500" dateTime={when}>
                                  {new Date(when).toLocaleString("pt-BR")}
                                </time>
                              )}
                              {(version.author || version.created_by) && (
                                <span className="text-xs text-stone-500">
                                  por {version.author || version.created_by}
                                </span>
                              )}
                            </div>
                            {preview && (
                              <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-stone-600">
                                {preview.slice(0, 400)}
                              </p>
                            )}
                          </li>
                        );
                      })}
                    </ol>
                  </section>
                )}
              </div>

              {/* Suggestion panel */}
              {suggestions.length > 0 && (
                <aside
                  aria-labelledby="suggestions-title"
                  className="order-first w-full shrink-0 rounded-2xl border border-indigo-200 bg-white shadow-sm lg:order-none lg:sticky lg:top-4 lg:w-[360px]"
                >
                  <div className="border-b border-stone-100 p-4">
                    <h3 id="suggestions-title" className="flex items-center gap-2 font-heading text-base font-bold text-stone-800">
                      <ListChecks size={18} className="text-indigo-600" aria-hidden="true" />
                      Sugestões de correção
                    </h3>
                    <p className="mt-1 text-sm text-stone-500" aria-live="polite">
                      {reviewedCount} de {suggestions.length}{" "}
                      {suggestions.length === 1 ? "revisada" : "revisadas"}
                      {correctMeta?.mode === "reescrita"
                        ? " · ortografia + redação"
                        : " · só ortografia e pontuação"}
                      {engineChip ? ` · ${engineChip}` : ""}
                    </p>
                    <div
                      className="mt-3 h-2 overflow-hidden rounded-full bg-stone-100"
                      role="progressbar"
                      aria-valuemin={0}
                      aria-valuemax={suggestions.length}
                      aria-valuenow={reviewedCount}
                      aria-label="Progresso da revisão das sugestões"
                    >
                      <div
                        className="h-full rounded-full bg-indigo-500 transition-all"
                        style={{ width: `${suggestions.length ? (reviewedCount / suggestions.length) * 100 : 0}%` }}
                      />
                    </div>
                    {pendingSuggestions.length > 0 ? (
                      <div className="mt-3 flex gap-2">
                        <Button
                          type="button"
                          onClick={acceptAllSuggestions}
                          className="min-h-11 flex-1 rounded-xl bg-emerald-600 font-bold text-white hover:bg-emerald-700"
                        >
                          <Check size={16} aria-hidden="true" /> Aceitar todas
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          onClick={rejectAllSuggestions}
                          className="min-h-11 flex-1 rounded-xl font-bold"
                        >
                          Rejeitar todas
                        </Button>
                      </div>
                    ) : (
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => setSuggestions([])}
                        className="mt-3 min-h-11 w-full rounded-xl font-bold"
                      >
                        Fechar painel
                      </Button>
                    )}
                  </div>
                  <ul className="max-h-[50dvh] space-y-3 overflow-y-auto p-4 lg:max-h-[calc(94dvh-320px)]">
                    {suggestions.map((sug) => (
                      <li
                        key={sug.id}
                        onMouseEnter={() => highlightSuggestion(sug)}
                        className={`rounded-xl border p-3 text-sm transition-opacity ${
                          sug.state === "pending"
                            ? "border-stone-200 bg-white"
                            : "border-stone-100 bg-stone-50 opacity-70"
                        }`}
                      >
                        <button
                          type="button"
                          disabled={sug.state !== "pending"}
                          onClick={() => highlightSuggestion(sug, true)}
                          onFocus={() => highlightSuggestion(sug)}
                          aria-label={`Localizar no texto: ${sug.original}`}
                          className="block w-full rounded-lg text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-default"
                        >
                          <span className="flex flex-wrap items-center gap-2">
                            {sug.category && (
                              <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-bold text-indigo-800 ring-1 ring-indigo-100">
                                {CATEGORY_LABELS[sug.category] || sug.category}
                              </span>
                            )}
                            {sug.state === "accepted" && (
                              <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700">
                                <Check size={14} aria-hidden="true" /> Aceita
                              </span>
                            )}
                            {sug.state === "rejected" && (
                              <span className="inline-flex items-center gap-1 text-xs font-bold text-stone-500">
                                <X size={14} aria-hidden="true" /> Rejeitada
                              </span>
                            )}
                            {sug.state === "stale" && (
                              <span className="inline-flex items-center gap-1 text-xs font-bold text-amber-700">
                                <AlertTriangle size={14} aria-hidden="true" /> Invalidada pela edição
                              </span>
                            )}
                          </span>
                          <span className="mt-2 block break-words">
                            <span className="font-semibold text-rose-700 line-through decoration-rose-300">
                              {sug.original || "(trecho vazio)"}
                            </span>
                            <span aria-hidden="true" className="mx-1.5 text-stone-400">→</span>
                            <span className="font-semibold text-emerald-700">
                              {sug.suggestion || "(remover)"}
                            </span>
                          </span>
                          {sug.reason && (
                            <span className="mt-1 block text-stone-500">{sug.reason}</span>
                          )}
                        </button>
                        {sug.state === "pending" && (
                          <div className="mt-3 flex gap-2">
                            <Button
                              type="button"
                              onClick={() => acceptSuggestion(sug)}
                              className="min-h-11 flex-1 rounded-xl bg-emerald-600 font-bold text-white hover:bg-emerald-700"
                            >
                              Aceitar
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              onClick={() => rejectSuggestion(sug)}
                              className="min-h-11 flex-1 rounded-xl font-bold"
                            >
                              Rejeitar
                            </Button>
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                </aside>
              )}
            </div>
          </div>

          {/* Footer lifecycle actions */}
          <div className="shrink-0 border-t border-stone-200 bg-white px-4 py-3 sm:px-6">
            <div className="flex flex-wrap items-center gap-2">
              {!isFinalized && (
                <>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={anyBusy}
                    onClick={() => saveDraft().catch(() => {})}
                    className="min-h-11 flex-1 rounded-xl font-bold sm:flex-none"
                  >
                    {busy.save
                      ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                      : <Save size={16} aria-hidden="true" />}
                    Salvar rascunho
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={anyBusy || status === "reviewed"}
                    onClick={() => { setAttested(false); setAttestMode("review"); }}
                    className="min-h-11 flex-1 rounded-xl border-sky-300 bg-sky-50 font-bold text-sky-800 hover:bg-sky-100 sm:flex-none"
                  >
                    <BadgeCheck size={16} aria-hidden="true" />
                    {status === "reviewed" ? "Revisado" : "Marcar como revisado"}
                  </Button>
                  <Button
                    type="button"
                    disabled={anyBusy || status !== "reviewed"}
                    title={status !== "reviewed"
                      ? "Marque o relatório como revisado antes de finalizar"
                      : undefined}
                    onClick={() => { setAttested(false); setAttestMode("finalize"); }}
                    className="min-h-11 flex-1 rounded-xl bg-[#D46F54] font-bold text-white hover:bg-[#B75C46] sm:flex-none"
                  >
                    <Lock size={16} aria-hidden="true" /> Finalizar
                  </Button>
                  {status !== "reviewed" && (
                    <p className="w-full text-xs text-stone-500 sm:w-auto">
                      Para finalizar, primeiro marque como revisado.
                    </p>
                  )}
                </>
              )}
              {isFinalized && (
                <p className="flex items-center gap-2 text-sm font-medium text-emerald-800">
                  <Lock size={16} aria-hidden="true" />
                  Relatório finalizado e somente leitura. Use adendos para complementar.
                </p>
              )}
              <Button
                type="button"
                variant="ghost"
                onClick={() => requestClose(false)}
                className="ms-auto min-h-11 rounded-xl font-bold text-stone-600"
              >
                Fechar
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* Correction mode choice */}
      <Dialog open={correctOpen} onOpenChange={setCorrectOpen}>
        <DialogContent className="hide-default-close w-[94vw] max-w-lg rounded-3xl bg-white p-6">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 font-heading text-xl text-stone-800">
              <SpellCheck size={20} className="text-indigo-600" aria-hidden="true" />
              Corrigir escrita
            </DialogTitle>
            <DialogDescription className="text-stone-500">
              Escolha o tipo de correção. Nenhuma alteração é aplicada
              automaticamente: você aceita ou rejeita cada sugestão.
            </DialogDescription>
          </DialogHeader>
          <fieldset className="space-y-3">
            <legend className="sr-only">Tipo de correção</legend>
            {[
              {
                value: "ortografia",
                title: "Só ortografia e pontuação",
                text: "Corrige grafia, acentuação e pontuação, sem mudar o seu texto.",
              },
              {
                value: "reescrita",
                title: "Ortografia + melhorar a redação",
                text: "Além da ortografia, sugere frases mais claras e bem construídas.",
              },
            ].map((option) => (
              <label
                key={option.value}
                className={`flex min-h-11 cursor-pointer items-start gap-3 rounded-2xl border p-4 transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-indigo-500 ${
                  correctMode === option.value
                    ? "border-indigo-400 bg-indigo-50"
                    : "border-stone-200 bg-white hover:border-stone-300"
                }`}
              >
                <input
                  type="radio"
                  name="correct-mode"
                  value={option.value}
                  checked={correctMode === option.value}
                  onChange={() => setCorrectMode(option.value)}
                  className="mt-1 h-5 w-5 shrink-0 accent-indigo-600"
                />
                <span>
                  <span className="block font-bold text-stone-800">{option.title}</span>
                  <span className="mt-0.5 block text-sm text-stone-500">{option.text}</span>
                </span>
              </label>
            ))}
          </fieldset>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={() => setCorrectOpen(false)}
              className="min-h-11 rounded-xl font-bold"
            >
              Cancelar
            </Button>
            <Button
              type="button"
              disabled={busy.correct}
              onClick={runCorrection}
              className="min-h-11 rounded-xl bg-indigo-600 font-bold text-white hover:bg-indigo-700"
            >
              {busy.correct
                ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                : <SpellCheck size={16} aria-hidden="true" />}
              {busy.correct ? "Analisando…" : "Analisar texto"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Draft from record */}
      <Dialog open={draftOpen} onOpenChange={setDraftOpen}>
        <DialogContent className="hide-default-close w-[94vw] max-w-lg rounded-3xl bg-white p-6">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 font-heading text-xl text-stone-800">
              <Sparkles size={20} className="text-indigo-600" aria-hidden="true" />
              Rascunhar a partir da ficha
            </DialogTitle>
            <DialogDescription className="text-stone-500">
              Um rascunho será montado com os dados da ficha do paciente
              {patientName ? ` (${patientName})` : ""}. Ele substitui o texto
              atual do editor e deve ser revisado antes de salvar.
            </DialogDescription>
          </DialogHeader>
          <div>
            <label htmlFor="draft-instructions" className="mb-1 block text-sm font-bold text-stone-700">
              Instruções adicionais <span className="font-normal text-stone-400">(opcional)</span>
            </label>
            <Textarea
              id="draft-instructions"
              value={draftInstructions}
              onChange={(e) => setDraftInstructions(e.target.value)}
              rows={3}
              placeholder="Ex.: destacar a evolução nas últimas sessões e a conduta sugerida."
              className="min-h-11 bg-stone-50"
            />
          </div>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={() => setDraftOpen(false)}
              className="min-h-11 rounded-xl font-bold"
            >
              Cancelar
            </Button>
            <Button
              type="button"
              disabled={busy.draft}
              onClick={runDraftFromRecord}
              className="min-h-11 rounded-xl bg-indigo-600 font-bold text-white hover:bg-indigo-700"
            >
              {busy.draft
                ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                : <Sparkles size={16} aria-hidden="true" />}
              {busy.draft ? "Gerando rascunho…" : "Gerar rascunho"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Review / finalize attestation */}
      <Dialog
        open={attestMode !== null}
        onOpenChange={(next) => { if (!next) { setAttestMode(null); setAttested(false); } }}
      >
        <DialogContent className="hide-default-close w-[94vw] max-w-lg rounded-3xl bg-white p-6">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 font-heading text-xl text-stone-800">
              {attestMode === "finalize"
                ? <Lock size={20} className="text-[#D46F54]" aria-hidden="true" />
                : <BadgeCheck size={20} className="text-sky-600" aria-hidden="true" />}
              {attestMode === "finalize" ? "Finalizar relatório" : "Marcar como revisado"}
            </DialogTitle>
            <DialogDescription className="text-stone-500">
              {attestMode === "finalize"
                ? "Depois de finalizado, o relatório fica somente leitura e só pode receber adendos."
                : "A revisão confirma que o conteúdo foi conferido e libera a finalização."}
              {dirty ? " As alterações atuais serão salvas antes." : ""}
            </DialogDescription>
          </DialogHeader>
          <label
            htmlFor="attestation"
            className="flex min-h-11 cursor-pointer items-start gap-3 rounded-2xl border border-stone-200 bg-stone-50 p-4 text-sm text-stone-700 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-[#D46F54]"
          >
            <Checkbox
              id="attestation"
              checked={attested}
              onCheckedChange={(checked) => setAttested(checked === true)}
              className="mt-0.5 h-5 w-5 shrink-0"
            />
            <span>
              Revisei o conteúdo deste relatório e confirmo que as informações
              estão corretas{attestMode === "finalize" ? " para finalização" : ""}.
            </span>
          </label>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <Button
              type="button"
              variant="outline"
              onClick={() => { setAttestMode(null); setAttested(false); }}
              className="min-h-11 rounded-xl font-bold"
            >
              Cancelar
            </Button>
            <Button
              type="button"
              disabled={!attested || anyBusy}
              onClick={confirmAttestation}
              className={`min-h-11 rounded-xl font-bold text-white ${
                attestMode === "finalize"
                  ? "bg-[#D46F54] hover:bg-[#B75C46]"
                  : "bg-sky-600 hover:bg-sky-700"
              }`}
            >
              {(busy.review || busy.finalize)
                ? <Loader2 size={16} className="animate-spin" aria-hidden="true" />
                : <Check size={16} aria-hidden="true" />}
              {attestMode === "finalize" ? "Confirmar e finalizar" : "Confirmar revisão"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Discard guard */}
      <Dialog open={discardOpen} onOpenChange={setDiscardOpen}>
        <DialogContent className="hide-default-close w-[94vw] max-w-sm rounded-3xl bg-white p-6 text-center">
          <DialogTitle className="font-heading text-lg text-stone-800">
            Descartar alterações?
          </DialogTitle>
          <DialogDescription className="text-sm text-stone-500">
            Há alterações não salvas neste relatório. Se fechar agora, elas serão perdidas.
          </DialogDescription>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Button
              type="button"
              variant="outline"
              onClick={() => setDiscardOpen(false)}
              className="min-h-11 flex-1 rounded-xl font-bold"
            >
              Continuar editando
            </Button>
            <Button
              type="button"
              onClick={() => { setDiscardOpen(false); onOpenChange(false); }}
              className="min-h-11 flex-1 rounded-xl bg-rose-600 font-bold text-white hover:bg-rose-700"
            >
              Descartar
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </>
  );
}
