import React, { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams, Link } from "react-router-dom";
import api from "@/lib/api";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Music, Mic2, User, Activity, Info, PlayCircle, Mic, Square,
  RotateCcw, CheckCircle2, AlertTriangle, AlertCircle, Trash2,
  X, Quote, Timer, ArrowUp, Plane
} from "lucide-react";

// ============================================================================
// 1. CATÁLOGO CLÍNICO COM MODOS VISUAIS GUIADOS PARA O PACIENTE
// ============================================================================
const BIBLIOTECA_DESAFIOS = [
  {
    id: "vogal_a_prolongada",
    title: "Vogal Prolongada (/a/)",
    categoria: "Fala",
    faixa_etaria: ["Adulto", "Idoso", "Infantil"],
    target_duration_sec: 15,
    instruction: "Inspire fundo e diga 'Ahhhh' mantendo as barras dentro da faixa alvo pelo maior tempo possível, sem deixar a voz tremer ou cair.",
    target: "Avaliar Tempo Máximo de Fonação (TMF) e estabilidade glótica.",
    dica_clinica: "Excelente para medir a eficiência glótica basal e coordenação pneumofonoarticulatória.",
    visual_mode: "sustain",
    target_zone: [35, 75]
  },
  {
    id: "relacao_s_z",
    title: "Relação S / Z (Guia em 2 Etapas)",
    categoria: "Fala",
    faixa_etaria: ["Adulto", "Infantil"],
    target_duration_sec: 20,
    instruction: "Siga o painel: na Etapa 1 faça 'Sssss' (só ar). Depois respire fundo e na Etapa 2 faça 'Zzzzz' (com som na garganta).",
    target: "Comparar sustentação aerodinâmica surda (/s/) vs sonora (/z/).",
    dica_clinica: "Quando o tempo de 'Z' é muito menor que 'S' (S/Z > 1.2), sugere fenda glótica ou hipercontração.",
    visual_mode: "sz_ratio",
    target_zone: [30, 80]
  },
  {
    id: "metodo_lsvt_loud",
    title: "Projeção Máxima (LSVT Loud)",
    categoria: "Fala",
    faixa_etaria: ["Idoso", "Adulto"],
    target_duration_sec: 10,
    instruction: "Diga 'Ahhhh' com voz firme e projetada até atingir a faixa alvo no topo do medidor, sem gritar ou arranhar a garganta!",
    target: "Aumentar pressão subglótica e coaptação das pregas vocais.",
    dica_clinica: "Padrão ouro para hipofonia (ex: Doença de Parkinson e presbifonia).",
    visual_mode: "power_target",
    target_zone: [65, 95]
  },
  {
    id: "terapia_lax_vox",
    title: "Terapia no Tubo (Lax Vox / ETVSO)",
    categoria: "Cotidiano",
    faixa_etaria: ["Adulto", "Idoso"],
    target_duration_sec: 20,
    instruction: "Sopre pelo canudo fazendo o som contínuo de 'Uuuu'. Mantenha o fluxo de bolhas constante na faixa alvo!",
    target: "Reduzir esforço fonatório e ampliar impedância do trato vocal.",
    dica_clinica: "Ideal para professores e profissionais da voz com fadiga ou tensão laringofaríngea.",
    visual_mode: "sustain",
    target_zone: [30, 70]
  },
  {
    id: "fonacao_reversa",
    title: "Fonação Inspiratória Suave",
    categoria: "Cotidiano",
    faixa_etaria: ["Adulto"],
    target_duration_sec: 8,
    instruction: "Emita um 'Iiiii' suave enquanto puxa o ar para dentro (inspirando). O gráfico deve ficar na zona calma e estável.",
    target: "Afastamento das pregas vestibulares e relaxamento laríngeo.",
    dica_clinica: "Auxilia na desativação de compressão supraglótica severa.",
    visual_mode: "sustain",
    target_zone: [25, 65]
  },
  {
    id: "boca_chiusa",
    title: "Ressonância Facial (Boca Chiusa)",
    categoria: "Cotidiano",
    faixa_etaria: ["Adulto", "Infantil"],
    target_duration_sec: 15,
    instruction: "De lábios unidos sem apertar, faça 'Hummmm' sentindo os lábios vibrarem. Mantenha as barras estáveis na faixa alvo!",
    target: "Anteriorizar a ressonância para a máscara facial.",
    dica_clinica: "Diminui o impacto colisional nas pregas vocais e melhora a projeção.",
    visual_mode: "sustain",
    target_zone: [30, 70]
  },
  {
    id: "trinado_labios",
    title: "Vibração de Lábios / Língua (Brrr)",
    categoria: "Canto",
    faixa_etaria: ["Adulto", "Infantil"],
    target_duration_sec: 15,
    instruction: "Faça os lábios vibrarem ('Brrrrr') sem deixar o motorzinho falhar! Acompanhe sua estabilidade no gráfico.",
    target: "Mobilizar a onda mucosa e equilibrar o fluxo transglótico.",
    dica_clinica: "Exercício chave para aquecimento vocal e suavização de ataque vocal brusco.",
    visual_mode: "sustain",
    target_zone: [35, 75]
  },
  {
    id: "glissando_sirene",
    title: "Glissando Guiado (Sirene Vocal)",
    categoria: "Canto",
    faixa_etaria: ["Adulto", "Infantil"],
    target_duration_sec: 10,
    instruction: "Com o som de 'Uuuu', faça o marcador seguir a trilha na tela: comece grave, suba até o agudo e desça suavemente!",
    target: "Avaliar extensão fonatória e passagem de registros sem quebras.",
    dica_clinica: "Ação coordenada dos músculos cricotireóideo (CT) e tireoaritenóideo (TA).",
    visual_mode: "glissando"
  },
  {
    id: "messa_di_voce",
    title: "Messa di Voce (Dinâmica em Losango)",
    categoria: "Canto",
    faixa_etaria: ["Adulto"],
    target_duration_sec: 14,
    instruction: "Siga o formato do losango: comece bem baixinho, cresça o volume no meio e volte a diminuir no final sem mudar a nota!",
    target: "Controle fino de intensidade mantendo a frequência fundamental estável.",
    dica_clinica: "Avalia o equilíbrio pneumofônico avançado em cantores e atores.",
    visual_mode: "dynamics"
  },
  {
    id: "leitura_sobrearticulada",
    title: "Leitura Sobrearticulada Guiada",
    categoria: "Dublagem",
    faixa_etaria: ["Adulto", "Infantil"],
    target_duration_sec: 25,
    instruction: "Leia o texto abaixo abrindo bem a boca. Faça cada palavra acender os anéis de clareza no painel!",
    target: "Precisão articulatória e projeção dos formantes.",
    dica_clinica: "Excelente para atores, locutores e pacientes com fala travada ou disartria leve.",
    visual_mode: "articulation",
    texto_pratica: "O papagaio tagarela pulou no poço profundo, batendo o bico na beirada do balde. Trinta tigres tristes tentaram triturar três pratos de trigo."
  },
  {
    id: "fricativas_marcadas",
    title: "Staccato de Fricativas (Apoio)",
    categoria: "Dublagem",
    faixa_etaria: ["Adulto"],
    target_duration_sec: 12,
    instruction: "Faça explosões curtas de ar pelo abdômen seguindo o texto. Observe os picos de energia subindo a cada pulso!",
    target: "Ativação do apoio diafragmático (appoggio) e precisão consonantal.",
    dica_clinica: "Treina resistência respiratória e evita tensão cervical na fala projetada.",
    visual_mode: "articulation",
    texto_pratica: "F! — F! — F!   |   S! — S! — S!   |   X! — X! — X!   (Pulso firme no abdômen)"
  },
  {
    id: "voo_do_aviao",
    title: "O Voo do Aviãozinho (Infantil)",
    categoria: "Fala",
    faixa_etaria: ["Infantil"],
    target_duration_sec: 12,
    instruction: "Use a sua voz para pilotar o aviãozinho! Faça uma voz fina (aguda) para ele subir até as estrelas e grossa (grave) para pousar!",
    target: "Estimular modulação de frequência (prosódia) de forma lúdica.",
    dica_clinica: "Altamente engajador para crianças ou pacientes com fala monótona.",
    visual_mode: "glissando",
    texto_pratica: "Vuuuuuu... O avião subiu lá nas nuvens! Vuuuuuu... Agora desceu na pista!"
  }
];

const GRADE_STYLES = {
  ok: "border-sage bg-mist text-ink",
  warn: "border-ochre/70 bg-[#FBF3E2] text-ink",
  alert: "border-coral/60 bg-coral/10 text-ink",
  info: "border-line bg-white text-ink",
};

function TaskMetricPill({ label, value, unit }) {
  return (
    <div className="border border-line rounded-xl p-3 bg-mist">
      <div className="text-xs font-semibold text-ink-soft">{label}</div>
      <div className="font-heading text-lg font-bold text-ink mt-0.5">
        {value ?? "—"}{value != null && unit ? <span className="text-sm font-normal text-ink-soft ml-1">{unit}</span> : null}
      </div>
    </div>
  );
}

// ============================================================================
// 2. COACH VISUAL DE BIOFEEDBACK EM TEMPO REAL (AUXILIA O PACIENTE NA META)
// ============================================================================
function BiofeedbackCoach({ challenge, isRecording, elapsed }) {
  const [micActive, setMicActive] = useState(false);
  const [intensity, setIntensity] = useState(0);
  const [pitchPct, setPitchPct] = useState(25);
  const [history, setHistory] = useState(Array(40).fill(0));
  const [stabilityScore, setStabilityScore] = useState(100);
  const [szStep, setSzStep] = useState(1); // 1 = /S/, 2 = /Z/
  const [sTime, setSTime] = useState(0);
  const [zTime, setZTime] = useState(0);

  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const streamRef = useRef(null);
  const animRef = useRef(null);

  const mode = challenge?.visual_mode || "sustain";
  const [minZone, maxZone] = challenge?.target_zone || [30, 75];
  const targetSec = challenge?.target_duration_sec || 15;
  const progressPct = Math.min(100, (elapsed / targetSec) * 100);

  // Liga o sensor visual automaticamente quando estiver gravando ou em modo de treino
  const shouldListen = isRecording || micActive;

  useEffect(() => {
    if (!shouldListen) {
      if (animRef.current) cancelAnimationFrame(animRef.current);
      if (audioCtxRef.current && audioCtxRef.current.state !== "closed") {
        audioCtxRef.current.close().catch(() => {});
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(t => t.stop());
      }
      setIntensity(0);
      return;
    }

    let mounted = true;
    const startSensor = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        if (!mounted) {
          stream.getTracks().forEach(t => t.stop());
          return;
        }
        streamRef.current = stream;
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        audioCtxRef.current = new AudioCtx();
        analyserRef.current = audioCtxRef.current.createAnalyser();
        const source = audioCtxRef.current.createMediaStreamSource(stream);
        source.connect(analyserRef.current);
        analyserRef.current.fftSize = 1024;

        const bufferLength = analyserRef.current.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);

        const loop = () => {
          if (!analyserRef.current || !mounted) return;
          analyserRef.current.getByteFrequencyData(dataArray);

          let highestBin = 2;
          let maxVal = 0;
          for (let i = 2; i < 36; i++) {
            if (dataArray[i] > maxVal) {
              maxVal = dataArray[i];
              highestBin = i;
            }
          }

          let sum = 0;
          for (let i = 0; i < bufferLength; i++) sum += dataArray[i];
          const avg = sum / bufferLength;
          const targetVol = Math.min(100, (avg / 38) * 100);

          setIntensity(prev => {
            const next = targetVol < 3 ? Math.max(0, prev - 4) : prev + (targetVol - prev) * 0.22;
            setHistory(h => {
              const updated = [...h.slice(1), Math.round(next)];
              const activeSamples = updated.filter(v => v > 15);
              if (activeSamples.length > 5) {
                const inZone = activeSamples.filter(v => v >= minZone && v <= maxZone).length;
                setStabilityScore(Math.round((inZone / activeSamples.length) * 100));
              }
              return updated;
            });
            return next;
          });

          if (targetVol > 8) {
            const targetPitch = Math.min(95, Math.max(8, ((highestBin - 2) / 18) * 100));
            setPitchPct(prev => prev + (targetPitch - prev) * 0.12);
          } else {
            setPitchPct(prev => Math.max(10, prev - 1.2));
          }

          animRef.current = requestAnimationFrame(loop);
        };
        loop();
      } catch {
        toast.error("Não foi possível acessar o microfone para o guia visual.");
      }
    };

    startSensor();
    return () => {
      mounted = false;
      if (animRef.current) cancelAnimationFrame(animRef.current);
      if (audioCtxRef.current && audioCtxRef.current.state !== "closed") {
        audioCtxRef.current.close().catch(() => {});
      }
      if (streamRef.current) streamRef.current.getTracks().forEach(t => t.stop());
    };
  }, [shouldListen, minZone, maxZone]);

  // Cronômetro auxiliar para o modo S/Z
  useEffect(() => {
    if (!isRecording || mode !== "sz_ratio") return;
    if (intensity > 20) {
      const t = setTimeout(() => {
        if (szStep === 1) setSTime(v => +(v + 0.1).toFixed(1));
        else setZTime(v => +(v + 0.1).toFixed(1));
      }, 100);
      return () => clearTimeout(t);
    }
  }, [isRecording, intensity, mode, szStep]);

  const isInGreenZone = intensity >= minZone && intensity <= maxZone;

  return (
    <div className="bg-ink rounded-2xl p-4 sm:p-5 space-y-4">
      
      {/* Topo do Coach Visual */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/15 pb-3">
        <div className="flex items-center gap-2">
          <span className={`w-2.5 h-2.5 rounded-full ${shouldListen ? "bg-ochre" : "bg-white/30"}`} aria-hidden="true" />
          <span className="text-sm font-semibold text-white">Guia visual</span>
          <span className="text-sm text-sage">{shouldListen ? "ouvindo o microfone" : "microfone desligado"}</span>
        </div>

        <div className="flex items-center gap-3">
          {mode === "sustain" && (
            <span className="text-sm font-semibold bg-white/10 text-sage border border-white/20 px-3 py-1 rounded-full">
              Na faixa alvo: {stabilityScore}%
            </span>
          )}
          {!isRecording && (
            <button
              type="button"
              onClick={() => setMicActive(!micActive)}
              aria-pressed={micActive}
              className={`text-sm font-semibold px-3 py-1.5 rounded-lg border transition-colors ${
                micActive
                  ? "bg-ochre border-ochre text-ink"
                  : "bg-white/10 border-white/20 text-sage hover:text-white"
              }`}
            >
              {micActive ? "Parar teste" : "Testar a voz antes de gravar"}
            </button>
          )}
        </div>
      </div>

      {/* ================================================================= */}
      {/* MODO 1: TÚNEL DE ESTABILIDADE (Vogal /a/, Lax Vox, Boca Chiusa)   */}
      {/* ================================================================= */}
      {(mode === "sustain" || mode === "power_target") && (
        <div className="space-y-3">
          <div className="flex justify-between items-center gap-3 text-sm font-semibold" aria-live="polite">
            <span className={`flex items-center gap-2 ${isInGreenZone ? "text-sage" : intensity > maxZone ? "text-[#F0B49C]" : "text-ochre"}`}>
              {intensity < 10 ? <Mic size={16} aria-hidden="true" />
                : isInGreenZone ? <CheckCircle2 size={16} aria-hidden="true" />
                : intensity > maxZone ? <AlertTriangle size={16} aria-hidden="true" />
                : <ArrowUp size={16} aria-hidden="true" />}
              {intensity < 10
                ? "Emita o som contínuo para entrar na faixa alvo."
                : isInGreenZone
                ? "Isso — mantenha a voz firme nessa faixa."
                : intensity > maxZone
                ? "Muito forte. Suavize um pouco para não forçar."
                : "Um pouco mais de projeção para alcançar a faixa alvo."}
            </span>
            <span className="font-mono text-sage shrink-0">{Math.round(intensity)}%</span>
          </div>

          {/* Gráfico de Túnel ao Vivo */}
          <div className="relative h-36 bg-ink rounded-xl border border-white/15 overflow-hidden flex items-end p-2 gap-1">
            {/* Faixa Verde Ideal */}
            <div
              className="absolute left-0 right-0 bg-sage/20 border-y border-dashed border-sage/60 pointer-events-none flex items-center justify-end pr-3"
              style={{
                bottom: `${minZone}%`,
                height: `${maxZone - minZone}%`
              }}
            >
              <span className="text-xs font-semibold text-sage bg-ink/80 px-2 py-0.5 rounded">
                Faixa alvo
              </span>
            </div>

            {/* Barras de Histórico Contínuo */}
            {history.map((val, idx) => {
              const ok = val >= minZone && val <= maxZone;
              return (
                <div
                  key={idx}
                  className={`flex-1 rounded-t transition-all duration-75 ${
                    val < 5 ? "bg-pine-dark" : ok ? "bg-sage" : val > maxZone ? "bg-coral" : "bg-ochre"
                  }`}
                  style={{ height: `${Math.max(4, val)}%` }}
                />
              );
            })}
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* MODO 2: CURVA GUIA DE FREQUÊNCIA (Glissando Sirene / Aviãozinho)  */}
      {/* ================================================================= */}
      {mode === "glissando" && (
        <div className="space-y-2">
          <div className="flex justify-between gap-3 text-sm font-semibold text-sage">
            <span>Siga a trilha pontilhada: grave, agudo, grave</span>
            <span className="font-mono shrink-0">Altura: {Math.round(pitchPct)}%</span>
          </div>
          <div className="relative h-44 bg-ink rounded-xl border border-white/20 overflow-hidden p-4">
            <span className="absolute top-2 left-3 text-xs font-semibold text-sage">Agudo</span>
            <span className="absolute bottom-2 left-3 text-xs font-semibold text-sage">Grave</span>

            {/* Curva Guia SVG */}
            <svg className="w-full h-full inset-0 absolute" viewBox="0 0 100 100" preserveAspectRatio="none">
              <path
                d="M 5 85 Q 50 -10 95 85"
                fill="none"
                stroke="#E9A13B"
                strokeWidth="2"
                strokeDasharray="3 3"
                opacity="0.55"
              />
            </svg>

            {/* Cursor do Paciente */}
            <div
              className="absolute w-11 h-11 rounded-full bg-ochre text-ink flex items-center justify-center border-4 border-white transition-all duration-75"
              style={{
                left: `${isRecording ? Math.min(90, Math.max(8, progressPct)) : 50}%`,
                bottom: `${pitchPct}%`,
                transform: "translate(-50%, 50%)"
              }}
              aria-hidden="true"
            >
              <Plane size={20} />
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* MODO 3: DIAMANTE DE DINÂMICA (Messa di Voce)                      */}
      {/* ================================================================= */}
      {mode === "dynamics" && (
        <div className="space-y-2">
          <div className="flex justify-between gap-3 text-sm font-semibold text-sage">
            <span>Comece suave, cresça no meio e diminua no final</span>
            <span className="shrink-0">Volume: {Math.round(intensity)}%</span>
          </div>
          <div className="relative h-36 bg-ink rounded-xl border border-white/20 overflow-hidden flex items-center justify-center p-4">
            <svg className="w-full h-full absolute inset-0" viewBox="0 0 100 100" preserveAspectRatio="none">
              <polygon
                points="2,50 50,8 98,50 50,92"
                fill="rgba(233, 161, 59, 0.18)"
                stroke="#E9A13B"
                strokeWidth="1.5"
                strokeDasharray="3 2"
              />
            </svg>
            <div
              className="w-full bg-ochre rounded-full transition-all duration-75 z-10 flex items-center justify-center text-sm font-semibold text-ink"
              style={{ height: `${Math.max(12, intensity)}%` }}
            >
              {intensity > 65 ? "Forte" : intensity > 25 ? "Médio" : "Suave"}
            </div>
          </div>
        </div>
      )}

      {/* ================================================================= */}
      {/* MODO 4: RELAÇÃO S / Z (Cronômetro Duplo Guiado)                   */}
      {/* ================================================================= */}
      {mode === "sz_ratio" && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              aria-pressed={szStep === 1}
              onClick={() => setSzStep(1)}
              className={`p-3 rounded-xl border text-left transition-colors ${
                szStep === 1 ? "bg-white/10 border-sage text-white" : "bg-transparent border-white/15 text-sage hover:text-white"
              }`}
            >
              <span className="block text-sm font-semibold">Etapa 1: /S/ (só ar)</span>
              <span className="block text-2xl font-heading font-bold mt-1">{sTime.toFixed(1)}s</span>
              <span className="block text-xs text-sage mt-0.5">Toque para medir o /S/</span>
            </button>
            <button
              type="button"
              aria-pressed={szStep === 2}
              onClick={() => setSzStep(2)}
              className={`p-3 rounded-xl border text-left transition-colors ${
                szStep === 2 ? "bg-white/10 border-ochre text-white" : "bg-transparent border-white/15 text-sage hover:text-white"
              }`}
            >
              <span className="block text-sm font-semibold">Etapa 2: /Z/ (com voz)</span>
              <span className="block text-2xl font-heading font-bold mt-1">{zTime.toFixed(1)}s</span>
              <span className="block text-xs text-sage mt-0.5">Toque para medir o /Z/</span>
            </button>
          </div>
          {sTime > 0 && zTime > 0 && (
            <div className="text-sm font-semibold text-center bg-white/5 py-2 rounded-lg border border-white/15 text-sage" aria-live="polite">
              Índice S/Z preliminar: {(sTime / zTime).toFixed(2)} (esperado: próximo de 1,0)
            </div>
          )}
        </div>
      )}

      {/* ================================================================= */}
      {/* MODO 5: ARTICULAÇÃO E PULSO (Leitura Sobrearticulada / Staccato)  */}
      {/* ================================================================= */}
      {mode === "articulation" && (
        <div className="flex items-center justify-between gap-4 bg-white/5 p-4 rounded-xl border border-white/15">
          <div>
            <p className="text-sm font-semibold text-ochre">Energia da articulação</p>
            <p className="text-sm text-sage mt-1 leading-relaxed">
              Abra bem a boca em cada sílaba — o anel acompanha a energia da voz.
            </p>
          </div>
          <div className="relative w-16 h-16 flex items-center justify-center shrink-0">
            <div
              className="absolute inset-0 rounded-full bg-ochre/30 transition-transform duration-75"
              style={{ transform: `scale(${1 + (intensity / 100) * 0.6})` }}
            />
            <div className="relative w-10 h-10 rounded-full bg-ochre text-ink font-semibold text-xs flex items-center justify-center">
              {Math.round(intensity)}%
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

// ============================================================================
// 3. GRAVADOR DO DESAFIO COM CONTADOR DE META
// ============================================================================
function ChallengeRecorder({ onReady, onRecordingChange, targetDuration }) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [blob, setBlob] = useState(null);
  const [audioURL, setAudioURL] = useState(null);
  const mediaRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => () => {
    if (timerRef.current) clearInterval(timerRef.current);
    if (mediaRef.current?.state === "recording") mediaRef.current.stop();
  }, []);

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, sampleRate: 44100 },
      });
      const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
      const mr = new MediaRecorder(stream, { mimeType: mime });
      mediaRef.current = mr;
      chunksRef.current = [];
      mr.ondataavailable = (e) => e.data.size > 0 && chunksRef.current.push(e.data);
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const b = new Blob(chunksRef.current, { type: "audio/webm" });
        setBlob(b);
        setAudioURL(URL.createObjectURL(b));
        onReady?.(b);
        onRecordingChange?.(false, 0);
      };
      mr.start();
      setElapsed(0);
      setRecording(true);
      onRecordingChange?.(true, 0);
      timerRef.current = setInterval(() => {
        setElapsed((e) => {
          const next = e + 1;
          onRecordingChange?.(true, next);
          return next;
        });
      }, 1000);
    } catch {
      toast.error("Permissão de microfone negada.");
    }
  };

  const stop = () => {
    if (mediaRef.current?.state === "recording") mediaRef.current.stop();
    setRecording(false);
    if (timerRef.current) clearInterval(timerRef.current);
  };

  const reset = () => {
    setBlob(null);
    setAudioURL(null);
    setElapsed(0);
    onReady?.(null);
    onRecordingChange?.(false, 0);
  };

  const pct = targetDuration ? Math.min(100, (elapsed / targetDuration) * 100) : 0;

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3 flex-wrap">
        {!recording && !blob && (
          <Button onClick={start} data-testid="chal-rec-start" className="bg-coral hover:bg-[#9C3D21] text-white font-semibold rounded-xl h-11 px-5">
            <Mic size={16} className="mr-2" aria-hidden="true" /> Gravar
          </Button>
        )}
        {recording && (
          <Button onClick={stop} data-testid="chal-rec-stop" className="bg-white text-ink hover:bg-sage rounded-xl font-semibold h-11 px-5">
            <Square size={15} className="mr-2 fill-ink" aria-hidden="true" /> Parar ({elapsed}s de {targetDuration}s)
          </Button>
        )}
        {blob && !recording && (
          <div className="flex items-center gap-3 w-full flex-wrap">
            <audio src={audioURL} controls aria-label="Ouvir a gravação do desafio" className="max-w-xs h-10" data-testid="chal-playback" />
            <Button variant="outline" onClick={reset} data-testid="chal-reset" className="rounded-xl border-white/25 text-white bg-transparent hover:bg-white/10 hover:text-white">
              <RotateCcw size={14} className="mr-2" /> Gravar Novamente
            </Button>
          </div>
        )}
      </div>
      {recording && targetDuration && (
        <div className="w-full pt-2">
          <div className="flex justify-between gap-3 text-sm font-semibold text-sage mb-1" aria-live="polite">
            <span>Tempo de sustentação</span>
            <span className={elapsed >= targetDuration ? "text-sage" : "text-ochre"}>
              {elapsed >= targetDuration ? "Meta atingida — pode continuar ou parar." : `Meta: ${targetDuration} segundos`}
            </span>
          </div>
          <div className="h-3 bg-white/15 rounded-full overflow-hidden" role="progressbar" aria-valuemin={0} aria-valuemax={targetDuration} aria-valuenow={Math.min(elapsed, targetDuration)} aria-label="Progresso até a meta de tempo">
            <div
              className={`h-full transition-all duration-500 ${elapsed >= targetDuration ? "bg-sage" : "bg-ochre"}`}
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}
    </div>
  );
}

// ============================================================================
// 4. PÁGINA PRINCIPAL DE DESAFIOS VOCAIS
// ============================================================================
export default function VoiceChallenges() {
  const qc = useQueryClient();
  const [params] = useSearchParams();
  const [selectedPatient, setSelectedPatient] = useState(params.get("patient_id") || "");
  const [selectedChallenge, setSelectedChallenge] = useState(null);

  const [filtroIdade, setFiltroIdade] = useState("Todos");
  const [filtroCategoria, setFiltroCategoria] = useState("Todas");

  const [blob, setBlob] = useState(null);
  const [file, setFile] = useState(null);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [lastResult, setLastResult] = useState(null);
  const [resultAudioUrl, setResultAudioUrl] = useState(null);

  const [isRecordingNow, setIsRecordingNow] = useState(false);
  const [recElapsed, setRecElapsed] = useState(0);

  const { data: patients = [] } = useQuery({
    queryKey: ["patients"],
    queryFn: async () => (await api.get("/patients")).data,
  });

  const { data: attempts = [] } = useQuery({
    queryKey: ["challenge-attempts", selectedPatient],
    queryFn: async () => (await api.get(`/voice/challenges/attempts${selectedPatient ? `?patient_id=${selectedPatient}` : ""}`)).data,
  });

  // Carrega o áudio do resultado de forma autenticada (Blob)
  useEffect(() => {
    let url = null;
    if (lastResult?.attempt_id) {
      setResultAudioUrl(null);
      api.get(`/voice/challenges/audio/${lastResult.attempt_id}/download?format=wav`, { responseType: "blob" })
        .then(res => {
          url = URL.createObjectURL(res.data);
          setResultAudioUrl(url);
        })
        .catch(() => {});
    }
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [lastResult?.attempt_id]);

  const downloadAudio = async (format) => {
    try {
      const response = await api.get(`/voice/challenges/audio/${lastResult.attempt_id}/download?format=${format}`, {
        responseType: "blob"
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement("a");
      link.href = url;
      const safeTitle = lastResult.challenge_title ? lastResult.challenge_title.replace(/\s+/g, "_") : "Desafio";
      link.setAttribute("download", `${safeTitle}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      toast.success(`Áudio .${format.toUpperCase()} baixado com sucesso!`);
    } catch {
      toast.error("Erro ao baixar o áudio convertido.");
    }
  };

  const submit = async () => {
    if (!selectedPatient || !selectedChallenge) {
      return toast.error("Selecione o paciente e o desafio primeiro.");
    }
    const src = file || blob;
    if (!src) {
      return toast.error("Grave ou envie um áudio para analisar.");
    }
    setBusy(true);
    try {
      const fd = new FormData();
      const filename = file ? file.name : `challenge_${Date.now()}.webm`;
      fd.append("file", src, filename);
      fd.append("patient_id", selectedPatient);
      fd.append("challenge_type", selectedChallenge.id);
      fd.append("challenge_title", selectedChallenge.title);
      if (notes) fd.append("notes", notes);

      const { data } = await api.post("/voice/challenges/attempt", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      setLastResult(data);
      setBlob(null);
      setFile(null);
      setNotes("");
      toast.success("Execução analisada com sucesso!");
      qc.invalidateQueries({ queryKey: ["challenge-attempts"] });
    } catch (e) {
      toast.error(e.response?.data?.detail || "Falha na análise acústica do desafio.");
    } finally {
      setBusy(false);
    }
  };

  const del = async (id) => {
    if (!window.confirm("Excluir tentativa do histórico?")) return;
    await api.delete(`/voice/challenges/attempts/${id}`);
    qc.invalidateQueries({ queryKey: ["challenge-attempts"] });
    if (lastResult?.attempt_id === id) setLastResult(null);
    toast.success("Tentativa removida.");
  };

  const renderGradeIcon = (g, size = 20) => {
    if (g === "ok") return <CheckCircle2 size={size} className="text-pine shrink-0" aria-hidden="true" />;
    if (g === "warn") return <AlertTriangle size={size} className="text-[#8A5A12] shrink-0" aria-hidden="true" />;
    if (g === "alert") return <AlertCircle size={size} className="text-coral shrink-0" aria-hidden="true" />;
    return <Info size={size} className="text-ink-soft shrink-0" aria-hidden="true" />;
  };

  const humanizeKey = (k) => k.replace(/_/g, " ").replace(/hz|db|pct|sec/g, (m) => m.toUpperCase());

  const desafiosFiltrados = BIBLIOTECA_DESAFIOS.filter((desafio) => {
    const bateIdade = filtroIdade === "Todos" || desafio.faixa_etaria.includes(filtroIdade);
    const bateCat = filtroCategoria === "Todas" || desafio.categoria === filtroCategoria;
    return bateIdade && bateCat;
  });

  return (
    <div className="p-4 sm:p-6 md:p-8 max-w-7xl mx-auto">
      <div className="mb-8 flex flex-col md:flex-row md:items-start justify-between gap-6">
        <div>
          <h1 className="font-heading text-2xl sm:text-3xl font-bold text-ink">Desafios Vocais</h1>
          <p className="text-sm text-ink-soft mt-1 max-w-2xl leading-relaxed">
            Treino guiado com retorno visual em tempo real: o paciente executa, você avalia a tentativa.
            Para medir parâmetros de um áudio, use a <Link to="/voice-lab" className="font-semibold text-pine hover:text-pine-dark underline underline-offset-2">Análise Vocal</Link>.
          </p>
        </div>

        <div className="w-full md:w-72 shrink-0">
          <label htmlFor="chal-patient" className="text-sm font-semibold text-ink block mb-1.5">Paciente</label>
          <Select value={selectedPatient} onValueChange={setSelectedPatient}>
            <SelectTrigger id="chal-patient" className="bg-white border-line h-11"><SelectValue placeholder="Selecionar paciente…" /></SelectTrigger>
            <SelectContent>
              {patients.map((p) => (
                <SelectItem key={p.patient_id} value={p.patient_id} className="font-medium">{p.name}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          {!selectedPatient && (
            <p className="text-sm text-ink-soft mt-2">Selecione o paciente para gravar tentativas e ver o histórico dele.</p>
          )}
        </div>
      </div>

      {/* SALA DE EXECUÇÃO INTERATIVA */}
      {selectedChallenge && (
        <div className="bg-ink text-white rounded-2xl p-5 sm:p-6 md:p-8 mb-8">
          <div className="flex items-start justify-between mb-6 border-b border-white/15 pb-4">
            <div>
              <h2 className="font-heading text-2xl font-bold">{selectedChallenge.title}</h2>
              <p className="text-sm text-sage mt-1 leading-relaxed">Objetivo: {selectedChallenge.target}</p>
            </div>
            <button
              type="button"
              aria-label="Fechar desafio"
              onClick={() => { setSelectedChallenge(null); setBlob(null); setIsRecordingNow(false); }}
              className="text-sage hover:text-white bg-white/10 hover:bg-white/20 w-10 h-10 rounded-full flex items-center justify-center transition-colors shrink-0"
            >
              <X size={18} aria-hidden="true" />
            </button>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
            <div className="lg:col-span-7 space-y-5">
              <div className="bg-white/5 border border-white/15 rounded-2xl p-5">
                <div className="text-sm font-semibold text-ochre mb-1.5">Como fazer</div>
                <p className="text-base md:text-lg font-medium leading-relaxed text-white">{selectedChallenge.instruction}</p>
              </div>

              {selectedChallenge.texto_pratica && (
                <div className="bg-ochre/10 border border-ochre/40 rounded-2xl p-5">
                  <div className="text-sm font-semibold text-ochre mb-2 flex items-center gap-2">
                    <Quote size={14} aria-hidden="true" /> Texto para ler em voz alta
                  </div>
                  <p className="text-xl md:text-2xl italic text-white leading-relaxed font-medium">
                    “{selectedChallenge.texto_pratica}”
                  </p>
                </div>
              )}

              {/* COACH VISUAL INTELIGENTE */}
              <BiofeedbackCoach
                challenge={selectedChallenge}
                isRecording={isRecordingNow}
                elapsed={recElapsed}
              />
            </div>

            <div className="lg:col-span-5 flex flex-col justify-between space-y-6 bg-white/5 p-6 rounded-2xl border border-white/15">
              <div className="space-y-4">
                <div className="text-sm font-semibold text-sage flex items-center gap-2">
                  <Timer size={16} className="text-ochre" aria-hidden="true" /> Gravação da tentativa (meta: {selectedChallenge.target_duration_sec}s)
                </div>

                <div className="bg-white/5 p-5 rounded-2xl border border-white/15">
                  <ChallengeRecorder
                    onReady={setBlob}
                    targetDuration={selectedChallenge.target_duration_sec}
                    onRecordingChange={(rec, el) => {
                      setIsRecordingNow(rec);
                      setRecElapsed(el);
                    }}
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                  <div>
                    <label htmlFor="chal-file" className="text-sm font-semibold text-sage block mb-1.5">Ou envie um áudio salvo</label>
                    <Input
                      id="chal-file"
                      type="file"
                      accept="audio/*,.wav,.mp3,.webm,.ogg"
                      onChange={(e) => setFile(e.target.files?.[0] || null)}
                      className="bg-white/5 border-white/20 text-sage"
                    />
                  </div>
                  <div>
                    <label htmlFor="chal-notes" className="text-sm font-semibold text-sage block mb-1.5">Observação (opcional)</label>
                    <Input
                      id="chal-notes"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Ex.: ataque vocal suave"
                      className="bg-white/5 border-white/20 text-white placeholder:text-sage"
                    />
                  </div>
                </div>
              </div>

              <Button
                onClick={submit}
                disabled={busy || (!blob && !file) || !selectedPatient}
                className="w-full h-12 text-base bg-pine hover:bg-pine-dark text-white font-semibold rounded-xl"
              >
                {busy ? (
                  <><Activity size={18} className="mr-2 animate-spin" aria-hidden="true" /> Avaliando a tentativa…</>
                ) : (
                  <><PlayCircle size={18} className="mr-2" aria-hidden="true" /> Avaliar tentativa</>
                )}
              </Button>
              {!selectedPatient && (
                <p className="text-sm text-sage">Selecione o paciente no topo para salvar esta tentativa no histórico dele.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* RESULTADO DA AVALIAÇÃO */}
      {lastResult && (
        <section aria-label="Resultado da tentativa" className={`border rounded-2xl p-5 sm:p-6 mb-8 ${GRADE_STYLES[lastResult.evaluation?.grade] || "bg-white border-line"}`}>
          <h2 className="text-sm font-semibold mb-4 flex items-center gap-2">
            <Activity size={16} aria-hidden="true" /> Resultado da tentativa
          </h2>

          <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 w-full mb-6">
            <div className="flex items-start gap-4 flex-1">
              {renderGradeIcon(lastResult.evaluation?.grade, 36)}
              <div>
                <div className="font-heading text-xl font-bold text-ink">{lastResult.challenge_title}</div>
                <div className="text-sm mt-1 font-medium leading-relaxed">{lastResult.evaluation?.message}</div>
              </div>
            </div>

            <div className="flex flex-col items-end gap-3 shrink-0 bg-white p-3 rounded-2xl border border-line">
              {resultAudioUrl && <audio src={resultAudioUrl} controls aria-label="Ouvir o áudio da tentativa" className="max-w-[240px] h-10" />}
              <div className="flex items-center gap-1.5">
                <span className="text-sm font-medium text-ink-soft mr-1">Baixar áudio:</span>
                {["wav", "mp3", "ogg"].map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    aria-label={`Baixar áudio da tentativa em ${fmt.toUpperCase()}`}
                    onClick={() => downloadAudio(fmt)}
                    className="bg-white hover:bg-pine hover:text-white text-ink text-xs font-semibold px-2.5 py-1.5 rounded-lg transition-colors border border-line uppercase"
                  >
                    .{fmt}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 bg-white p-5 rounded-2xl border border-line">
            {lastResult.task_metrics && Object.keys(lastResult.task_metrics).length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-ink mb-3">Medidas desta tarefa</h3>
                <div className="grid grid-cols-2 gap-3">
                  {Object.entries(lastResult.task_metrics).map(([k, v]) => (
                    <TaskMetricPill key={k} label={humanizeKey(k)} value={typeof v === "number" ? v.toFixed(2) : v} />
                  ))}
                </div>
              </div>
            )}

            {lastResult.metrics && Object.keys(lastResult.metrics).length > 0 && (
              <div>
                <h3 className="text-sm font-semibold text-ink mb-3">Parâmetros da voz (Praat)</h3>
                <div className="grid grid-cols-2 gap-3">
                  {["duration_sec", "f0_mean_hz", "jitter_local_pct", "shimmer_local_pct", "hnr_db", "intensity_db"].map((k) => (
                    lastResult.metrics[k] != null && (
                      <TaskMetricPill key={k} label={humanizeKey(k)} value={Number(lastResult.metrics[k]).toFixed(2)} />
                    )
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* GRADE DE DESAFIOS + HISTÓRICO */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-8">
        <div className="xl:col-span-2">
          
          {/* Filtros */}
          <div className="mb-6 flex flex-col lg:flex-row gap-3">
            <div className="flex-1 flex items-center gap-1 bg-mist rounded-xl p-1 border border-line" role="group" aria-label="Filtrar por público">
              <span className="px-2 text-sm font-medium text-ink-soft shrink-0">Público</span>
              {["Todos", "Infantil", "Adulto", "Idoso"].map((idade) => (
                <button
                  key={idade}
                  type="button"
                  aria-pressed={filtroIdade === idade}
                  onClick={() => setFiltroIdade(idade)}
                  className={`flex-1 text-sm font-semibold py-2 rounded-lg transition-colors ${
                    filtroIdade === idade ? "bg-white text-ink shadow-sm" : "text-ink-soft hover:text-ink"
                  }`}
                >
                  {idade}
                </button>
              ))}
            </div>

            <div className="flex-1 flex items-center gap-1 bg-mist rounded-xl p-1 border border-line overflow-x-auto" role="group" aria-label="Filtrar por área">
              <span className="px-2 text-sm font-medium text-ink-soft shrink-0">Área</span>
              {["Todas", "Cotidiano", "Canto", "Dublagem", "Fala"].map((cat) => (
                <button
                  key={cat}
                  type="button"
                  aria-pressed={filtroCategoria === cat}
                  onClick={() => setFiltroCategoria(cat)}
                  className={`px-3 text-sm font-semibold py-2 rounded-lg transition-colors whitespace-nowrap ${
                    filtroCategoria === cat ? "bg-white text-ink shadow-sm" : "text-ink-soft hover:text-ink"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>
          {desafiosFiltrados.length === 0 && (
            <p className="text-sm text-ink-soft bg-white border border-line rounded-2xl p-6 mb-6">
              Nenhum desafio para esse público e área. Ajuste os filtros acima.
            </p>
          )}

          {/* Cards de Desafios */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {desafiosFiltrados.map((desafio) => (
              <div
                key={desafio.id}
                className="bg-white border border-line rounded-2xl p-5 hover:border-pine/60 transition-colors flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <div className="flex items-center gap-2">
                      <div className="p-2 rounded-xl bg-sage/60 text-pine" aria-hidden="true">
                        {desafio.categoria === "Canto" && <Music size={16} />}
                        {desafio.categoria === "Dublagem" && <Mic2 size={16} />}
                        {desafio.categoria === "Cotidiano" && <Activity size={16} />}
                        {desafio.categoria === "Fala" && <User size={16} />}
                      </div>
                      <div>
                        <h3 className="font-heading font-bold text-base text-ink leading-tight">{desafio.title}</h3>
                        <p className="text-xs font-medium text-ink-soft mt-0.5">{desafio.categoria} · {desafio.faixa_etaria.join(", ")}</p>
                      </div>
                    </div>
                    <span className="text-xs font-semibold bg-mist text-ink-soft px-2.5 py-1 rounded-full shrink-0">
                      meta {desafio.target_duration_sec}s
                    </span>
                  </div>
                  <p className="text-sm text-ink-soft leading-relaxed mb-4">{desafio.instruction}</p>
                </div>

                <div>
                  <div className="bg-mist border border-line rounded-xl p-3 flex gap-2 items-start mb-4">
                    <Info size={14} className="text-pine shrink-0 mt-0.5" aria-hidden="true" />
                    <p className="text-sm text-ink leading-snug">
                      <span className="font-semibold">Objetivo:</span> {desafio.target}
                    </p>
                  </div>
                  <Button
                    onClick={() => {
                      setSelectedChallenge(desafio);
                      setLastResult(null);
                      setBlob(null);
                      setFile(null);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    className="w-full bg-pine hover:bg-pine-dark text-white font-semibold rounded-xl h-11"
                  >
                    Abrir desafio
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* COLUNA DIREITA: HISTÓRICO */}
        <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 h-fit max-h-[800px] flex flex-col">
          <h2 className="font-heading text-lg font-bold text-ink mb-4">Tentativas anteriores</h2>
          <div className="flex-1 overflow-y-auto pr-1 space-y-3">
            {!selectedPatient ? (
              <p className="text-sm text-ink-soft leading-relaxed bg-mist rounded-2xl border border-line p-4">
                Nenhum paciente selecionado. Escolha um paciente no topo para ver as tentativas dele aqui.
              </p>
            ) : attempts.length === 0 ? (
              <p className="text-sm text-ink-soft leading-relaxed bg-mist rounded-2xl border border-line p-4">
                Este paciente ainda não tem tentativas. Abra um desafio ao lado e grave a primeira.
              </p>
            ) : (
              attempts.map((a) => (
                <div
                  key={a.attempt_id}
                  className={`relative border rounded-2xl transition-colors ${
                    lastResult?.attempt_id === a.attempt_id
                      ? "border-pine bg-mist"
                      : "border-line bg-white hover:bg-mist"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => { setLastResult(a); window.scrollTo({ top: 0, behavior: "smooth" }); }}
                    aria-current={lastResult?.attempt_id === a.attempt_id ? "true" : undefined}
                    className="w-full text-left p-4 pr-10 rounded-2xl"
                  >
                    <span className="flex items-center gap-2 min-w-0">
                      {renderGradeIcon(a.evaluation?.grade, 16)}
                      <span className="font-semibold text-sm text-ink truncate">{a.challenge_title}</span>
                    </span>
                    <span className="block text-sm text-ink-soft mt-1">
                      {new Date(a.created_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}
                    </span>
                    {a.evaluation?.message && (
                      <span className="block text-sm text-ink-soft line-clamp-2 leading-snug bg-white p-2.5 rounded-xl border border-line mt-2">
                        {a.evaluation.message}
                      </span>
                    )}
                  </button>
                  <button
                    type="button"
                    aria-label={`Excluir tentativa de ${a.challenge_title}`}
                    onClick={() => del(a.attempt_id)}
                    className="absolute top-3 right-3 text-ink-soft hover:text-coral transition-colors p-1"
                  >
                    <Trash2 size={14} aria-hidden="true" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

    </div>
  );
}