import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { StatCard } from "@/components/StatCard";
import { EmptyState } from "@/components/EmptyState";
import {
  Users, Calendar, CalendarDays, FileText, AlertTriangle,
  ArrowRight, Building2, Video, Wallet, MessageSquareText,
} from "lucide-react";

const UFS = ["AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA","PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"];

const KPI = ({ label, value, icon, testid }) => (
  <div data-testid={testid}>
    <StatCard label={label} value={value} icon={icon} className="h-full p-4 sm:p-5" />
  </div>
);

const formatTime = (iso) => {
  try {
    return new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  } catch { return iso; }
};

// "Dra. Helena Demo" -> "Helena" (evita "Boa noite, Dra..")
const firstName = (name) =>
  (name || "").replace(/^(dra?\.?|fono\.?)\s+/i, "").trim().split(/\s+/)[0] || "Doutor(a)";

export default function Dashboard() {
  const { user, checkAuth } = useAuth();
  const [profileOpen, setProfileOpen] = useState(false);
  const [prof, setProf] = useState({ crfa_number: "", crfa_state: "", professional_name: "" });
  const [savingProf, setSavingProf] = useState(false);
  const needsProfile = user?.role === "doctor" && !user?.crfa_number;

  const saveProfile = async () => {
    setSavingProf(true);
    try {
      await api.patch("/auth/profile", prof);
      await checkAuth();
      toast.success("Perfil profissional completo!");
      setProfileOpen(false);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Erro ao salvar perfil");
    } finally { setSavingProf(false); }
  };

  const { data: stats } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: async () => (await api.get("/dashboard/stats")).data,
  });

  const now = new Date();
  const greeting = now.getHours() < 12 ? "Bom dia" : now.getHours() < 18 ? "Boa tarde" : "Boa noite";

  return (
    <div className="page-shell animate-in fade-in duration-500">

      {/* Alerta de Perfil CRFa */}
      {needsProfile && (
        <div className="mb-6 bg-amber-50 border border-amber-200 rounded-2xl p-5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-full bg-amber-100 flex items-center justify-center text-amber-700 shrink-0" aria-hidden="true">
              <AlertTriangle size={20} />
            </div>
            <div>
              <div className="font-heading font-semibold text-amber-900">Complete seu perfil profissional</div>
              <div className="text-sm text-amber-800 font-medium">Informe seu CRFa para desbloquear todos os recursos clínicos.</div>
            </div>
          </div>
          <Button onClick={() => setProfileOpen(true)} className="min-h-[44px] bg-amber-700 hover:bg-amber-800 text-white rounded-xl w-full sm:w-auto font-semibold">
            Completar agora
          </Button>
        </div>
      )}

      {/* Cabeçalho da página (sem cartão) */}
      <div className="mb-6 flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="font-heading text-3xl sm:text-4xl font-semibold tracking-tight text-ink">
            {greeting}, {firstName(user?.name)}.
          </h1>
          <p className="text-ink-soft text-sm mt-1 font-medium capitalize">
            {now.toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}
          </p>
        </div>
        {user?.role === "doctor" && (
          <nav aria-label="Atalhos do dia" className="flex flex-wrap gap-2">
            <Link to="/packages" className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-line bg-white px-4 text-sm font-semibold text-ink hover:border-pine hover:text-pine-dark transition-colors">
              <Wallet size={16} aria-hidden="true" /> Faturamento
            </Link>
            <Link to="/copilot" className="inline-flex min-h-[44px] items-center gap-2 rounded-xl border border-line bg-white px-4 text-sm font-semibold text-ink hover:border-pine hover:text-pine-dark transition-colors">
              <MessageSquareText size={16} aria-hidden="true" /> Copiloto
            </Link>
          </nav>
        )}
      </div>

      {/* Contadores (uma única vez; 2 colunas no mobile) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4 mb-6">
        <KPI testid="kpi-patients" label="Pacientes ativos" value={stats?.total_patients ?? "—"} icon={Users} />
        <KPI testid="kpi-today" label="Sessões hoje" value={stats?.appointments_today ?? "—"} icon={Calendar} />
        <KPI testid="kpi-week" label="Próxima semana" value={stats?.appointments_week ?? "—"} icon={CalendarDays} />
        <KPI testid="kpi-records" label="Evoluções SOAP" value={stats?.records_count ?? "—"} icon={FileText} />
      </div>

      {/* Agenda de hoje */}
      <section aria-labelledby="dashboard-hoje" className="card-clinical p-4 sm:p-6 flex flex-col">
        <div className="flex items-center justify-between gap-3 mb-4 border-b border-line pb-4">
          <h2 id="dashboard-hoje" className="font-heading text-xl sm:text-2xl font-semibold text-ink tracking-tight">Sessões de hoje</h2>
          <Link to="/agenda" className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-mist px-4 text-sm font-semibold text-pine-dark hover:bg-sage/50 transition-colors">
            Ver agenda <ArrowRight size={14} aria-hidden="true" />
          </Link>
        </div>

        {(stats?.today_list ?? []).length === 0 ? (
          <EmptyState
            icon={Calendar}
            title="Nenhuma sessão programada para hoje"
            description="Novos agendamentos aparecem aqui assim que forem criados na agenda."
            action={(
              <Link to="/agenda" className="inline-flex min-h-[44px] items-center rounded-xl bg-pine px-4 text-sm font-semibold text-white hover:bg-pine-dark transition-colors">
                Abrir agenda
              </Link>
            )}
          />
        ) : (
          <ul className="divide-y divide-line">
            {stats.today_list.map((apt) => (
              <li key={apt.appointment_id} className="py-3 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="w-1.5 h-10 rounded-full bg-pine shrink-0" aria-hidden="true"></div>
                  <div className="min-w-0">
                    <div className="font-semibold text-ink truncate">{apt.patient_name}</div>
                    <div className="text-xs font-medium text-ink-soft flex items-center gap-1.5 mt-0.5">
                      {apt.mode === "clinic" ? (
                        <><Building2 size={13} aria-hidden="true" /> Presencial</>
                      ) : (
                        <><Video size={13} className="text-pine" aria-hidden="true" /> Teleconsulta</>
                      )}
                    </div>
                  </div>
                </div>
                <time className="text-sm font-semibold font-mono bg-mist text-ink px-3 py-1.5 rounded-lg shrink-0">
                  {formatTime(apt.start)}
                </time>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Modal Profile CRFa */}
      <Dialog open={profileOpen} onOpenChange={setProfileOpen}>
        <DialogContent className="max-w-md bg-mist rounded-2xl">
          <DialogHeader className="bg-white p-5 border-b border-line"><DialogTitle className="font-heading">Perfil profissional CRFa</DialogTitle></DialogHeader>
          <div className="space-y-4 p-5">
            <div>
              <Label htmlFor="prof-name" className="text-xs font-semibold text-ink-soft mb-1 block">Nome profissional completo</Label>
              <Input id="prof-name" data-testid="prof-name-input" value={prof.professional_name} onChange={(e) => setProf({ ...prof, professional_name: e.target.value })} className="h-11 bg-white" />
            </div>
            <div className="grid grid-cols-3 gap-4">
              <div className="col-span-2">
                <Label htmlFor="prof-crfa" className="text-xs font-semibold text-ink-soft mb-1 block">Nº CRFa</Label>
                <Input id="prof-crfa" data-testid="prof-crfa-input" placeholder="Ex.: 12345" value={prof.crfa_number} onChange={(e) => setProf({ ...prof, crfa_number: e.target.value })} className="h-11 bg-white" />
              </div>
              <div>
                <Label className="text-xs font-semibold text-ink-soft mb-1 block">UF</Label>
                <Select value={prof.crfa_state} onValueChange={(v) => setProf({ ...prof, crfa_state: v })}>
                  <SelectTrigger aria-label="UF do CRFa" className="h-11 bg-white"><SelectValue placeholder="UF" /></SelectTrigger>
                  <SelectContent>{UFS.map((u) => <SelectItem key={u} value={u}>{u}</SelectItem>)}</SelectContent>
                </Select>
              </div>
            </div>
            <p className="text-xs font-medium text-ink-soft uppercase tracking-wide mt-2">Declaração sob as penas da lei.</p>
            <Button data-testid="save-profile-btn" onClick={saveProfile} disabled={savingProf} className="w-full min-h-[44px] bg-pine hover:bg-pine-dark text-white font-semibold rounded-xl mt-2">
              {savingProf ? "Salvando…" : "Salvar perfil"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

    </div>
  );
}
