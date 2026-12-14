import React, { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { toast } from "sonner";
import { Activity, Download, FileText, Send } from "lucide-react";
import api from "@/lib/api";

const TYPES = [
  { key: "declaracao", label: "Declaração (comparecimento/acompanhamento)" },
  { key: "atestado", label: "Atestado" },
  { key: "relatorio", label: "Relatório fonoaudiológico" },
  { key: "parecer", label: "Parecer fonoaudiológico" },
  { key: "laudo", label: "Laudo fonoaudiológico" },
];

const selectClass =
  "h-11 w-full rounded-xl border border-line bg-white px-3 text-sm font-medium text-ink";
const labelClass = "text-sm font-semibold text-ink mb-1.5 block";

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function Documents() {
  const [patients, setPatients] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [generated, setGenerated] = useState(null);
  const [loading, setLoading] = useState(false);
  const [deliveryChannel, setDeliveryChannel] = useState("presencial");
  const [form, setForm] = useState({
    patient_id: "", document_type: "declaracao", recipient: "", purpose: "",
    body: "", reason: "", rest_days: "", start_date: "",
    period_start: "", period_end: "", city: "", cid: "", cif: "",
    include_codes_consent: false,
  });
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  useEffect(() => {
    api.get("/patients")
      .then(({ data }) => setPatients(Array.isArray(data) ? data : []))
      .catch(() => toast.error("Não foi possível carregar os pacientes."));
  }, []);

  const loadDocuments = (patientId) => {
    if (!patientId) { setDocuments([]); return; }
    api.get(`/documents?patient_id=${encodeURIComponent(patientId)}`)
      .then(({ data }) => setDocuments(Array.isArray(data) ? data : []))
      .catch(() => setDocuments([]));
  };

  useEffect(() => { loadDocuments(form.patient_id); }, [form.patient_id]);

  const generate = async (e) => {
    e.preventDefault();
    if ((form.cid || form.cif) && !form.include_codes_consent) {
      toast.error("CID/CIF exigem o consentimento de inclusão marcado.");
      return;
    }
    setLoading(true);
    try {
      const payload = {
        ...form,
        rest_days: form.rest_days === "" ? null : Number(form.rest_days),
        body: form.body || null, reason: form.reason || null,
        start_date: form.start_date || null,
        period_start: form.period_start || null,
        period_end: form.period_end || null,
        city: form.city || null, cid: form.cid || null, cif: form.cif || null,
      };
      const { data } = await api.post("/documents", payload);
      setGenerated(data);
      (data.warnings || []).forEach((w) => toast.warning(w));
      toast.success("Documento gerado (sem assinatura eletrônica — assine antes de entregar).");
      loadDocuments(form.patient_id);
    } catch (error) {
      toast.error("Não foi possível gerar", {
        description: error.response?.data?.detail || "Verifique os campos.",
      });
    } finally {
      setLoading(false);
    }
  };

  const downloadPdf = async (doc) => {
    try {
      const { data } = await api.get(`/documents/${doc.document_id}/pdf`,
        { responseType: "blob" });
      downloadBlob(data, `${doc.document_type}_${doc.patient_name || "paciente"}.pdf`);
    } catch {
      toast.error("Não foi possível baixar o PDF.");
    }
  };

  const registerDelivery = async (doc) => {
    try {
      await api.post(`/documents/${doc.document_id}/delivery`,
        { channel: deliveryChannel, recipient_name: doc.recipient });
      toast.success("Entrega registrada no prontuário.");
      loadDocuments(form.patient_id);
      if (generated?.document_id === doc.document_id) {
        const { data } = await api.get(`/documents/${doc.document_id}`);
        setGenerated(data);
      }
    } catch (error) {
      toast.error("Não foi possível registrar a entrega", {
        description: error.response?.data?.detail || "",
      });
    }
  };

  const exportJson = async (path, filename) => {
    try {
      const { data } = await api.get(path, { responseType: "blob" });
      downloadBlob(data, filename);
      toast.success("Exportação gerada e registrada em auditoria.");
    } catch (error) {
      toast.error("Não foi possível exportar", {
        description: error.response?.data?.detail || "",
      });
    }
  };

  return (
    <div className="p-4 sm:p-6 md:p-10 max-w-6xl mx-auto space-y-8">
      <div>
        <h1 className="font-heading text-2xl sm:text-3xl font-bold text-ink">Documentos da clínica</h1>
        <p className="text-sm text-ink-soft mt-2 max-w-3xl leading-relaxed">
          Declarações, atestados, pareceres e laudos da Resolução CFFa nº 645/2021,
          gerados a partir do prontuário com destinatário e finalidade. Relatórios de
          evolução do paciente ficam na ficha, em Relatórios — aqui saem os documentos
          formais da clínica. CID/CIF só entram com o consentimento marcado, e o
          documento sai <strong className="text-ink">sem assinatura eletrônica</strong>:
          assine antes de entregar e registre a entrega.
        </p>
      </div>

      <form onSubmit={generate} className="bg-white border border-line rounded-2xl p-5 sm:p-6 space-y-4">
        <h2 className="font-heading text-lg font-bold text-ink">Emitir documento</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <Label htmlFor="doc-patient" className={labelClass}>Paciente</Label>
            <select id="doc-patient" required className={selectClass} value={form.patient_id}
              onChange={(e) => set("patient_id", e.target.value)}>
              <option value="">Selecione…</option>
              {patients.map((p) => (
                <option key={p.patient_id} value={p.patient_id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <Label htmlFor="doc-type" className={labelClass}>Tipo de documento</Label>
            <select id="doc-type" className={selectClass} value={form.document_type}
              onChange={(e) => set("document_type", e.target.value)}>
              {TYPES.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
            </select>
          </div>
          <div>
            <Label htmlFor="doc-recipient" className={labelClass}>Destinatário</Label>
            <Input id="doc-recipient" required placeholder="Ex.: Escola Municipal, Dr. Fulano, operadora"
              value={form.recipient} onChange={(e) => set("recipient", e.target.value)}
              className="h-11 bg-white" />
          </div>
          <div>
            <Label htmlFor="doc-purpose" className={labelClass}>Finalidade</Label>
            <Input id="doc-purpose" required placeholder="Ex.: justificar ausência, continuidade do tratamento"
              value={form.purpose} onChange={(e) => set("purpose", e.target.value)}
              className="h-11 bg-white" />
          </div>
          <div>
            <Label htmlFor="doc-period-start" className={labelClass}>Período (início)</Label>
            <Input id="doc-period-start" type="date" value={form.period_start}
              onChange={(e) => set("period_start", e.target.value)} className="h-11 bg-white" />
          </div>
          <div>
            <Label htmlFor="doc-period-end" className={labelClass}>Período (fim)</Label>
            <Input id="doc-period-end" type="date" value={form.period_end}
              onChange={(e) => set("period_end", e.target.value)} className="h-11 bg-white" />
          </div>
        </div>

        {form.document_type === "atestado" && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="md:col-span-1">
              <Label htmlFor="doc-reason" className={labelClass}>Motivo</Label>
              <Input id="doc-reason" placeholder="Ex.: repouso vocal orientado" value={form.reason}
                onChange={(e) => set("reason", e.target.value)} className="h-11 bg-white" />
            </div>
            <div>
              <Label htmlFor="doc-rest-days" className={labelClass}>Dias de afastamento/repouso</Label>
              <Input id="doc-rest-days" type="number" min="0" max="365" value={form.rest_days}
                onChange={(e) => set("rest_days", e.target.value)} className="h-11 bg-white" />
            </div>
            <div>
              <Label htmlFor="doc-start-date" className={labelClass}>A partir de</Label>
              <Input id="doc-start-date" type="date" value={form.start_date}
                onChange={(e) => set("start_date", e.target.value)} className="h-11 bg-white" />
            </div>
          </div>
        )}

        <div>
          <Label htmlFor="doc-body" className={labelClass}>
            Texto clínico do profissional
            {(form.document_type === "parecer" || form.document_type === "laudo")
              ? " (obrigatório — o sistema não gera conclusão clínica)"
              : " (opcional)"}
          </Label>
          <Textarea id="doc-body" rows={5} value={form.body}
            onChange={(e) => set("body", e.target.value)}
            placeholder="Escreva a síntese/conclusão clínica. Os dados de sessões e protocolos são anexados automaticamente a partir do prontuário."
            className="bg-white" />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <Label htmlFor="doc-city" className={labelClass}>Cidade (local da assinatura)</Label>
            <Input id="doc-city" value={form.city} onChange={(e) => set("city", e.target.value)}
              className="h-11 bg-white" />
          </div>
          <div>
            <Label htmlFor="doc-cid" className={labelClass}>CID (opcional)</Label>
            <Input id="doc-cid" value={form.cid} onChange={(e) => set("cid", e.target.value)}
              className="h-11 bg-white" />
          </div>
          <div>
            <Label htmlFor="doc-cif" className={labelClass}>CIF (opcional)</Label>
            <Input id="doc-cif" value={form.cif} onChange={(e) => set("cif", e.target.value)}
              className="h-11 bg-white" />
          </div>
        </div>
        <label className="flex items-start gap-2 text-sm text-ink">
          <input type="checkbox" className="mt-0.5" checked={form.include_codes_consent}
            onChange={(e) => set("include_codes_consent", e.target.checked)} />
          <span>
            Há consentimento para incluir CID/CIF neste documento (CFFa
            645/2021). Sem esta marcação, nenhum código é incluído — nem
            automaticamente do prontuário.
          </span>
        </label>

        <Button type="submit" disabled={loading}
          className="h-11 bg-pine hover:bg-pine-dark text-white font-semibold rounded-xl">
          {loading ? <Activity className="animate-spin mr-2" size={18} /> : <FileText className="mr-2" size={18} />}
          Gerar documento
        </Button>
        {!form.patient_id && (
          <p className="text-sm text-ink-soft">Selecione o paciente acima para emitir e ver os documentos já gerados para ele.</p>
        )}
      </form>

      {generated && (
        <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 space-y-4">
          <h2 className="font-heading font-bold text-ink">{generated.title} — prévia</h2>
          <pre className="whitespace-pre-wrap text-sm leading-relaxed text-ink bg-mist border border-line rounded-xl p-4 font-sans overflow-x-auto">
            {generated.content_text}
          </pre>
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={() => downloadPdf(generated)} variant="outline"
              className="h-10 rounded-xl font-semibold border-line text-ink">
              <Download size={16} className="mr-2" /> Baixar PDF
            </Button>
            <label htmlFor="doc-delivery-channel" className="sr-only">Canal de entrega</label>
            <select id="doc-delivery-channel" className={`${selectClass} w-auto`} value={deliveryChannel}
              onChange={(e) => setDeliveryChannel(e.target.value)}>
              <option value="presencial">Entrega presencial</option>
              <option value="email">E-mail</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="portal">Portal do paciente</option>
              <option value="outro">Outro</option>
            </select>
            <Button onClick={() => registerDelivery(generated)} variant="outline"
              className="h-10 rounded-xl font-semibold border-line text-ink">
              <Send size={16} className="mr-2" /> Registrar entrega
            </Button>
            <span className="text-sm text-ink-soft">
              Entregas registradas: {(generated.deliveries || []).length}
            </span>
          </div>
        </div>
      )}

      {form.patient_id && (
        <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
          <h2 className="font-heading text-lg font-bold text-ink mb-4">Documentos deste paciente</h2>
          {documents.length === 0 && (
            <p className="text-sm text-ink-soft">Nenhum documento emitido para este paciente ainda.</p>
          )}
          <div className="space-y-2">
            {documents.map((doc) => (
              <div key={doc.document_id}
                className="flex flex-wrap items-center gap-3 border border-line rounded-xl p-3 text-sm">
                <span className="font-semibold text-ink">{doc.title}</span>
                <span className="text-ink-soft">para {doc.recipient}</span>
                <span className="text-sm text-ink-soft">
                  {String(doc.created_at || "").slice(0, 10)} · entregas: {(doc.deliveries || []).length}
                </span>
                <span className="flex-1" />
                <Button size="sm" variant="outline" className="rounded-lg font-semibold border-line text-ink"
                  onClick={() => { setGenerated(doc); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                  Ver
                </Button>
                <Button size="sm" variant="outline" className="rounded-lg font-semibold border-line text-ink"
                  aria-label={`Baixar PDF de ${doc.title}`}
                  onClick={() => downloadPdf(doc)}>
                  PDF
                </Button>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 space-y-3">
        <h2 className="font-heading text-lg font-bold text-ink">Exportação de dados (JSON)</h2>
        <p className="text-sm text-ink-soft max-w-3xl leading-relaxed">
          Portabilidade do prontuário e plano de saída: exporte um paciente ou
          a clínica inteira em JSON estruturado. A exportação é registrada em
          auditoria e nunca inclui senhas, tokens ou chaves. Anexos/áudios vão
          como metadados — baixe os arquivos pela ficha do paciente.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button variant="outline" className="h-10 rounded-xl font-semibold border-line text-ink"
            disabled={!form.patient_id}
            onClick={() => exportJson(`/export/patients/${form.patient_id}`, "prontuario.json")}>
            <Download size={16} className="mr-2" /> Exportar paciente selecionado
          </Button>
          <Button variant="outline" className="h-10 rounded-xl font-semibold border-line text-ink"
            onClick={() => exportJson("/export/clinic", "exportacao_clinica.json")}>
            <Download size={16} className="mr-2" /> Exportar clínica inteira
          </Button>
        </div>
      </div>
    </div>
  );
}
