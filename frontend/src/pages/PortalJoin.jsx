import React, { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import api, { googleLoginUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { Link2, LogIn } from "lucide-react";
import { VERSION_LABEL } from "@/constants/version";

export default function PortalJoin() {
  const loc = useLocation();
  const navigate = useNavigate();
  const { user, loading, checkAuth } = useAuth();
  const [busy, setBusy] = useState(false);
  const [googleEnabled, setGoogleEnabled] = useState(null);
  const authError = new URLSearchParams(loc.search).get("auth_error");
  const token = new URLSearchParams(loc.search).get("token");

  useEffect(() => {
    if (!token) navigate("/");
  }, [token, navigate]);

  useEffect(() => {
    api.get("/auth/google/status")
      .then(({ data }) => setGoogleEnabled(Boolean(data.enabled)))
      .catch(() => setGoogleEnabled(false));
  }, []);

  const loginAndJoin = () => {
    window.location.href = googleLoginUrl(`/portal/join?token=${encodeURIComponent(token)}`);
  };

  const acceptInvite = async () => {
    setBusy(true);
    try {
      await api.post("/patients/link", { token });
      await checkAuth();
      toast.success("Vinculação concluída! Bem-vindo(a) ao Portal.");
      navigate("/portal");
    } catch {
      toast.error("Convite inválido ou já utilizado.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="min-h-screen flex items-center justify-center text-sm text-ink-soft animate-pulse">Carregando convite…</div>;

  return (
    <div className="min-h-screen bg-mist flex items-center justify-center px-6">
      <div className="bg-white border border-line rounded-2xl p-6 sm:p-10 max-w-md w-full text-center">
        <div className="w-14 h-14 rounded-2xl bg-sage text-pine-dark flex items-center justify-center mx-auto mb-4">
          <Link2 size={24} aria-hidden="true" />
        </div>
        <h1 className="font-heading text-2xl font-bold text-ink tracking-tight">Convite VoxIntelligence</h1>
        <p className="text-ink text-sm mt-3 leading-relaxed">
          Você foi convidado(a) pelo seu fonoaudiólogo(a) para acessar seus treinos vocais e diários no Portal do Paciente.
        </p>
        {user ? (
          <>
            <p className="text-sm text-ink-soft mt-4 bg-mist py-2 px-3 rounded-lg border border-line break-all">
              Autenticado como <b>{user.email}</b>
            </p>
            <Button data-testid="accept-invite-btn" onClick={acceptInvite} disabled={busy} className="mt-6 w-full h-12 rounded-xl font-bold bg-pine hover:bg-pine-dark text-white">
              {busy ? "Vinculando…" : "Aceitar e Entrar no Portal"}
            </Button>
          </>
        ) : googleEnabled === false ? (
          <p className="mt-6 text-sm text-ink-soft bg-mist border border-line rounded-xl px-4 py-3">
            O login com Google está em breve. Peça à sua clínica uma credencial
            de e-mail/senha ou tente novamente mais tarde.
          </p>
        ) : (
          <>
            {authError && (
              <p role="alert" className="mt-4 text-sm font-bold text-coral bg-mist border border-line rounded-lg px-3 py-2">
                {authError === "beta_not_invited"
                  ? "Este e-mail não corresponde ao convite. Entre com o e-mail convidado pela clínica."
                  : "Não foi possível entrar com o Google. Tente novamente."}
              </p>
            )}
            <Button data-testid="portal-join-login-btn" onClick={loginAndJoin} disabled={googleEnabled !== true} className="mt-6 w-full h-12 rounded-xl font-bold bg-pine hover:bg-pine-dark text-white">
              <LogIn size={16} className="mr-2" /> Entrar com Google
            </Button>
          </>
        )}
        <p className="text-xs text-ink-soft mt-6">{VERSION_LABEL}</p>
      </div>
    </div>
  );
}