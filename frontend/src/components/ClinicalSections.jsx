import React, { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  ShieldCheck, AlertTriangle, FileSignature, Target, ClipboardList,
  Plus, Trash2, CalendarClock, CheckCircle2, XCircle,
} from "lucide-react";

/* Workstream C (P0.2/P0.6/P0.7): consentimentos, plano terapêutico e
   anamnese por área. Textos de consentimento são MINUTAS pendentes de
   revisão jurídica — o aviso aparece sempre. Nenhuma sugestão automática
   de diagnóstico/conduta: objetivos são escritos pelo profissional. */

const STATUS_LABEL = {
  active: "Vigente", revoked: "Revogado", never_accepted: "Não assinado",
  completed: "Concluído", discontinued: "Interrompido",
  achieved: "Atingido", partially_achieved: "Parcialmente atingido",
  not_achieved: "Não atingido", draft: "Rascunho",
};
const fmtDate = (v) => (v ? new Date(v).toLocaleString("pt-BR") : "—");
const fmtDay = (v) => (v ? new Date(`${v}T12:00:00`).toLocaleDateString("pt-BR") : "—");
const errMsg = (e) => e?.response?.data?.detail || "Algo deu errado. Tente novamente.";

function SectionShell({ icon: Icon, title, subtitle, children }) {
  return (
    <section className="card-clinical p-4 sm:p-6 space-y-4">
      <header>
        <h3 className="font-heading text-xl font-semibold text-ink flex items-center gap-2">
          <Icon size={20} className="text-pine" aria-hidden="true" /> {title}
        </h3>
        {subtitle && <p className="text-sm text-ink-soft mt-1">{subtitle}</p>}
      </header>
      {children}
    </section>
  );
}

/* ================= Consentimentos ================= */
export function ConsentsSection({ patientId, portal = false }) {
  const qc = useQueryClient();
  const [openType, setOpenType] = useState(null);
  const [form, setForm] = useState({ name: "", role: "patient", relationship: "", scope: "", ack: false });
  const { data, isLoading, isError } = useQuery({
    queryKey: ["consents", patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/consents`)).data,
    enabled: !!patientId,
  });
  const invalidate = () => qc.invalidateQueries({ queryKey: ["consents", patientId] });
  const accept = useMutation({
    mutationFn: (tpl) => api.post(`/patients/${patientId}/consents`, {
      consent_type: tpl.consent_type,
      accepted_by_role: tpl.consent_type === "guardian_minor" ? "guardian" : form.role,
      accepted_by_name: form.name,
      relationship: form.relationship || null,
      scope_notes: form.scope || null,
      acknowledged: form.ack,
      template_version: tpl.version,
    }),
    onSuccess: () => { toast.success("Consentimento registrado."); setOpenType(null); invalidate(); },
    onError: (e) => toast.error(errMsg(e)),
  });
  const revoke = useMutation({
    mutationFn: (consentId) => api.post(`/patients/${patientId}/consents/${consentId}/revoke`, {}),
    onSuccess: () => { toast.success("Consentimento revogado."); invalidate(); },
    onError: (e) => toast.error(errMsg(e)),
  });

  if (isLoading) return <SectionShell icon={ShieldCheck} title="Consentimentos"><p className="text-sm text-ink-soft">Carregando…</p></SectionShell>;
  if (isError || !data) return <SectionShell icon={ShieldCheck} title="Consentimentos"><p className="text-sm text-rose-700">Não foi possível carregar os consentimentos.</p></SectionShell>;

  return (
    <SectionShell icon={ShieldCheck} title="Consentimentos"
      subtitle="Termos separados e revogáveis: teleatendimento, LGPD, gravação, compartilhamento e responsável por menor.">
      <p className="flex gap-2 text-sm bg-amber-50 border border-amber-200 text-amber-800 rounded-xl px-4 py-3">
        <AlertTriangle size={18} className="shrink-0" />
        <span><strong>MINUTA</strong> — os textos abaixo ainda precisam de revisão com advogado/DPO antes do uso real.</span>
      </p>
      {data.templates.length === 0 && (
        <p className="text-sm text-ink-soft">Nenhum termo de consentimento disponível no momento.</p>)}
      <div className="space-y-3">
        {data.templates.map((tpl) => {
          const summary = data.summary[tpl.consent_type] || {};
          const isOpen = openType === tpl.consent_type;
          const needsSign = summary.status !== "active" || summary.needs_new_acceptance;
          return (
            <article key={tpl.consent_type} className="border border-line rounded-2xl p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="font-semibold text-ink flex-1 min-w-[200px]">{tpl.title}</h4>
                <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${
                  summary.status === "active" ? "bg-emerald-100 text-emerald-700"
                  : summary.status === "revoked" ? "bg-rose-100 text-rose-700"
                  : "bg-mist text-ink-soft"}`}>
                  {STATUS_LABEL[summary.status] || summary.status}
                </span>
                {summary.needs_new_acceptance && (
                  <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-amber-100 text-amber-700">
                    Nova versão — assinar novamente
                  </span>)}
              </div>
              <p className="text-xs text-ink-soft mt-1">
                Versão {tpl.version}
                {summary.accepted_at && ` · aceito em ${fmtDate(summary.accepted_at)}`}
                {" · "}{tpl.legal_refs.join(" · ")}
              </p>
              <div className="flex flex-wrap gap-2 mt-3">
                <Button variant="outline" className="min-h-[44px]" onClick={() => setOpenType(isOpen ? null : tpl.consent_type)}>
                  <FileSignature size={14} className="mr-1" /> {isOpen ? "Fechar" : needsSign ? "Ler e assinar" : "Ver texto"}
                </Button>
                {summary.status === "active" && (
                  <Button variant="outline" className="min-h-[44px] text-rose-700 border-rose-200"
                    disabled={revoke.isPending}
                    onClick={() => window.confirm("Revogar este consentimento? Vale para o futuro; o histórico fica registrado.")
                      && revoke.mutate(summary.latest_consent_id)}>
                    Revogar
                  </Button>)}
              </div>
              {isOpen && (
                <div className="mt-4 space-y-3">
                  <div className="bg-mist border border-line rounded-xl p-4 max-h-72 overflow-y-auto whitespace-pre-wrap text-sm text-ink">
                    {tpl.body}
                  </div>
                  {needsSign && (
                    <div className="grid sm:grid-cols-2 gap-3">
                      <Input aria-label="Nome completo de quem aceita" placeholder="Nome completo de quem aceita" value={form.name}
                        onChange={(e) => setForm({ ...form, name: e.target.value })} />
                      {tpl.consent_type !== "guardian_minor" && (
                        <select aria-label="Quem está aceitando" className="border border-line rounded-md px-3 min-h-[44px] bg-white text-ink text-sm"
                          value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                          <option value="patient">Sou o(a) paciente</option>
                          <option value="guardian">Sou responsável legal</option>
                        </select>)}
                      {(form.role === "guardian" || tpl.consent_type === "guardian_minor") && (
                        <Input aria-label="Parentesco/vínculo (ex.: mãe)" placeholder="Parentesco/vínculo (ex.: mãe)" value={form.relationship}
                          onChange={(e) => setForm({ ...form, relationship: e.target.value })} />)}
                      {tpl.consent_type === "sharing_school_team" && (
                        <Input aria-label="Destinatários e finalidade (ex.: Escola X — relatório semestral)" placeholder="Destinatários e finalidade (ex.: Escola X — relatório semestral)"
                          value={form.scope} onChange={(e) => setForm({ ...form, scope: e.target.value })} />)}
                      <label className="flex min-h-[44px] items-start gap-2 text-sm text-ink sm:col-span-2">
                        <input type="checkbox" className="w-5 h-5 mt-0.5" checked={form.ack}
                          onChange={(e) => setForm({ ...form, ack: e.target.checked })} />
                        Li o termo acima, tirei minhas dúvidas e concordo.
                        {portal ? "" : " (Aceite colhido presencialmente e registrado pelo profissional.)"}
                      </label>
                      <Button className="min-h-[44px] bg-pine hover:bg-pine-dark text-white font-semibold"
                        disabled={accept.isPending || !form.ack || !form.name.trim()}
                        onClick={() => accept.mutate(tpl)}>
                        Registrar aceite
                      </Button>
                    </div>)}
                </div>)}
            </article>
          );
        })}
      </div>
      {data.consents.length > 0 && (
        <details className="text-sm">
          <summary className="flex min-h-[44px] cursor-pointer items-center font-semibold text-ink">Histórico de aceites e revogações ({data.consents.length})</summary>
          <ul className="mt-2 space-y-1.5 text-ink-soft">
            {data.consents.map((c) => (
              <li key={c.consent_id} className="flex gap-2">
                {c.status === "active"
                  ? <CheckCircle2 size={16} className="text-emerald-600 shrink-0" />
                  : <XCircle size={16} className="text-rose-500 shrink-0" />}
                <span>{c.title} — {STATUS_LABEL[c.status]} · {c.accepted_by_name}
                  ({c.accepted_by_role === "guardian" ? "responsável" : "paciente"})
                  {" · "}{fmtDate(c.accepted_at)} · versão {c.template_version}
                  {c.revoked_at && ` · revogado em ${fmtDate(c.revoked_at)}`}</span>
              </li>))}
          </ul>
        </details>)}
    </SectionShell>
  );
}

/* ================= Plano terapêutico ================= */
export function TherapeuticPlanSection({ patientId }) {
  const qc = useQueryClient();
  const [showPlanForm, setShowPlanForm] = useState(false);
  const [planForm, setPlanForm] = useState({ title: "", start_date: "", reassessment_date: "", discharge_criterion: "" });
  const [goalForms, setGoalForms] = useState({});
  const { data: plans = [], isLoading, isError } = useQuery({
    queryKey: ["therapeutic-plans", patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/therapeutic-plans`)).data,
    enabled: !!patientId,
  });
  const invalidate = () => qc.invalidateQueries({ queryKey: ["therapeutic-plans", patientId] });
  const createPlan = useMutation({
    mutationFn: () => api.post("/therapeutic-plans", {
      patient_id: patientId,
      title: planForm.title || null,
      start_date: planForm.start_date || null,
      reassessment_date: planForm.reassessment_date || null,
      discharge_criterion: planForm.discharge_criterion || null,
    }),
    onSuccess: () => { toast.success("Plano terapêutico criado."); setShowPlanForm(false); invalidate(); },
    onError: (e) => toast.error(errMsg(e)),
  });
  const createGoal = useMutation({
    mutationFn: (planId) => {
      const g = goalForms[planId] || {};
      return api.post(`/therapeutic-plans/${planId}/goals`, {
        description: g.description, term: g.term || "short",
        baseline: g.baseline || null, target_criterion: g.target_criterion || null,
        deadline: g.deadline || null,
      });
    },
    onSuccess: (_d, planId) => {
      toast.success("Objetivo adicionado.");
      setGoalForms((s) => ({ ...s, [planId]: {} })); invalidate();
    },
    onError: (e) => toast.error(errMsg(e)),
  });
  const updateGoal = useMutation({
    mutationFn: ({ planId, goalId, status }) =>
      api.patch(`/therapeutic-plans/${planId}/goals/${goalId}`, { status }),
    onSuccess: invalidate, onError: (e) => toast.error(errMsg(e)),
  });
  const deleteGoal = useMutation({
    mutationFn: ({ planId, goalId }) => api.delete(`/therapeutic-plans/${planId}/goals/${goalId}`),
    onSuccess: invalidate, onError: (e) => toast.error(errMsg(e)),
  });
  const setGoal = (planId, patch) =>
    setGoalForms((s) => ({ ...s, [planId]: { ...(s[planId] || {}), ...patch } }));

  return (
    <SectionShell icon={Target} title="Plano terapêutico"
      subtitle="Objetivos mensuráveis de curto e longo prazo, escritos pelo profissional — linha de base, critério-alvo, prazo, critério de alta e reavaliação programada.">
      <Button variant="outline" className="min-h-[44px]" onClick={() => setShowPlanForm(!showPlanForm)}>
        <Plus size={16} className="mr-1" /> Novo plano
      </Button>
      {showPlanForm && (
        <div className="grid sm:grid-cols-2 gap-3 border border-line rounded-2xl p-4">
          <Input aria-label="Título do plano (ex.: Plano 2027)" placeholder="Título do plano (ex.: Plano 2027)" value={planForm.title}
            onChange={(e) => setPlanForm({ ...planForm, title: e.target.value })} />
          <label className="text-sm text-ink-soft">Início
            <Input type="date" value={planForm.start_date}
              onChange={(e) => setPlanForm({ ...planForm, start_date: e.target.value })} /></label>
          <label className="text-sm text-ink-soft">Reavaliação programada
            <Input type="date" value={planForm.reassessment_date}
              onChange={(e) => setPlanForm({ ...planForm, reassessment_date: e.target.value })} /></label>
          <Textarea className="sm:col-span-2" placeholder="Critério de alta (quando o tratamento pode ser encerrado)"
            value={planForm.discharge_criterion}
            onChange={(e) => setPlanForm({ ...planForm, discharge_criterion: e.target.value })} />
          <Button className="min-h-[44px] bg-pine hover:bg-pine-dark text-white font-semibold"
            disabled={createPlan.isPending} onClick={() => createPlan.mutate()}>Criar plano</Button>
        </div>)}
      {isLoading && <p className="text-sm text-ink-soft">Carregando…</p>}
      {isError && <p className="text-sm text-rose-700">Não foi possível carregar o plano terapêutico.</p>}
      {!isLoading && plans.length === 0 && (
        <p className="rounded-xl border border-dashed border-line p-4 text-sm text-ink-soft">Nenhum plano terapêutico registrado ainda. Crie o primeiro plano para registrar objetivos mensuráveis.</p>)}
      {plans.map((plan) => {
        const g = goalForms[plan.plan_id] || {};
        return (
          <article key={plan.plan_id} className="border border-line rounded-2xl p-4 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <h4 className="font-semibold text-ink flex-1 min-w-[180px]">{plan.title || "Plano terapêutico"}</h4>
              <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-mist text-ink-soft">
                {STATUS_LABEL[plan.status] || plan.status}</span>
              {plan.reassessment_overdue && (
                <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-rose-100 text-rose-700 flex items-center gap-1">
                  <CalendarClock size={12} /> Reavaliação vencida há {plan.reassessment_days_overdue} dia(s)
                </span>)}
            </div>
            <p className="text-sm text-ink-soft">
              Início: {fmtDay(plan.start_date)} · Reavaliação: {fmtDay(plan.reassessment_date)}
              {plan.discharge_criterion && <><br />Critério de alta: {plan.discharge_criterion}</>}
            </p>
            {["short", "long"].map((term) => {
              const goals = (plan.goals || []).filter((x) => x.term === term);
              if (!goals.length) return null;
              return (
                <div key={term}>
                  <h5 className="text-xs font-medium uppercase tracking-wide text-ink-soft">
                    Objetivos de {term === "short" ? "curto" : "longo"} prazo</h5>
                  <ul className="mt-1.5 space-y-2">
                    {goals.map((goal) => (
                      <li key={goal.goal_id} className="bg-mist border border-line rounded-xl p-3 text-sm">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold text-ink flex-1 min-w-[180px]">{goal.description}</span>
                          {goal.deadline_overdue && (
                            <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-rose-100 text-rose-700">Prazo vencido</span>)}
                          <select aria-label="Status do objetivo" className="border border-line rounded-md px-2 min-h-[44px] bg-white text-sm text-ink"
                            value={goal.status}
                            onChange={(e) => updateGoal.mutate({ planId: plan.plan_id, goalId: goal.goal_id, status: e.target.value })}>
                            {["active", "achieved", "partially_achieved", "not_achieved", "discontinued"].map((s) => (
                              <option key={s} value={s}>{STATUS_LABEL[s]}</option>))}
                          </select>
                          <button type="button" aria-label="Excluir objetivo" className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg text-ink-soft hover:text-rose-700 hover:bg-rose-50"
                            onClick={() => window.confirm("Excluir este objetivo?")
                              && deleteGoal.mutate({ planId: plan.plan_id, goalId: goal.goal_id })}>
                            <Trash2 size={15} /></button>
                        </div>
                        <p className="text-ink-soft mt-1">
                          {goal.baseline && <>Linha de base: {goal.baseline}<br /></>}
                          {goal.target_criterion && <>Critério-alvo: {goal.target_criterion}<br /></>}
                          {goal.deadline && <>Prazo: {fmtDay(goal.deadline)}</>}
                          {goal.achieved_at && <> · Atingido em {fmtDate(goal.achieved_at)}</>}
                        </p>
                      </li>))}
                  </ul>
                </div>);
            })}
            <div className="grid sm:grid-cols-2 gap-3 border-t border-line pt-3">
              <Input className="sm:col-span-2" placeholder="Novo objetivo (o que deve mudar, de forma observável)"
                value={g.description || ""} onChange={(e) => setGoal(plan.plan_id, { description: e.target.value })} />
              <select aria-label="Prazo do objetivo" className="border border-line rounded-md px-3 min-h-[44px] bg-white text-ink text-sm"
                value={g.term || "short"} onChange={(e) => setGoal(plan.plan_id, { term: e.target.value })}>
                <option value="short">Curto prazo</option>
                <option value="long">Longo prazo</option>
              </select>
              <label className="text-sm text-ink-soft">Prazo
                <Input type="date" value={g.deadline || ""}
                  onChange={(e) => setGoal(plan.plan_id, { deadline: e.target.value })} /></label>
              <Textarea aria-label="Linha de base (como está hoje, com medida observável)" placeholder="Linha de base (como está hoje, com medida observável)"
                value={g.baseline || ""} onChange={(e) => setGoal(plan.plan_id, { baseline: e.target.value })} />
              <Textarea aria-label="Critério-alvo (como saberemos que atingiu)" placeholder="Critério-alvo (como saberemos que atingiu)"
                value={g.target_criterion || ""} onChange={(e) => setGoal(plan.plan_id, { target_criterion: e.target.value })} />
              <Button variant="outline" className="min-h-[44px]" disabled={createGoal.isPending || !(g.description || "").trim()}
                onClick={() => createGoal.mutate(plan.plan_id)}>
                <Plus size={15} className="mr-1" /> Adicionar objetivo</Button>
            </div>
          </article>);
      })}
    </SectionShell>
  );
}

/* ================= Anamnese por área ================= */
export function AnamneseSection({ patientId }) {
  const qc = useQueryClient();
  const [area, setArea] = useState("voz");
  const [answers, setAnswers] = useState({});
  const [editingId, setEditingId] = useState(null);
  const { data: templates = [] } = useQuery({
    queryKey: ["anamnese-templates"],
    queryFn: async () => (await api.get("/anamnese/templates")).data,
  });
  const { data: anamneses = [], isError } = useQuery({
    queryKey: ["anamneses", patientId],
    queryFn: async () => (await api.get(`/patients/${patientId}/anamneses`)).data,
    enabled: !!patientId,
  });
  const template = templates.find((t) => t.area === area);
  const invalidate = () => qc.invalidateQueries({ queryKey: ["anamneses", patientId] });
  const save = useMutation({
    mutationFn: (status) => editingId
      ? api.patch(`/anamneses/${editingId}`, { answers, status })
      : api.post("/anamneses", { patient_id: patientId, area, answers, status, filled_by: "professional" }),
    onSuccess: () => { toast.success("Anamnese salva."); setEditingId(null); setAnswers({}); invalidate(); },
    onError: (e) => toast.error(errMsg(e)),
  });

  return (
    <SectionShell icon={ClipboardList} title="Anamnese por área"
      subtitle="História clínica estruturada por área (voz, linguagem, motricidade orofacial, disfagia, fluência, audiologia). Perguntas genéricas — sem itens ou escores de protocolos licenciados.">
      {isError && <p className="text-sm text-rose-700">Não foi possível carregar as anamneses.</p>}
      {!isError && anamneses.length === 0 && (
        <p className="text-sm text-ink-soft">Nenhuma anamnese registrada ainda — escolha a área abaixo para começar.</p>)}
      {anamneses.length > 0 && (
        <ul className="space-y-1.5 text-sm">
          {anamneses.map((a) => (
            <li key={a.anamnese_id} className="flex flex-wrap items-center gap-2 border border-line rounded-xl px-3 py-2">
              <span className="font-semibold text-ink flex-1 min-w-[160px]">
                {templates.find((t) => t.area === a.area)?.title || a.area}</span>
              <span className="text-xs font-semibold px-2 py-0.5 rounded-full bg-mist text-ink-soft">
                {STATUS_LABEL[a.status] || a.status}</span>
              <span className="text-ink-soft">{fmtDate(a.updated_at || a.created_at)}</span>
              <Button variant="outline" className="min-h-[44px]" onClick={() => {
                setArea(a.area); setAnswers(a.answers || {}); setEditingId(a.anamnese_id);
              }}>Abrir / editar</Button>
            </li>))}
        </ul>)}
      <div className="flex flex-wrap gap-2">
        {templates.map((t) => (
          <button key={t.area} onClick={() => { setArea(t.area); setAnswers({}); setEditingId(null); }}
            aria-pressed={area === t.area}
            className={`min-h-[44px] px-3.5 py-2 rounded-full text-sm font-semibold border ${
              area === t.area ? "bg-pine text-white border-pine"
              : "bg-white text-ink-soft border-line hover:border-pine"}`}>
            {t.title.replace("Anamnese — ", "")}
          </button>))}
      </div>
      {template && (
        <div className="space-y-4">
          <p className="text-xs text-ink-soft">{template.notice}</p>
          {template.fields.map((field) => (
            <label key={field.id} className="block text-sm font-semibold text-ink">
              {field.label}{field.required && <span className="text-rose-500"> *</span>}
              {field.type === "select" ? (
                <select className="mt-1.5 w-full border border-line rounded-md px-3 min-h-[44px] bg-white text-ink font-normal"
                  value={answers[field.id] || ""}
                  onChange={(e) => setAnswers({ ...answers, [field.id]: e.target.value })}>
                  <option value="">Selecione…</option>
                  {field.options.map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <Textarea className="mt-1.5 font-normal" rows={2} value={answers[field.id] || ""}
                  onChange={(e) => setAnswers({ ...answers, [field.id]: e.target.value })} />
              )}
            </label>))}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" className="min-h-[44px]" disabled={save.isPending} onClick={() => save.mutate("draft")}>
              Salvar rascunho</Button>
            <Button className="min-h-[44px] bg-pine hover:bg-pine-dark text-white font-semibold"
              disabled={save.isPending} onClick={() => save.mutate("completed")}>
              {editingId ? "Salvar anamnese" : "Registrar anamnese"}</Button>
            {editingId && (
              <Button variant="ghost" className="min-h-[44px]" onClick={() => { setEditingId(null); setAnswers({}); }}>
                Cancelar edição</Button>)}
          </div>
        </div>)}
    </SectionShell>
  );
}
