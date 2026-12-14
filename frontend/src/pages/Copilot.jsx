import React, { useState, useRef, useEffect } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import api from "@/lib/api";
import { streamPost } from "@/lib/sse";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import MarkdownView from "@/components/MarkdownView";
import {
  Plus, User, Info, Activity, Stethoscope,
  AudioLines, ArrowUp, Trash2
} from "lucide-react";

const SID_KEY = "vox_copilot_sid";
const SESSIONS_LIST_KEY = "vox_copilot_sessions_list";

export default function Copilot() {
  const qc = useQueryClient();

  const { data: patients = [] } = useQuery({
    queryKey: ["patients"],
    queryFn: async () => (await api.get("/patients")).data,
  });

  const [sessionsList, setSessionsList] = useState(() => {
    const saved = localStorage.getItem(SESSIONS_LIST_KEY);
    return saved ? JSON.parse(saved) : [];
  });

  const [sid, setSid] = useState(() => {
    const n = `cop_${Date.now()}`;
    localStorage.setItem(SID_KEY, n);
    return n;
  });

  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [input, setInput] = useState("");
  const [streamText, setStreamText] = useState("");
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef(null);

  const { data: history = [] } = useQuery({
    queryKey: ["copilot", sid],
    queryFn: async () => (await api.get(`/copilot/history/${sid}`)).data,
  });

  useEffect(() => {
    scrollRef.current?.scrollTo(0, scrollRef.current.scrollHeight);
  }, [history, streamText]);

  useEffect(() => {
    localStorage.setItem(SESSIONS_LIST_KEY, JSON.stringify(sessionsList));
  }, [sessionsList]);

  const startNewSession = () => {
    const n = `cop_${Date.now()}`;
    localStorage.setItem(SID_KEY, n);
    setSid(n);
    setSelectedPatientId("");
    setInput("");
  };

  const loadSession = (sessionId, patientId) => {
    localStorage.setItem(SID_KEY, sessionId);
    setSid(sessionId);
    setSelectedPatientId(patientId || "");
  };

  const deleteSession = (e, sessionId) => {
    e.stopPropagation();
    setSessionsList((prev) => prev.filter((s) => s.id !== sessionId));
    if (sid === sessionId) startNewSession();
    toast.success("Conversa removida do histórico local.");
  };

  const send = async () => {
    if (!input.trim() || busy) return;
    setBusy(true);
    setStreamText("");
    const msg = input.trim();
    setInput("");

    setSessionsList((prev) => {
      const exists = prev.find((s) => s.id === sid);
      if (!exists) {
        const patientName = patients?.find((p) => p.patient_id === selectedPatientId)?.name || "Paciente Não Informado";
        return [
          {
            id: sid,
            title: msg.substring(0, 40) + (msg.length > 40 ? "..." : ""),
            patientId: selectedPatientId,
            patientName,
            date: new Date().toLocaleDateString("pt-BR", { day: "2-digit", month: "short" }),
          },
          ...prev,
        ];
      }
      return prev;
    });

    qc.setQueryData(["copilot", sid], (old = []) => [
      ...old,
      { role: "user", content: msg, created_at: new Date().toISOString() },
    ]);

    try {
      const payload = { session_id: sid, message: msg };
      if (selectedPatientId && selectedPatientId.trim() !== "") {
        payload.patient_id = selectedPatientId;
      }

      await streamPost("/copilot/chat", payload, {
        onDelta: (d) => setStreamText((prev) => prev + d),
      });
    } catch {
      toast.error("Erro de conexão ao consultar o Copiloto.");
      qc.setQueryData(["copilot", sid], (old = []) => old.filter((m) => m.content !== msg));
    }

    setStreamText("");
    setBusy(false);
    qc.invalidateQueries({ queryKey: ["copilot", sid] });
  };

  return (
    <div className="flex h-[calc(100dvh-4rem)] lg:h-screen bg-mist overflow-hidden">
      
      {/* BARRA LATERAL */}
      <div className="w-80 bg-white border-r border-line flex-col hidden lg:flex shadow-sm z-10">
        <div className="p-5 border-b border-line">
          <h1 className="font-heading text-xl font-bold text-ink">Copiloto</h1>
          <p className="text-xs text-ink-soft mt-1 leading-relaxed">
            Apoio à decisão clínica com base em evidências. A conduta é sempre sua.
          </p>
          <Button
            onClick={startNewSession}
            className="w-full mt-4 bg-pine hover:bg-pine-dark text-white rounded-xl h-11 flex items-center justify-center gap-2 font-semibold"
          >
            <Plus size={16} /> Nova conversa
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-2">
          <p className="text-xs font-semibold text-ink-soft pl-2 mb-3 mt-2">Conversas recentes</p>

          {sessionsList.length === 0 && (
            <div className="text-sm text-ink-soft p-4">Nenhuma conversa salva ainda. As conversas ficam neste navegador.</div>
          )}

          {sessionsList.map((session) => (
            <div
              key={session.id}
              className={`rounded-2xl transition-colors border group relative ${
                sid === session.id
                  ? "bg-mist border-pine/40"
                  : "bg-white border-line hover:bg-mist"
              }`}
            >
              <button
                type="button"
                onClick={() => loadSession(session.id, session.patientId)}
                aria-current={sid === session.id ? "true" : undefined}
                className="w-full text-left p-4 rounded-2xl"
              >
              <div className="flex justify-between items-start mb-2 pr-5">
                <span className="text-xs font-medium text-ink-soft">{session.date}</span>
                {session.patientName !== "Paciente Não Informado" && (
                  <span className="bg-sage/60 text-ink text-xs font-semibold px-2 py-0.5 rounded-full flex items-center gap-1">
                    <User size={10} /> {session.patientName.split(" ")[0]}
                  </span>
                )}
              </div>
              <span className={`block text-sm line-clamp-2 leading-relaxed ${sid === session.id ? "text-ink font-semibold" : "text-ink"}`}>
                {session.title}
              </span>
              </button>
              <button
                onClick={(e) => deleteSession(e, session.id)}
                className="absolute top-3 right-3 text-ink-soft hover:text-coral opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-opacity p-1"
                aria-label="Excluir conversa"
                title="Excluir conversa"
              >
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* ÁREA PRINCIPAL DO CHAT */}
      <div className="flex-1 flex flex-col h-full relative bg-mist">
        
        <div className="min-h-16 bg-white border-b border-line flex items-center justify-between gap-3 px-4 md:px-6 py-2 shrink-0">
          <div className="min-w-0">
            <p className="font-heading font-bold text-ink text-base leading-tight lg:hidden">Copiloto</p>
            <p className="text-sm text-ink-soft truncate" aria-live="polite">
              {selectedPatientId
                ? <>Contexto: <span className="font-semibold text-ink">{patients.find((p) => p.patient_id === selectedPatientId)?.name || "paciente selecionado"}</span></>
                : "Consulta geral — sem paciente vinculado"}
            </p>
          </div>
          <Button
            onClick={startNewSession}
            variant="outline"
            className="lg:hidden h-10 rounded-xl border-line text-ink font-semibold shrink-0"
          >
            <Plus size={16} className="mr-1" /> Nova conversa
          </Button>
        </div>

        <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 md:p-8 space-y-6">
          
          <div className="max-w-3xl mx-auto bg-[#FBF3E2] border border-ochre/50 text-ink text-sm px-4 py-3 rounded-xl flex items-start gap-3 mb-8">
            <Info size={18} className="mt-0.5 text-[#8A5A12] shrink-0" aria-hidden="true" />
            <p className="leading-relaxed">
              O Copiloto sugere hipóteses a partir de evidências; <strong>não diagnostica</strong>.
              A conduta e o laudo final são responsabilidade do fonoaudiólogo (CFFa).
            </p>
          </div>

          {history.length === 0 && !streamText && (
            <div className="max-w-2xl mx-auto mt-12 text-center">
              <h2 className="text-2xl font-heading font-bold text-ink mb-3">O que você quer discutir?</h2>
              <p className="text-ink-soft mb-8 text-sm">
                Pergunte sobre métricas acústicas e protocolos, ou vincule um paciente abaixo
                para cruzar a conversa com o prontuário dele.
              </p>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-left">
                <button
                  type="button"
                  className="bg-white p-5 rounded-2xl border border-line text-left hover:border-pine transition-colors"
                  onClick={() => setInput("Quais as diferenças acústicas esperadas no Praat entre uma fenda em ampulheta e uma fenda triangular médio-posterior em mulheres adultas?")}
                >
                  <Activity size={22} className="text-pine mb-3" aria-hidden="true" />
                  <span className="block text-sm text-ink font-semibold mb-1">Padrões acústicos</span>
                  <span className="block text-sm text-ink-soft leading-relaxed">Comparar correlações acústicas de fendas glóticas e ruído harmônico.</span>
                </button>
                <button
                  type="button"
                  className="bg-white p-5 rounded-2xl border border-line text-left hover:border-pine transition-colors"
                  onClick={() => setInput("Considerando os dados acústicos e protocolos do paciente selecionado, sugira um plano terapêutico de 4 semanas com referências bibliográficas.")}
                >
                  <Stethoscope size={22} className="text-pine mb-3" aria-hidden="true" />
                  <span className="block text-sm text-ink font-semibold mb-1">Plano terapêutico</span>
                  <span className="block text-sm text-ink-soft leading-relaxed">Cruzar prontuário, análises vocais e protocolos do paciente vinculado abaixo.</span>
                </button>
              </div>
            </div>
          )}

          <div className="max-w-4xl mx-auto space-y-6">
            {history.map((m, i) => (
              <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
                {m.role !== "user" && (
                  <div className="w-8 h-8 rounded-full bg-pine flex items-center justify-center text-white shrink-0 mr-3 mt-1" aria-hidden="true">
                    <AudioLines size={15} />
                  </div>
                )}
                <div className={`max-w-[85%] rounded-2xl p-4 md:p-5 ${m.role === "user" ? "bg-ink text-white rounded-tr-sm" : "bg-white border border-line text-ink rounded-tl-sm"}`}>
                  {m.role === "user" ? (
                    <div className="text-sm whitespace-pre-wrap font-medium">{m.content}</div>
                  ) : (
                    <MarkdownView content={m.content} />
                  )}
                </div>
              </div>
            ))}

            {streamText && (
              <div className="flex justify-start">
                <div className="w-8 h-8 rounded-full bg-pine flex items-center justify-center text-white shrink-0 mr-3 mt-1" aria-hidden="true">
                  <AudioLines size={15} />
                </div>
                <div className="max-w-[85%] rounded-2xl rounded-tl-sm p-4 md:p-5 bg-white border border-line" aria-live="polite">
                  <MarkdownView content={streamText} />
                </div>
              </div>
            )}
          </div>
        </div>

        {/* RODAPÉ DE DIGITAÇÃO */}
        <div className="p-4 md:px-8 md:pb-6 bg-mist shrink-0">
          <div className="max-w-4xl mx-auto mb-2">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 bg-white w-fit max-w-full px-3.5 py-2 rounded-t-xl border border-line border-b-0 relative z-10 translate-y-[1px]">
              <label htmlFor="copilot-patient" className="text-sm font-semibold text-ink">Paciente vinculado</label>
              <select
                id="copilot-patient"
                value={selectedPatientId}
                onChange={(e) => setSelectedPatientId(e.target.value)}
                className="bg-transparent border-none text-ink text-sm cursor-pointer font-medium outline-none max-w-[16rem] p-0"
              >
                <option value="">Nenhum — consulta geral</option>
                {patients.map((p) => (
                  <option key={p.patient_id} value={p.patient_id}>{p.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="max-w-4xl mx-auto bg-white border border-line rounded-2xl rounded-tl-none p-2 pl-4 flex gap-3 items-end focus-within:ring-2 focus-within:ring-pine/30 focus-within:border-pine relative z-20">
            <Textarea
              data-testid="copilot-input"
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  send();
                }
              }}
              aria-label="Mensagem para o Copiloto"
              placeholder="Descreva o quadro clínico, peça exercícios ou discuta métricas acústicas…"
              className="border-0 focus-visible:ring-0 resize-none flex-1 text-sm bg-transparent shadow-none py-3 min-h-[44px] max-h-[120px]"
            />
            <Button
              data-testid="copilot-send-btn"
              onClick={send}
              disabled={busy || !input.trim()}
              aria-label={busy ? "Aguardando resposta do Copiloto" : "Enviar mensagem"}
              className="bg-pine hover:bg-pine-dark text-white rounded-xl h-11 w-11 p-0 flex items-center justify-center shrink-0 disabled:opacity-50 mb-0.5 mr-0.5"
            >
              {busy ? <Activity size={18} className="animate-spin" /> : <ArrowUp size={18} />}
            </Button>
          </div>
        </div>

      </div>
    </div>
  );
}