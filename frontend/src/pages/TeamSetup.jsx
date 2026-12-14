import React, { useState, useEffect } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";
import { ShieldCheck, User, Lock, Phone, Activity } from "lucide-react";

import { TickMark } from "@/components/TickMark";

import api from "@/lib/api";

export default function TeamSetup() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");
  const navigate = useNavigate();

  const [isLoading, setIsLoading] = useState(false);
  const [formData, setFormData] = useState({
    cpf: "",
    phone: "",
    password: "",
    confirmPassword: "",
  });

  useEffect(() => {
    if (!token) {
      toast.error("Link de convite inválido ou expirado.");
      navigate("/");
    }
  }, [token, navigate]);

  const handleCompleteSetup = async (e) => {
    e.preventDefault();
    if (formData.password !== formData.confirmPassword) {
      return toast.error("As senhas não conferem!");
    }
    if (formData.password.length < 6) {
      return toast.error("A senha deve ter pelo menos 6 caracteres.");
    }

    setIsLoading(true);
    try {
      await api.post("/team/setup", {
        token,
        cpf: formData.cpf,
        phone: formData.phone,
        password: formData.password,
      });

      toast.success("Conta configurada com sucesso! Faça seu login.");
      navigate("/login");
    } catch (error) {
      toast.error(error.response?.data?.detail || "Erro ao ativar conta. Tente novamente.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-mist flex flex-col justify-center items-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl overflow-hidden border border-line">
        <div className="bg-ink p-8 text-center">
          <div className="w-12 h-12 rounded-xl bg-pine text-white flex items-center justify-center mx-auto mb-4"><TickMark size={28} variant="light" /></div>
          <h1 className="text-2xl font-heading font-bold text-white">Bem-vindo(a) à equipe</h1>
          <p className="text-sage text-sm mt-2">Configure seus acessos de segurança para entrar no sistema.</p>
        </div>

        <div className="p-8">
          <div className="bg-mist text-ink p-4 rounded-xl text-sm flex gap-3 mb-6 border border-line">
            <ShieldCheck size={24} className="shrink-0" />
            <p>
              <strong>Verificação concluída.</strong> Seu convite foi validado. Finalize preenchendo os dados abaixo, obrigatórios por normas de segurança e LGPD.
            </p>
          </div>

          <form onSubmit={handleCompleteSetup} className="space-y-4">
            <div>
              <Label htmlFor="team-cpf" className="text-sm font-bold text-ink mb-1.5 flex items-center gap-1">
                <User size={14} aria-hidden="true" /> CPF pessoal
              </Label>
              <Input id="team-cpf" autoComplete="off" required type="text" placeholder="000.000.000-00" value={formData.cpf} onChange={(e) => setFormData({ ...formData, cpf: e.target.value })} className="h-12 bg-mist" />
            </div>

            <div>
              <Label htmlFor="team-phone" className="text-sm font-bold text-ink mb-1.5 flex items-center gap-1">
                <Phone size={14} aria-hidden="true" /> Telefone (WhatsApp)
              </Label>
              <Input id="team-phone" autoComplete="tel" required type="tel" placeholder="(19) 99999-9999" value={formData.phone} onChange={(e) => setFormData({ ...formData, phone: e.target.value })} className="h-12 bg-mist" />
            </div>

            <div className="pt-2">
              <Label htmlFor="team-password" className="text-sm font-bold text-ink mb-1.5 flex items-center gap-1">
                <Lock size={14} aria-hidden="true" /> Nova senha de acesso
              </Label>
              <Input id="team-password" autoComplete="new-password" required type="password" placeholder="Mínimo 6 caracteres" value={formData.password} onChange={(e) => setFormData({ ...formData, password: e.target.value })} className="h-12 bg-mist" />
            </div>

            <div>
              <Label htmlFor="team-confirm-password" className="text-sm font-bold text-ink mb-1.5 block">Confirmar senha</Label>
              <Input id="team-confirm-password" autoComplete="new-password" required type="password" placeholder="Digite a senha novamente" value={formData.confirmPassword} onChange={(e) => setFormData({ ...formData, confirmPassword: e.target.value })} className="h-12 bg-mist" />
            </div>

            <Button type="submit" disabled={isLoading} className="w-full h-12 bg-pine hover:bg-pine-dark text-white font-bold rounded-xl mt-4 text-base">
              {isLoading ? <Activity className="animate-spin mr-2" size={20} /> : "Ativar Minha Conta"}
            </Button>
          </form>
        </div>
      </div>

      <p className="text-ink-soft text-sm mt-6">Plataforma Segura • Conformidade LGPD</p>
    </div>
  );
}