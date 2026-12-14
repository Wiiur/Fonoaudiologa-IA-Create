import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { toast } from "sonner";
import { Activity, ArrowLeft, MailWarning } from "lucide-react";

import { TickMark } from "@/components/TickMark";

import api from "@/lib/api";
import { VERSION_LABEL } from "@/constants/version";

function Shell({ title, subtitle, children }) {
  return (
    <div className="min-h-screen bg-mist flex flex-col justify-center items-center p-4">
      <div className="w-full max-w-md bg-white rounded-2xl overflow-hidden border border-line">
        <div className="bg-ink p-8 text-center">
          <div className="w-12 h-12 rounded-xl bg-pine text-white flex items-center justify-center mx-auto mb-4"><TickMark size={28} variant="light" /></div>
          <h1 className="text-2xl font-heading font-bold text-white">{title}</h1>
          <p className="text-sage text-sm mt-2">{subtitle}</p>
        </div>
        <div className="p-8">{children}</div>
      </div>
      <div className="mt-8 text-center">
        <Link to="/login" className="text-sm font-bold text-pine hover:text-pine-dark transition-colors flex items-center gap-1 justify-center">
          <ArrowLeft size={14} aria-hidden="true" /> Voltar para o login
        </Link>
        <p className="text-xs text-ink-soft mt-3">{VERSION_LABEL}</p>
      </div>
    </div>
  );
}

export function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [emailConfigured, setEmailConfigured] = useState(null);
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.get("/auth/password-reset/status")
      .then(({ data }) => setEmailConfigured(Boolean(data.email_configured)))
      .catch(() => setEmailConfigured(null));
  }, []);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    try {
      const { data } = await api.post("/auth/password-reset/request", { email });
      setResult(data);
      if (data.email_delivery === "not_configured" || data.email_delivery === "failed") {
        toast.warning("E-mail não enviado", { description: data.message });
      } else {
        toast.success("Solicitação registrada", { description: data.message });
      }
    } catch (error) {
      toast.error("Não foi possível solicitar", {
        description: error.response?.data?.detail || "Tente novamente em alguns minutos.",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <Shell title="Esqueci minha senha" subtitle="Enviaremos um link de redefinição para o seu e-mail">
      {emailConfigured === false && (
        <div className="mb-5 flex items-start gap-2 rounded-xl border border-ochre bg-mist p-3 text-sm text-ink">
          <MailWarning size={16} className="shrink-0 mt-0.5" />
          <span>
            O envio de e-mail ainda não está configurado neste servidor, então
            nenhum link será enviado por aqui. Fale com o suporte da clínica
            para recuperar o acesso.
          </span>
        </div>
      )}
      <form onSubmit={submit} className="space-y-4">
        <div>
          <Label htmlFor="reset-email" className="text-sm font-bold text-ink mb-1.5 block">E-mail da conta</Label>
          <Input id="reset-email" autoComplete="email" required type="email" placeholder="voce@clinica.com" value={email}
            onChange={(e) => setEmail(e.target.value)} className="h-11 bg-mist" />
        </div>
        <Button type="submit" disabled={loading}
          className="w-full h-11 bg-pine hover:bg-pine-dark text-white font-bold rounded-xl">
          {loading ? <Activity className="animate-spin mr-2" size={18} /> : "Enviar link de redefinição"}
        </Button>
      </form>
      {result && (
        <p className="mt-4 rounded-xl bg-mist border border-line p-3 text-sm text-ink">
          {result.message}
        </p>
      )}
    </Shell>
  );
}

export function ResetPassword() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (password.length < 8) {
      toast.error("A nova senha deve ter pelo menos 8 caracteres.");
      return;
    }
    if (password !== confirm) {
      toast.error("As senhas não conferem.");
      return;
    }
    setLoading(true);
    try {
      const { data } = await api.post("/auth/password-reset/confirm", {
        token, new_password: password,
      });
      setDone(true);
      toast.success(data.message || "Senha redefinida.");
    } catch (error) {
      toast.error("Não foi possível redefinir", {
        description: error.response?.data?.detail
          || "Link inválido, expirado ou já utilizado. Solicite um novo.",
      });
    } finally {
      setLoading(false);
    }
  };

  if (!token) {
    return (
      <Shell title="Redefinir senha" subtitle="Link incompleto">
        <p className="text-sm text-ink mb-4">
          Este link não contém o código de redefinição. Solicite um novo link
          na página de recuperação de senha.
        </p>
        <Button onClick={() => navigate("/forgot-password")}
          className="w-full h-11 bg-pine hover:bg-pine-dark text-white font-bold rounded-xl">
          Solicitar novo link
        </Button>
      </Shell>
    );
  }

  if (done) {
    return (
      <Shell title="Senha redefinida" subtitle="Suas sessões anteriores foram encerradas">
        <p className="text-sm text-ink mb-4">
          Agora faça login com a nova senha.
        </p>
        <Button onClick={() => navigate("/login")}
          className="w-full h-11 bg-pine hover:bg-pine-dark text-white font-bold rounded-xl">
          Ir para o login
        </Button>
      </Shell>
    );
  }

  return (
    <Shell title="Redefinir senha" subtitle="O link é de uso único e expira em 60 minutos">
      <form onSubmit={submit} className="space-y-4">
        <div>
          <Label htmlFor="reset-new-password" className="text-sm font-bold text-ink mb-1.5 block">Nova senha (mín. 8 caracteres)</Label>
          <Input id="reset-new-password" required type="password" value={password} autoComplete="new-password"
            onChange={(e) => setPassword(e.target.value)} className="h-11 bg-mist" />
        </div>
        <div>
          <Label htmlFor="reset-confirm-password" className="text-sm font-bold text-ink mb-1.5 block">Confirmar nova senha</Label>
          <Input id="reset-confirm-password" required type="password" value={confirm} autoComplete="new-password"
            onChange={(e) => setConfirm(e.target.value)} className="h-11 bg-mist" />
        </div>
        <Button type="submit" disabled={loading}
          className="w-full h-11 bg-pine hover:bg-pine-dark text-white font-bold rounded-xl">
          {loading ? <Activity className="animate-spin mr-2" size={18} /> : "Redefinir senha"}
        </Button>
      </form>
    </Shell>
  );
}
