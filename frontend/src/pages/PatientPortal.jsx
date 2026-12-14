import { VERSION_LABEL } from "@/constants/version";
import React, { useState, useEffect, useMemo } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/context/AuthContext";
import api from "@/lib/api";
import {
  Calendar, Mic, BookHeart, User, Download, Play, CheckCircle2,
  ChevronRight, Bell, LogOut, Settings, X, AudioLines, MessageSquare,
  Type, ShieldCheck, Pause,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { ConsentsSection } from "@/components/ClinicalSections";

/* "A voz como linha": a onda semanal é identidade, progresso e feedback.
   Paleta: tinta #173F35, pinho #0E6B5C, coral #C7512F (ação), ocre #E9A13B. */
const INK = "#173F35", PINE = "#0E6B5C", CORAL = "#C7512F", OCHRE = "#E9A13B";
const MIST = "#EEF3F0", SAGE = "#DCE8E1", TEXT2 = "#46524D", LINE = "#D8E0DA";

function WeekWave({ activities }) {
  // Altura da barra = treinos concluídos naquele dia da semana (dados reais).
  const days = useMemo(() => {
    const totals = Array(7).fill(0), done = Array(7).fill(0);
    activities.forEach((a) => (a.days_completed || []).forEach((d, i) => {
      if (i < 7) { totals[i] += 1; if (d) done[i] += 1; }
    }));
    return totals.map((t, i) => ({ ratio: t ? done[i] / t : 0, has: t > 0 }));
  }, [activities]);
  const doneDays = days.filter((d) => d.ratio > 0).length;
  const labels = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"];
  return (
    <section aria-label={`Sua semana: treino feito em ${doneDays} de 7 dias`} className="py-2">
      <div className="flex items-end justify-between gap-2 h-20" aria-hidden="true">
        {days.map((d, i) => (
          <div key={i} className="flex-1 flex flex-col items-center gap-2">
            <div className="w-full max-w-[34px] rounded-t-md transition-all duration-500"
              style={{ height: `${14 + d.ratio * 52}px`,
                       background: d.ratio > 0 ? OCHRE : SAGE }} />
            <span className="text-[13px]" style={{ color: TEXT2 }}>{labels[i]}</span>
          </div>
        ))}
      </div>
      <p className="text-[15px] mt-1" style={{ color: TEXT2 }}>
        {doneDays === 0 ? "Sua semana começa com o treino de hoje."
          : `Você treinou em ${doneDays} ${doneDays === 1 ? "dia" : "dias"} desta semana. Continue no seu ritmo.`}
      </p>
    </section>
  );
}

export default function PatientPortal() {
  const { logout } = useAuth();
  const qc = useQueryClient();
  const [activeTab, setActiveTab] = useState("home");
  const [selectedActivity, setSelectedActivity] = useState(null);
  const [selectedDiary, setSelectedDiary] = useState(null);
  const [diaryStep, setDiaryStep] = useState(0);
  const [diaryAnswers, setDiaryAnswers] = useState({});
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [textScale, setTextScale] = useState(
    () => Number(localStorage.getItem("@vox_text_scale")) || 1);
  const [notifSettings, setNotifSettings] = useState({
    whatsapp: true, sessionReminders: true, diaryAlerts: true, vocalTips: false });
  const [showInstall, setShowInstall] = useState(
    () => !localStorage.getItem("@vox_install_dismissed"));
  const [deferredPrompt, setDeferredPrompt] = useState(null);

  useEffect(() => {
    const handler = (e) => { e.preventDefault(); setDeferredPrompt(e); };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);
  useEffect(() => { localStorage.setItem("@vox_text_scale", String(textScale)); }, [textScale]);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["patient_portal_dashboard"],
    queryFn: async () => (await api.get("/portal/dashboard")).data,
  });
  useEffect(() => { if (data?.settings) setNotifSettings(data.settings); }, [data]);

  const completeActivity = useMutation({
    mutationFn: (a) => api.post("/portal/activities/complete",
      { activity_id: a.id || a.activity_id, title: a.title }),
    onSuccess: () => {
      toast.success("Treino registrado. Sua clínica já pode ver.");
      setSelectedActivity(null);
      qc.invalidateQueries({ queryKey: ["patient_portal_dashboard"] });
    },
    onError: () => toast.error("Não foi possível registrar. Tente de novo."),
  });
  const submitDiary = useMutation({
    mutationFn: (d) => api.post("/portal/diaries/submit",
      { diary_id: d.id, title: d.title, answers: diaryAnswers }),
    onSuccess: () => {
      toast.success("Diário enviado para a clínica.");
      setSelectedDiary(null); setDiaryAnswers({}); setDiaryStep(0);
      qc.invalidateQueries({ queryKey: ["patient_portal_dashboard"] });
    },
    onError: () => toast.error("Erro ao enviar o diário."),
  });
  const saveSettings = useMutation({
    mutationFn: (s) => api.post("/portal/settings", s),
    onSuccess: () => { toast.success("Preferências salvas."); setIsSettingsOpen(false); },
    onError: () => toast.error("Erro ao salvar as preferências."),
  });

  if (isLoading) return (
    <div className="min-h-screen flex items-center justify-center" style={{ background: MIST }}>
      <p className="text-[17px]" style={{ color: INK }}>Carregando seus treinos…</p>
    </div>);
  if (isError) return (
    <div className="min-h-screen flex items-center justify-center px-6" style={{ background: MIST }}>
      <p className="text-[17px] text-center" style={{ color: INK }}>
        Não conseguimos carregar seus dados. Verifique a conexão e recarregue a página.</p>
    </div>);

  const { patient, nextSession, diaries = [], activities = [] } = data || {};
  const today = activities[0];
  const fmtSession = (v) => v ? new Date(v).toLocaleString("pt-BR",
    { weekday: "long", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" }) : null;
  const fontSize = `${17 * textScale}px`;

  const nav = [
    { id: "home", icon: Calendar, label: "Hoje" },
    { id: "activities", icon: Mic, label: "Treinos" },
    { id: "diary", icon: BookHeart, label: "Diário" },
    { id: "consents", icon: ShieldCheck, label: "Termos" },
    { id: "profile", icon: User, label: "Perfil" },
  ];

  return (
    <div className="min-h-screen pb-28" style={{ background: MIST, color: INK, fontSize }}>
      <div className="mx-auto w-full max-w-2xl px-5">
        <header className="pt-8 pb-2">
          <p className="text-[15px]" style={{ color: TEXT2 }}>VoxIntelligence</p>
          <h1 className="font-heading text-[32px] leading-tight font-bold">
            Olá, {patient?.first_name || "paciente"}</h1>
        </header>

        {showInstall && deferredPrompt && (
          <div className="flex items-center justify-between gap-3 rounded-xl px-4 py-3 my-3"
               style={{ background: SAGE }}>
            <p className="text-[15px]">Instale o app para abrir seus treinos mais rápido.</p>
            <div className="flex gap-2 shrink-0">
              <button className="min-h-[48px] px-4 rounded-lg text-white font-bold"
                style={{ background: PINE }}
                onClick={async () => { deferredPrompt.prompt(); await deferredPrompt.userChoice; setShowInstall(false); }}>
                Instalar</button>
              <button aria-label="Fechar aviso de instalação" className="min-h-[48px] min-w-[48px]"
                onClick={() => { localStorage.setItem("@vox_install_dismissed", "1"); setShowInstall(false); }}>
                <X size={20} /></button>
            </div>
          </div>
        )}

        {activeTab === "home" && (
          <main>
            <WeekWave activities={activities} />
            {today ? (
              <section aria-label="Treino de hoje" className="rounded-2xl p-6 mt-4 text-white"
                       style={{ background: INK }}>
                <p className="text-[15px]" style={{ color: OCHRE }}>Treino de hoje</p>
                <h2 className="font-heading text-[26px] font-bold leading-snug mt-1">{today.title}</h2>
                <p className="mt-2 text-[16px] leading-relaxed" style={{ color: SAGE }}>
                  {today.description || today.desc || "Exercício prescrito pela sua clínica."}</p>
                <button onClick={() => setSelectedActivity(today)}
                  className="mt-5 w-full min-h-[60px] rounded-xl text-white text-[18px] font-bold flex items-center justify-center gap-2"
                  style={{ background: CORAL }}>
                  <Play size={22} aria-hidden /> Começar o treino
                </button>
                <p className="mt-3 text-[14px] flex items-center gap-2" style={{ color: SAGE }}>
                  <Pause size={16} aria-hidden /> Se doer ou cansar muito, pare e avise a clínica.</p>
              </section>
            ) : (
              <section className="rounded-2xl p-6 mt-4 bg-white" style={{ border: `1px solid ${LINE}` }}>
                <h2 className="font-heading text-[22px] font-bold">Nenhum treino para hoje</h2>
                <p className="mt-1" style={{ color: TEXT2 }}>
                  Descanse a voz. Novos exercícios aparecem aqui quando a clínica prescrever.</p>
              </section>
            )}

            {activities.length > 1 && (
              <section aria-label="Outros treinos" className="mt-6">
                <h2 className="font-heading text-[20px] font-bold mb-2">Também nesta semana</h2>
                {activities.slice(1).map((a) => (
                  <button key={a.id} onClick={() => setSelectedActivity(a)}
                    className="w-full text-left bg-white rounded-xl px-5 py-4 mb-3 flex items-center justify-between min-h-[64px]"
                    style={{ border: `1px solid ${LINE}` }}>
                    <span><span className="font-bold block">{a.title}</span>
                      <span className="text-[14px]" style={{ color: TEXT2 }}>
                        {(a.days_completed || []).filter(Boolean).length} de {(a.days_completed || []).length || 7} dias feitos</span></span>
                    <ChevronRight size={22} aria-hidden style={{ color: TEXT2 }} />
                  </button>
                ))}
              </section>
            )}

            {diaries.length > 0 && (
              <button onClick={() => setActiveTab("diary")}
                className="w-full text-left bg-white rounded-xl px-5 py-4 mt-2 flex items-center justify-between min-h-[64px]"
                style={{ border: `1px solid ${LINE}` }}>
                <span className="flex items-center gap-3">
                  <BookHeart size={24} aria-hidden style={{ color: PINE }} />
                  <span><span className="font-bold block">Diário da clínica</span>
                    <span className="text-[14px]" style={{ color: TEXT2 }}>
                      {diaries.length} questionário{diaries.length > 1 ? "s" : ""} esperando você</span></span>
                </span>
                <ChevronRight size={22} aria-hidden style={{ color: TEXT2 }} />
              </button>
            )}

            <section aria-label="Próxima sessão" className="mt-8 mb-4">
              <h2 className="font-heading text-[20px] font-bold mb-3">Próxima sessão</h2>
              <div className="flex gap-4">
                <div className="flex flex-col items-center" aria-hidden>
                  <span className="w-3 h-3 rounded-full mt-2" style={{ background: OCHRE }} />
                  <span className="w-px flex-1" style={{ background: LINE }} />
                </div>
                <div className="pb-2">
                  {nextSession ? (<>
                    <p className="font-bold text-[18px] capitalize">{fmtSession(nextSession.start_time || nextSession.start)}</p>
                    <p className="flex items-center gap-2 mt-1" style={{ color: TEXT2 }}>
                      <CheckCircle2 size={18} aria-hidden style={{ color: PINE }} />
                      {nextSession.mode === "telehealth" ? "Teleatendimento" : "Na clínica"}</p>
                  </>) : <p style={{ color: TEXT2 }}>Nenhuma sessão marcada. Fale com a recepção da clínica.</p>}
                </div>
              </div>
            </section>
          </main>
        )}

        {activeTab === "activities" && (
          <main className="pt-4">
            <h2 className="font-heading text-[26px] font-bold">Seus treinos</h2>
            <WeekWave activities={activities} />
            {activities.length === 0
              ? <p style={{ color: TEXT2 }}>Nenhum treino prescrito no momento.</p>
              : activities.map((a) => (
                <button key={a.id} onClick={() => setSelectedActivity(a)}
                  className="w-full text-left bg-white rounded-xl px-5 py-4 mb-3 flex items-center justify-between min-h-[72px]"
                  style={{ border: `1px solid ${LINE}` }}>
                  <span className="flex items-center gap-3">
                    <AudioLines size={26} aria-hidden style={{ color: PINE }} />
                    <span><span className="font-bold block">{a.title}</span>
                      <span className="text-[14px]" style={{ color: TEXT2 }}>
                        {(a.days_completed || []).filter(Boolean).length}/{(a.days_completed || []).length || 7} dias</span></span>
                  </span>
                  <Play size={22} aria-hidden style={{ color: CORAL }} />
                </button>))}
          </main>
        )}

        {activeTab === "diary" && (
          <main className="pt-4">
            <h2 className="font-heading text-[26px] font-bold">Diário</h2>
            <p className="mb-5" style={{ color: TEXT2 }}>
              Suas respostas ajudam a clínica a acompanhar sua voz entre as sessões.</p>
            {diaries.length === 0
              ? <p style={{ color: TEXT2 }}>Nenhum diário ativo agora.</p>
              : diaries.map((d) => (
                <div key={d.id} className="bg-white rounded-xl p-5 mb-3" style={{ border: `1px solid ${LINE}` }}>
                  <h3 className="font-bold text-[18px]">{d.title}</h3>
                  {d.desc && <p className="mt-1" style={{ color: TEXT2 }}>{d.desc}</p>}
                  <button className="mt-4 w-full min-h-[56px] rounded-xl text-white font-bold"
                    style={{ background: PINE }}
                    onClick={() => { setDiaryAnswers({}); setDiaryStep(0); setSelectedDiary(d); }}>
                    Responder ({d.questions?.length || 1} perguntas)</button>
                </div>))}
          </main>
        )}

        {activeTab === "consents" && patient?.patient_id && (
          <main className="pt-4">
            <h2 className="font-heading text-[26px] font-bold mb-4">Consentimentos</h2>
            <ConsentsSection patientId={patient.patient_id} portal />
          </main>
        )}

        {activeTab === "profile" && (
          <main className="pt-4">
            <h2 className="font-heading text-[26px] font-bold mb-4">Perfil</h2>
            <div className="bg-white rounded-xl p-5 mb-4" style={{ border: `1px solid ${LINE}` }}>
              <p className="font-bold text-[19px]">{patient?.name || "Paciente"}</p>
              <p style={{ color: TEXT2 }}>{patient?.email}</p>
            </div>
            <div className="bg-white rounded-xl p-5 mb-4" style={{ border: `1px solid ${LINE}` }}>
              <p className="font-bold flex items-center gap-2"><Type size={20} aria-hidden /> Tamanho do texto</p>
              <div className="flex gap-2 mt-3" role="group" aria-label="Tamanho do texto">
                {[1, 1.125, 1.25].map((s) => (
                  <button key={s} aria-pressed={textScale === s} onClick={() => setTextScale(s)}
                    className="flex-1 min-h-[52px] rounded-lg font-bold"
                    style={textScale === s
                      ? { background: PINE, color: "#fff" }
                      : { background: MIST, color: INK, border: `1px solid ${LINE}` }}>
                    {s === 1 ? "Normal" : s === 1.125 ? "Grande" : "Maior"}</button>
                ))}
              </div>
            </div>
            <button onClick={() => setIsSettingsOpen(true)}
              className="w-full bg-white rounded-xl px-5 min-h-[60px] mb-3 flex items-center gap-3 font-bold"
              style={{ border: `1px solid ${LINE}` }}>
              <Bell size={22} aria-hidden style={{ color: PINE }} /> Avisos e lembretes</button>
            <p className="flex gap-2 text-[14px] px-1 mb-4" style={{ color: TEXT2 }}>
              <ShieldCheck size={18} aria-hidden className="shrink-0" />
              Seus dados de saúde são usados só pela sua clínica, conforme a LGPD.
              Você pode pedir acesso ou correção à clínica.</p>
            <button onClick={logout}
              className="w-full bg-white rounded-xl px-5 min-h-[60px] flex items-center gap-3 font-bold"
              style={{ border: `1px solid ${LINE}`, color: "#B3261E" }}>
              <LogOut size={22} aria-hidden /> Sair</button>
          </main>
        )}
      </div>

      <Dialog open={!!selectedActivity} onOpenChange={() => setSelectedActivity(null)}>
        <DialogContent className="max-w-md w-[92vw] rounded-2xl p-0 overflow-hidden" style={{ background: "#fff" }}>
          <div className="p-6 text-white" style={{ background: INK }}>
            <DialogTitle className="font-heading text-[24px] leading-tight">
              {selectedActivity?.title}</DialogTitle>
            <p className="mt-1 text-[15px]" style={{ color: SAGE }}>Exercício prescrito pela sua clínica</p>
          </div>
          <div className="p-6">
            <p className="leading-relaxed whitespace-pre-wrap text-[17px]">
              {selectedActivity?.description || selectedActivity?.desc || "Siga a orientação da sua clínica."}</p>
            <p className="mt-4 flex gap-2 text-[15px]" style={{ color: TEXT2 }}>
              <Pause size={18} aria-hidden className="shrink-0" />
              Pare se sentir dor, tontura ou cansaço forte — e avise a clínica.</p>
          </div>
          <div className="px-6 pb-6 flex flex-col gap-3">
            <Button disabled={completeActivity.isPending}
              onClick={() => completeActivity.mutate(selectedActivity)}
              className="w-full min-h-[60px] rounded-xl text-white text-[17px] font-bold"
              style={{ background: CORAL }}>
              {completeActivity.isPending ? "Registrando…" : "Terminei o treino de hoje"}</Button>
            <Button variant="outline" onClick={() => setSelectedActivity(null)}
              className="w-full min-h-[52px] rounded-xl font-bold">Fazer depois</Button>
          </div>
        </DialogContent>
      </Dialog>

      <Dialog open={!!selectedDiary} onOpenChange={() => setSelectedDiary(null)}>
        <DialogContent className="max-w-md w-[92vw] rounded-2xl p-6" style={{ background: "#fff" }}>
          <DialogTitle className="font-heading text-[22px]">{selectedDiary?.title}</DialogTitle>
          {selectedDiary?.questions?.length ? (() => {
            const qs = selectedDiary.questions;
            const q = qs[diaryStep];
            const options = [
              { v: 0, label: "Nada" }, { v: 3, label: "Um pouco" },
              { v: 5, label: "Moderado" }, { v: 8, label: "Bastante" },
              { v: 10, label: "Muito" }];
            return (
              <div className="mt-4">
                <p className="text-[14px]" style={{ color: TEXT2 }}>
                  Pergunta {diaryStep + 1} de {qs.length}</p>
                <div className="h-2 rounded-full mt-2 mb-5" style={{ background: SAGE }} aria-hidden>
                  <div className="h-2 rounded-full transition-all"
                    style={{ background: OCHRE, width: `${((diaryStep + 1) / qs.length) * 100}%` }} />
                </div>
                <p className="text-[19px] font-bold leading-snug">{q}</p>
                <div className="grid gap-2 mt-5" role="radiogroup" aria-label={q}>
                  {options.map((o) => (
                    <button key={o.v} role="radio" aria-checked={diaryAnswers[diaryStep] === o.v}
                      onClick={() => setDiaryAnswers({ ...diaryAnswers, [diaryStep]: o.v })}
                      className="min-h-[56px] rounded-xl px-4 text-left font-bold text-[16px]"
                      style={diaryAnswers[diaryStep] === o.v
                        ? { background: PINE, color: "#fff" }
                        : { background: MIST, color: INK, border: `1px solid ${LINE}` }}>
                      {o.label}</button>
                  ))}
                </div>
                <div className="flex gap-3 mt-6">
                  {diaryStep > 0 && (
                    <Button variant="outline" className="min-h-[56px] px-5 rounded-xl font-bold"
                      onClick={() => setDiaryStep(diaryStep - 1)}>Voltar</Button>)}
                  {diaryStep < qs.length - 1 ? (
                    <Button disabled={diaryAnswers[diaryStep] === undefined}
                      className="flex-1 min-h-[56px] rounded-xl text-white font-bold"
                      style={{ background: CORAL }}
                      onClick={() => setDiaryStep(diaryStep + 1)}>Continuar</Button>
                  ) : (
                    <Button disabled={diaryAnswers[diaryStep] === undefined || submitDiary.isPending}
                      className="flex-1 min-h-[56px] rounded-xl text-white font-bold"
                      style={{ background: CORAL }}
                      onClick={() => submitDiary.mutate(selectedDiary)}>
                      {submitDiary.isPending ? "Enviando…" : "Enviar diário"}</Button>
                  )}
                </div>
              </div>);
          })() : <p className="mt-3" style={{ color: TEXT2 }}>Nenhuma pergunta cadastrada.</p>}
        </DialogContent>
      </Dialog>

      <Dialog open={isSettingsOpen} onOpenChange={setIsSettingsOpen}>
        <DialogContent className="max-w-md w-[92vw] rounded-2xl p-6" style={{ background: "#fff" }}>
          <DialogTitle className="font-heading text-[22px]">Avisos e lembretes</DialogTitle>
          <div className="mt-4 space-y-2">
            {[
              ["whatsapp", "WhatsApp", MessageSquare],
              ["sessionReminders", "Lembretes de sessão", Calendar],
              ["diaryAlerts", "Alertas de diário", BookHeart],
              ["vocalTips", "Dicas de cuidado vocal", AudioLines],
            ].map(([key, label, Icon]) => (
              <label key={key} className="flex items-center justify-between gap-3 rounded-xl px-4 min-h-[60px] cursor-pointer"
                     style={{ background: MIST }}>
                <span className="flex items-center gap-3 font-bold">
                  <Icon size={20} aria-hidden style={{ color: PINE }} />{label}</span>
                <input type="checkbox" className="w-6 h-6" style={{ accentColor: PINE }}
                  checked={!!notifSettings[key]}
                  onChange={(e) => setNotifSettings({ ...notifSettings, [key]: e.target.checked })} />
              </label>
            ))}
          </div>
          <Button disabled={saveSettings.isPending}
            onClick={() => saveSettings.mutate(notifSettings)}
            className="w-full min-h-[56px] rounded-xl text-white font-bold mt-5"
            style={{ background: PINE }}>
            {saveSettings.isPending ? "Salvando…" : "Salvar"}</Button>
        </DialogContent>
      </Dialog>

      <footer className="text-center text-[13px] font-bold pb-28 pt-2" style={{ color: TEXT2 }}>
        VoxIntelligence · {VERSION_LABEL}
      </footer>

      <nav aria-label="Navegação do portal"
        className="fixed bottom-0 left-0 right-0 bg-white z-40"
        style={{ borderTop: `1px solid ${LINE}`, paddingBottom: "env(safe-area-inset-bottom)" }}>
        <div className="mx-auto max-w-2xl flex">
          {nav.map((item) => (
            <button key={item.id} onClick={() => setActiveTab(item.id)}
              aria-current={activeTab === item.id ? "page" : undefined}
              className="flex-1 min-h-[64px] flex flex-col items-center justify-center gap-1"
              style={{ color: activeTab === item.id ? CORAL : TEXT2 }}>
              <item.icon size={24} aria-hidden />
              <span className="text-[13px] font-bold">{item.label}</span>
              <span aria-hidden className="h-[3px] w-8 rounded-full"
                style={{ background: activeTab === item.id ? OCHRE : "transparent" }} />
            </button>
          ))}
        </div>
      </nav>
    </div>
  );
}
