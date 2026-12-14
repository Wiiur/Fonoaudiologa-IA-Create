import React from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import { VERSION_LABEL } from "@/constants/version";
import { CheckCircle2, ShieldCheck, FileText, ClipboardList, Receipt, PenLine, Activity, Calendar, Lock } from "lucide-react";

import { TickMark } from "@/components/TickMark";


const IMG = "https://images.unsplash.com/photo-1782397132123-0166b524d6bc?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA1OTV8MHwxfHNlYXJjaHwyfHxtaW5pbWFsaXN0JTIwbW9kZXJuJTIwY2xpbmljJTIwaW50ZXJpb3J8ZW58MHx8fHwxNzgzMTcxNDQwfDA&ixlib=rb-4.1.0&q=85";

export default function Landing() {
  const navigate = useNavigate();

  const handleLogin = () => {
    navigate("/login");
  };

  const handleSubscribeBeta = () => {
    toast.warning("Assinaturas Temporariamente Bloqueadas", {
      description: "O VoxIntelligence está em fase de Beta Fechado exclusivo para doutores convidados. Se você já recebeu sua credencial, clique em 'Acessar Conta'.",
      duration: 5000,
    });
  };

  return (
    <div className="min-h-screen bg-mist text-ink scroll-smooth overflow-x-clip">
      
      {/* HEADER */}
      <header className="border-b border-line bg-white sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 md:px-10 py-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-md bg-pine flex items-center justify-center text-white shrink-0">
              <TickMark size={20} variant="light" />
            </div>
            <span className="font-heading text-base sm:text-lg font-bold tracking-tight">VoxIntelligence</span>
          </div>
          <div className="flex items-center gap-4">
            <a href="#modulos" className="text-sm font-bold text-ink-soft hover:text-ink hidden md:inline transition-colors">Recursos</a>
            <a href="#como" className="text-sm font-bold text-ink-soft hover:text-ink hidden md:inline transition-colors">Como Funciona</a>
            <a href="#planos" className="text-sm font-bold text-ink-soft hover:text-ink hidden md:inline transition-colors">Planos</a>
            
            <div className="flex items-center gap-1 sm:gap-2 shrink-0">
              <Button onClick={handleLogin} variant="ghost" className="text-sm font-bold text-ink hover:text-pine hover:bg-mist px-2 sm:px-3">
                Acessar Conta
              </Button>
              <a href="#planos">
                <Button className="bg-pine hover:bg-pine-dark text-white rounded-xl font-bold hidden sm:inline-flex">
                  Ver Planos
                </Button>
              </a>
            </div>
          </div>
        </div>
      </header>

      {/* HERO */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 md:px-10 py-12 md:py-24 grid grid-cols-1 lg:grid-cols-2 gap-10 lg:gap-14 items-center">
        <div className="">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sage text-pine-dark text-xs font-bold">
            <TickMark size={14} /> {VERSION_LABEL}
          </div>
          <h1 className="font-heading text-4xl sm:text-5xl lg:text-6xl tracking-tight leading-[1.1] mt-6 font-bold text-ink">
            A clínica do futuro,<br />
            <span className="text-pine">movida a inteligência clínica.</span>
          </h1>
          <p className="mt-6 text-ink-soft max-w-xl text-lg leading-relaxed">
            Sistema de gestão para fonoaudiólogos: prontuário SOAP, agenda de sessões recorrentes, análise acústica vocal (Praat), documentos clínicos e financeiro particular com Pix — em beta fechado.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button onClick={handleLogin} size="lg" className="bg-pine hover:bg-pine-dark text-white rounded-xl px-8 h-14 text-base font-bold">
              Entrar no Sistema
            </Button>
            <a href="#planos">
              <Button variant="outline" size="lg" className="rounded-xl border-line text-ink font-bold h-14 px-8 hover:bg-mist">
                Ver Planos
              </Button>
            </a>
          </div>
          <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm font-bold text-ink-soft">
            <span className="flex items-center gap-1.5"><ShieldCheck size={16} className="text-pine" aria-hidden="true"/> Isolamento por clínica</span>
            <span className="flex items-center gap-1.5"><PenLine size={16} className="text-pine" aria-hidden="true"/> Copiloto IA documental</span>
            <span className="flex items-center gap-1.5"><FileText size={16} className="text-pine" aria-hidden="true"/> Recibos e documentos</span>
          </div>
        </div>

        <div className="relative delay-150">
          <img
            src={IMG}
            alt="Consultório clínico moderno"
            className="rounded-2xl border border-line object-cover w-full h-80 sm:h-[520px]"
          />
          
          <div className="absolute bottom-4 left-4 right-4 sm:right-auto sm:w-72 bg-white border border-line rounded-2xl p-5">
            <div className="flex items-center justify-between mb-3">
              <div className="text-sm font-bold text-ink-soft">Próxima sessão</div>
              <span className="flex items-center gap-1 text-xs font-bold text-pine bg-mist px-2 py-0.5 rounded-full"><CheckCircle2 size={12} aria-hidden="true"/> Confirmada</span>
            </div>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-sage text-pine-dark flex items-center justify-center font-bold font-heading shrink-0" aria-hidden="true">
                A
              </div>
              <div>
                <div className="font-heading text-sm font-bold text-ink">Ana Pereira</div>
                <div className="text-xs font-medium text-ink-soft">Terapia Vocal & Praat</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* MÓDULOS */}
      <section id="modulos" className="bg-white border-y border-line py-16 md:py-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 md:px-10">
          <div className="mb-14 text-center max-w-2xl mx-auto">
            <div className="text-sm text-pine font-bold mb-2">Recursos</div>
            <h2 className="font-heading text-3xl sm:text-4xl tracking-tight font-bold text-ink">
              Tudo o que sua clínica precisa em uma única plataforma.
            </h2>
          </div>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {[
              { icon: Calendar, t: "Gestão de Agenda", d: "Sessões recorrentes, salas, bloqueios e controle de retornos. Lembretes automáticos por WhatsApp e vídeo de teleatendimento integrado: em breve — hoje a agenda apenas marca a sessão como online." },
              { icon: PenLine, t: "Copiloto IA Documental", d: "Rascunhos de relatórios e mensagens a partir do prontuário, sempre revisados e assinados pelo profissional. Não diagnostica nem substitui a avaliação clínica." },
              { icon: Receipt, t: "Faturamento", d: "Pacotes de sessões, cobranças Pix, fluxo de caixa e recibos em PDF para o IRPF do paciente. NFS-e, TISS e DMED automáticos: em breve — hoje não há emissão nem envio fiscal automático." },
              { icon: Activity, t: "Laboratório Vocal", d: "Análise acústica integrada (Praat: F0, jitter, shimmer, HNR) e desafios vocais guiados, como apoio à avaliação do profissional — sem diagnóstico automático." },
              { icon: ClipboardList, t: "Prontuário e Documentos", d: "Evoluções SOAP com isolamento por clínica, auditoria de acessos, exportação em JSON e documentos CFFa (declaração, atestado, relatório, parecer, laudo) para assinatura do profissional. Assinatura eletrônica integrada: em breve." },
              { icon: Lock, t: "Controle de Equipe", d: "Cadastre secretárias com acessos limitados e integre profissionais associados em um único ambiente." },
            ].map((f, i) => (
              <div key={i} className="bg-white border border-line rounded-xl p-6 sm:p-8">
                <div className="w-12 h-12 rounded-xl bg-mist text-pine flex items-center justify-center mb-5">
                  <f.icon size={24} strokeWidth={1.5} aria-hidden="true" />
                </div>
                <div className="font-heading font-bold text-lg text-ink mb-2">{f.t}</div>
                <div className="text-sm text-ink-soft leading-relaxed">{f.d}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* COMO FUNCIONA */}
      <section id="como" className="py-16 md:py-24 bg-mist">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 md:px-10">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
            {[
              { n: "01", t: "Cadastro da Clínica", d: "Com o acesso do beta liberado, você configura sua identidade visual, logotipo e vincula sua secretária com acessos restritos." },
              { n: "02", t: "Prontuário e Documentos", d: "Você registra a evolução SOAP de cada sessão; o copiloto ajuda a rascunhar relatórios e documentos, que você revisa e assina." },
              { n: "03", t: "Faturamento", d: "Pagamentos via Pix atualizam o caixa e o saldo de pacotes; recibos para IRPF são gerados em PDF para sua conferência antes do envio ao paciente." },
            ].map((s, i) => (
              <div key={s.n} className="relative">
                {i !== 2 && <div className="hidden lg:block absolute top-8 left-16 right-0 h-px bg-sage w-full" />}
                <div className="font-heading text-4xl text-pine font-bold relative z-10 bg-mist w-fit pr-4">{s.n}</div>
                <div className="font-heading text-xl font-bold text-ink mt-4">{s.t}</div>
                <div className="text-sm font-medium text-ink-soft mt-2 leading-relaxed">{s.d}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* PLANOS E ASSINATURA */}
      <section id="planos" className="py-16 md:py-24 bg-white border-y border-line">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 md:px-10 text-center">
          <div className="text-sm text-pine font-bold mb-4">Assinatura</div>
          <h2 className="font-heading text-3xl sm:text-5xl font-bold tracking-tight mb-6">
            Eleve o padrão da sua clínica.
          </h2>
          <p className="text-ink-soft max-w-xl mx-auto mb-12">
            O VoxIntelligence é disponibilizado em formato de licença mensal para clínicas e consultórios que exigem o melhor padrão tecnológico e segurança LGPD.
          </p>
          
          <div className="bg-ink text-white rounded-2xl p-6 sm:p-8 max-w-md mx-auto relative">
            <div className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 bg-ochre text-ink text-xs font-bold px-4 py-1.5 rounded-full whitespace-nowrap">
              Licença Profissional
            </div>
            
            <div className="mb-6">
              <span className="text-5xl font-heading font-bold">R$ 197</span>
              <span className="text-sage">/mês</span>
            </div>
            
            <div className="space-y-4 mb-8 text-left">
              {[
                "Prontuários e Pacientes Ilimitados",
                "Laboratório Acústico Praat & Desafios Guiados",
                "Copiloto IA documental (rascunhos revisados por você)",
                "Pix, pacotes de sessões, recibos IRPF em PDF e relatórios",
                "Acesso para secretária e portal do paciente"
              ].map((feature, i) => (
                <div key={i} className="flex items-center gap-3 text-sm text-sage">
                  <CheckCircle2 size={18} className="text-ochre shrink-0" aria-hidden="true" />
                  {feature}
                </div>
              ))}
            </div>
            
            <div className="border border-ochre rounded-xl p-4 mb-4 text-left flex items-start gap-3">
              <Lock size={18} className="text-ochre shrink-0 mt-0.5" aria-hidden="true" />
              <div>
                <p className="text-sm font-bold text-ochre">Fase de Beta Fechado</p>
                <p className="text-sm text-sage mt-0.5 leading-relaxed">
                  Novas assinaturas públicas estão temporariamente bloqueadas. O acesso é liberado exclusivamente para fonoaudiólogos convidados pela equipe de desenvolvimento.
                </p>
              </div>
            </div>

            <Button
              onClick={handleSubscribeBeta}
              className="w-full h-14 bg-white/10 hover:bg-white/15 text-sage font-bold rounded-xl text-sm flex items-center justify-center gap-2 cursor-not-allowed"
            >
              <Lock size={16} /> Assinaturas Bloqueadas (Beta Fechado)
            </Button>

            <Button
              onClick={handleLogin}
              variant="ghost"
              className="w-full mt-3 text-sm font-bold text-ochre hover:text-white hover:bg-white/10 rounded-xl h-10"
            >
              Já sou convidado(a) do Beta → Acessar minha conta
            </Button>
            <p className="text-xs text-sage mt-4">Valor previsto para o lançamento · beta fechado sem cobrança</p>
          </div>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="bg-ink py-12 text-center text-sage">
        <div className="w-10 h-10 rounded-xl bg-pine flex items-center justify-center text-white mx-auto mb-6">
          <TickMark size={22} variant="light" />
        </div>
        <div className="font-bold text-sm text-white mb-2">VoxIntelligence</div>
        <p className="text-sm max-w-sm mx-auto mb-8 px-4">
          Sistema de gestão para fonoaudiólogos em beta fechado: agenda de sessões, prontuário, análise vocal, documentos clínicos e financeiro particular.
        </p>
        <div className="text-xs border-t border-white/15 pt-8 mx-4 sm:mx-12">
          © {new Date().getFullYear()} Todos os direitos reservados.
          <div className="mt-2 text-sage">{VERSION_LABEL}</div>
        </div>
      </footer>
    </div>
  );
}