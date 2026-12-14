import React, { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";
import api from "@/lib/api";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Stethoscope, Headset } from "lucide-react";

import { TickMark } from "@/components/TickMark";


const ROLES = [
  { id: "doctor", icon: Stethoscope, title: "Sou Fonoaudiólogo(a)", desc: "Acesso completo — requer validação CRFa." },
  { id: "secretary", icon: Headset, title: "Sou Secretária(o)", desc: "Foco em agenda e cadastro de pacientes." },
];
const UFS = ["AC","AL","AP","AM","BA","CE","DF","ES","GO","MA","MT","MS","MG","PA","PB","PR","PE","PI","RJ","RN","RS","RO","RR","SC","SP","SE","TO"];

export default function RoleSelect() {
  const { user, checkAuth, loading } = useAuth();
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [crfa, setCrfa] = useState({ crfa_number: "", crfa_state: "", professional_name: "" });
  const navigate = useNavigate();

  useEffect(() => {
    if (!loading && !user) {
      navigate("/");
    }
  }, [loading, user, navigate]);

  if (loading || !user) return null;

  const confirm = async () => {
    if (!selected) return;
    if (selected === "doctor") {
      if (!crfa.professional_name || !crfa.crfa_number || !crfa.crfa_state) {
        toast.error("Preencha todos os dados do CRFa");
        return;
      }
    }
    setBusy(true);
    try {
      await api.post("/auth/role", { role: selected, ...(selected === "doctor" ? crfa : {}) });
      await checkAuth();
      toast.success("Perfil profissional configurado!");
      navigate("/dashboard");
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Falha ao definir perfil");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-mist py-12 sm:py-16 px-4 sm:px-6">
      <div className="max-w-3xl mx-auto">
        <div className="text-center mb-10">
          <div className="w-12 h-12 rounded-xl bg-pine text-white flex items-center justify-center mx-auto mb-4"><TickMark size={28} variant="light" /></div>
          <div className="text-sm text-ink-soft font-bold">Bem-vindo(a), {user.name?.split(" ")[0]}</div>
          <h1 className="font-heading text-3xl sm:text-4xl font-bold text-ink tracking-tight mt-3">Como você vai usar o VoxIntelligence?</h1>
          <p className="text-ink mt-3 text-sm">Pacientes acessam somente via <b>convite do doutor</b>.</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {ROLES.map((r) => (
            <button
              key={r.id}
              data-testid={`role-${r.id}`}
              onClick={() => setSelected(r.id)}
              aria-pressed={selected === r.id}
              className={`text-left bg-white border rounded-2xl p-6 transition-colors ${
                selected === r.id ? "border-pine ring-2 ring-pine/20" : "border-line hover:border-pine"
              }`}
            >
              <div className="w-11 h-11 rounded-xl bg-sage text-pine-dark flex items-center justify-center mb-4">
                <r.icon size={20} aria-hidden="true" />
              </div>
              <div className="font-heading font-bold text-ink text-lg">{r.title}</div>
              <div className="text-sm text-ink-soft mt-1.5">{r.desc}</div>
            </button>
          ))}
        </div>

        {selected === "doctor" && (
          <div className="mt-8 bg-white border border-line rounded-2xl p-6">
            <div className="text-sm text-ink font-bold mb-4">Validação profissional CRFa</div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-3">
                <Label htmlFor="crfa-name" className="text-sm font-bold text-ink mb-1 block">Nome profissional completo</Label>
                <Input id="crfa-name" data-testid="crfa-name-input" placeholder="Ex.: Dra. Maria Silva" value={crfa.professional_name} onChange={(e) => setCrfa({ ...crfa, professional_name: e.target.value })} className="h-11" />
              </div>
              <div className="md:col-span-2">
                <Label htmlFor="crfa-number" className="text-sm font-bold text-ink mb-1 block">Número CRFa</Label>
                <Input id="crfa-number" data-testid="crfa-number-input" placeholder="Ex.: 12345" value={crfa.crfa_number} onChange={(e) => setCrfa({ ...crfa, crfa_number: e.target.value })} className="h-11" />
              </div>
              <div>
                <Label htmlFor="crfa-state" className="text-sm font-bold text-ink mb-1 block">UF</Label>
                <Select value={crfa.crfa_state} onValueChange={(v) => setCrfa({ ...crfa, crfa_state: v })}>
                  <SelectTrigger id="crfa-state" data-testid="crfa-state-select" className="h-11"><SelectValue placeholder="UF" /></SelectTrigger>
                  <SelectContent>{UFS.map((u) => <SelectItem key={u} value={u}>{u}</SelectItem>)}</SelectContent>
                </Select>
              </div>
            </div>
            <p className="text-sm text-ink-soft mt-3">Ao confirmar, você declara sob as penas da lei que os dados profissionais são verdadeiros e passíveis de verificação.</p>
          </div>
        )}

        <div className="mt-10 flex justify-center">
          <button
            data-testid="confirm-role-btn"
            disabled={!selected || busy}
            onClick={confirm}
            className="bg-pine hover:bg-pine-dark disabled:opacity-40 text-white rounded-xl px-10 py-3 text-sm font-bold transition-colors"
          >
            {busy ? "Configurando…" : "Continuar"}
          </button>
        </div>
      </div>
    </div>
  );
}