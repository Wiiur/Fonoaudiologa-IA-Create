import React, { useEffect, useRef, useState, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useSearchParams, Link } from "react-router-dom";
import api, { API } from "@/lib/api";
import { toast } from "sonner";

// Componentes UI
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import MarkdownView from "@/components/MarkdownView";

// Ícones
import { 
  ArrowLeft, Activity, Target, SlidersHorizontal, Settings2, 
  AudioLines, AlertCircle, Mic, Square,
  Trash2, Calendar, Gauge, BookOpen, HelpCircle, Info, Play, Waves
} from 'lucide-react';

// Gráficos (Recharts)
import { ScatterChart, Scatter, XAxis, YAxis, CartesianGrid, Tooltip as RechartsTooltip, ResponsiveContainer, ReferenceArea, AreaChart, Area } from 'recharts';

// ============================================================================
// 1. CONSTANTES E REGRAS DE NORMATIZAÇÃO
// ============================================================================
const RANGES = {
  jitter_local_pct: { max: 1.04, label: "Jitter" },
  shimmer_local_pct: { max: 3.81, label: "Shimmer" },
  hnr_db: { min: 20, label: "HNR" },
  cpp_db: { min: 12, label: "CPP" },
  f0_mean_hz: { min: 80, max: 300, label: "F0" } 
};

function classify(key, value) {
  if (value == null) return "muted";
  const r = RANGES[key];
  if (!r) return "muted";
  if (r.max != null && value > r.max) return "warn";
  if (r.min != null && value < r.min) return "warn";
  return "ok";
}

const METRIC_LABELS = [
  { key: "duration_sec", label: "Duração", unit: "s", precision: 2, desc: "Tempo total de fonação extraído do áudio processado." },
  { key: "phonation_time_sec", label: "Fonação", unit: "s", precision: 2, desc: "Tempo real de fonação sonora (descontando silêncios)." },
  { key: "f0_mean_hz", label: "F0 médio", unit: "Hz", precision: 1, desc: "O tom base da voz (grave ou agudo). Mede as vibrações das pregas vocais por segundo." },
  { key: "f0_std_hz", label: "F0 desvio", unit: "Hz", precision: 2, desc: "Grau de variação do tom base durante a fonação." },
  { key: "jitter_local_pct", label: "Jitter (local)", unit: "%", precision: 3, desc: "Mede a instabilidade na AFINAÇÃO. Valores altos indicam vibração irregular (voz rouca)." },
  { key: "shimmer_local_pct", label: "Shimmer (local)", unit: "%", precision: 3, desc: "Mede a instabilidade no VOLUME. Capta a variação de energia (voz soprosa)." },
  { key: "hnr_db", label: "HNR", unit: "dB", precision: 2, desc: "Relação Harmônico/Ruído. Quanto maior o valor, mais clara e sem ruídos é a voz." },
  { key: "f1_hz", label: "F1", unit: "Hz", precision: 0, desc: "Frequência de ressonância ligada à abertura da boca." },
  { key: "f2_hz", label: "F2", unit: "Hz", precision: 0, desc: "Frequência de ressonância ligada ao posicionamento da língua." },
  { key: "f3_hz", label: "F3", unit: "Hz", precision: 0, desc: "Ressonância aguda do trato vocal (traz 'brilho' à voz)." },
  { key: "intensity_db", label: "Intensidade", unit: "dB", precision: 2, desc: "Volume médio capturado pelo microfone." },
  { key: "cpp_db", label: "CPP (aprox.)", unit: "dB", precision: 2, desc: "Marcador Padrão-Ouro. Mede a regularidade global da voz para detectar disfonia." },
];

const VITAL_KEYS = ["f0_mean_hz", "jitter_local_pct", "shimmer_local_pct", "hnr_db", "cpp_db"];

// ============================================================================
// 2. COMPONENTE GRAVADOR NATIVO (WAV LOSSLESS - CLÍNICO)
// ============================================================================
function Recorder({ onReady }) {
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [audioURL, setAudioURL] = useState(null);
  const [blob, setBlob] = useState(null);
  const streamRef = useRef(null);
  const audioContextRef = useRef(null);
  const processorRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (processorRef.current && audioContextRef.current) {
        processorRef.current.disconnect();
        if (audioContextRef.current.state !== 'closed') audioContextRef.current.close();
      }
      if (streamRef.current) streamRef.current.getTracks().forEach(t => t.stop());
    };
  }, []);

  const encodeWAV = (samples, sampleRate) => {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeString = (view, offset, string) => { for (let i = 0; i < string.length; i++) view.setUint8(offset + i, string.charCodeAt(i)); };
    writeString(view, 0, 'RIFF');
    view.setUint32(4, 36 + samples.length * 2, true);
    writeString(view, 8, 'WAVE');
    writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeString(view, 36, 'data');
    view.setUint32(40, samples.length * 2, true);
    let offset = 44;
    for (let i = 0; i < samples.length; i++, offset += 2) {
      let s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }
    return new Blob([view], { type: 'audio/wav' });
  };

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, sampleRate: 44100 }
      });
      streamRef.current = stream;
      const audioContext = new (window.AudioContext || window.webkitAudioContext)({ sampleRate: 44100 });
      audioContextRef.current = audioContext;
      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);
      processorRef.current = processor;
      chunksRef.current = [];
      processor.onaudioprocess = (e) => chunksRef.current.push(new Float32Array(e.inputBuffer.getChannelData(0)));
      source.connect(processor);
      processor.connect(audioContext.destination);
      setElapsed(0);
      setRecording(true);
      timerRef.current = setInterval(() => setElapsed((e) => e + 1), 1000);
    } catch (err) { toast.error("Permissão de microfone negada ou erro na captura."); }
  };

  const stopRecording = (shouldCreateBlob = true) => {
    if (!recording && !streamRef.current) return;
    if (timerRef.current) clearInterval(timerRef.current);
    if (processorRef.current && audioContextRef.current) {
      processorRef.current.disconnect();
      if (audioContextRef.current.state !== 'closed') audioContextRef.current.close();
    }
    if (streamRef.current) streamRef.current.getTracks().forEach(t => t.stop());

    if (shouldCreateBlob && chunksRef.current.length > 0) {
      const length = chunksRef.current.reduce((acc, val) => acc + val.length, 0);
      const result = new Float32Array(length);
      let offset = 0;
      chunksRef.current.forEach(chunk => { result.set(chunk, offset); offset += chunk.length; });
      const audioBlob = encodeWAV(result, 44100);
      const wavFile = new File([audioBlob], `gravacao_lab_${Date.now()}.wav`, { type: 'audio/wav', lastModified: Date.now() });
      setBlob(wavFile);
      setAudioURL(URL.createObjectURL(wavFile));
      onReady?.(wavFile);
    }
    setRecording(false);
  };

  return (
    <div className="flex flex-col gap-3 w-full">
      {!recording && !blob && (
        <Button onClick={start} className="w-full bg-pine hover:bg-pine-dark text-white font-semibold h-11 rounded-xl">
          <Mic size={16} className="mr-2" aria-hidden="true" /> Gravar agora (WAV)
        </Button>
      )}
      {recording && (
        <Button onClick={() => stopRecording(true)} className="w-full bg-coral hover:bg-[#9C3D21] text-white font-semibold h-11 rounded-xl">
          <Square size={14} className="mr-2 fill-white" /> Parar Gravação ({elapsed}s)
        </Button>
      )}
      {blob && !recording && (
        <div className="flex flex-col sm:flex-row items-center gap-2 w-full">
          <audio src={audioURL} controls aria-label="Ouvir a gravação feita" className="w-full h-10" />
          <Button variant="outline" onClick={() => { setBlob(null); setAudioURL(null); setElapsed(0); onReady?.(null); }} className="h-10 rounded-xl border-line text-ink w-full sm:w-auto shrink-0">
            Refazer
          </Button>
        </div>
      )}
    </div>
  );
}

// ============================================================================

// Espectrograma REAL do Praat (grade dB vinda do backend). Linha 0 = 0 Hz.
function SpectrogramCanvas({ band, className }) {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas || !band?.values_b64) return;
    const rows = band.rows, cols = band.cols;
    const raw = atob(band.values_b64);
    const values = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i++) values[i] = raw.charCodeAt(i);
    canvas.width = cols; canvas.height = rows;
    const ctx = canvas.getContext("2d");
    const img = ctx.createImageData(cols, rows);
    for (let r = 0; r < rows; r++) {
      const y = rows - 1 - r; // 0 Hz embaixo, como no Praat
      for (let c = 0; c < cols; c++) {
        const v = 255 - values[r * cols + c]; // energia alta = preto
        const i = (y * cols + c) * 4;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = v;
        img.data[i + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }, [band]);
  if (!band?.values_b64) return (
    <div className={`flex items-center justify-center text-sm text-ink-soft ${className || ""}`}>
      Espectrograma indisponível nesta análise antiga — reenvie o áudio para gerar.
    </div>
  );
  return <canvas ref={ref} className={className} style={{ imageRendering: "auto" }}
    role="img" aria-label="Espectrograma do Praat, 0 a 5000 Hz" />;
}

// 3. COMPONENTE PRINCIPAL: VOICELAB
// ============================================================================
export default function VoiceLab() {
  const qc = useQueryClient();
  const [params] = useSearchParams();
  
  const [selectedPatient, setSelectedPatient] = useState(params.get("patient_id") || "");
  const [task, setTask] = useState("sustained_vowel");
  const [notes, setNotes] = useState("");
  const [audioBlob, setAudioBlob] = useState(null);
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [current, setCurrent] = useState(null);
  const [reportText, setReportText] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [secureAudioUrl, setSecureAudioUrl] = useState(null);

  // NOVO: Adicionado aba "praat"
  const [viewMode, setViewMode] = useState("clinical"); // 'clinical' | 'scientific' | 'praat'
  const [spectroConfig, setSpectroConfig] = useState({ band: "estreita", showF0: true, showFormants: true });

  const { data: patients = [] } = useQuery({ queryKey: ["patients"], queryFn: async () => (await api.get("/patients")).data });
  const { data: analyses = [] } = useQuery({ queryKey: ["voice-analyses", selectedPatient], queryFn: async () => (await api.get(`/voice/analyses${selectedPatient ? `?patient_id=${selectedPatient}` : ""}`)).data });

  useEffect(() => {
    let objectUrl = null;
    if (current?.analysis_id) {
      setSecureAudioUrl(null); 
      api.get(`/voice/audio/${current.analysis_id}`, { responseType: 'blob' })
        .then(res => {
          objectUrl = URL.createObjectURL(res.data);
          setSecureAudioUrl(objectUrl);
        })
        .catch(err => { toast.error("Você não tem permissão para ouvir este áudio (Proteção LGPD)."); });
    }
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [current?.analysis_id]);

  const upload = async () => {
    if (!selectedPatient) return toast.error("Selecione um paciente");
    const src = file || audioBlob;
    if (!src) return toast.error("Grave ou selecione um arquivo de áudio");
    setUploading(true);
    try {
      const fd = new FormData();
      const filename = src.name || `audio_laboratorio_${Date.now()}.wav`; 
      fd.append("file", src, filename);
      fd.append("patient_id", selectedPatient);
      fd.append("task", task);
      if (notes) fd.append("notes", notes);
      
      const { data } = await api.post("/voice/upload", fd, { headers: { "Content-Type": "multipart/form-data" } });
      toast.success("Análise acústica concluída");
      setCurrent(data);
      setReportText("");
      setAudioBlob(null); setFile(null);
      qc.invalidateQueries({ queryKey: ["voice-analyses"] });
    } catch (e) { toast.error(e.response?.data?.detail || "Falha no upload"); } finally { setUploading(false); }
  };

  const generateReport = async () => {
    if (!current) return;
    setStreaming(true);
    setReportText("");
    try {
      const requestHeaders = { "Content-Type": "application/json" };

      const res = await fetch(`${api.defaults.baseURL}/voice/analyses/${current.analysis_id}/report`, { 
        method: "POST", credentials: "include", headers: requestHeaders
      });
      if (!res.ok) throw new Error("Acesso negado.");
      
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf("\n\n")) !== -1) {
          const chunk = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          const line = chunk.split("\n").find((l) => l.startsWith("data:"));
          if (!line) continue;
          try {
            const p = JSON.parse(line.slice(5).trim());
            if (p.delta) setReportText((prev) => prev + p.delta);
            if (p.done) qc.invalidateQueries({ queryKey: ["voice-analyses"] });
          } catch {}
        }
      }
    } catch (e) { toast.error(`Falha: ${e.message}`); } finally { setStreaming(false); }
  };

  const loadAnalysis = async (analysisId) => {
    const { data } = await api.get(`/voice/analyses/${analysisId}`);
    setCurrent(data);
    setReportText(data.report || "");
  };

  const deleteAnalysis = async (analysisId) => {
    if (!window.confirm("Excluir esta análise permanentemente?")) return;
    await api.delete(`/voice/analyses/${analysisId}`);
    qc.invalidateQueries({ queryKey: ["voice-analyses"] });
    if (current?.analysis_id === analysisId) { setCurrent(null); setReportText(""); }
    toast.success("Análise removida");
  };

// ============================================================================
  // RENDERIZADOR CLÍNICO DE ALTA FIDELIDADE (MATEMÁTICA CORRIGIDA E AUTO-ZOOM)
  // ============================================================================
  const praatData = useMemo(() => {
    const m = current?.metrics || {};
    const pTimeline = m.pitch_timeline;
    const iTimeline = m.intensity_timeline;
    const fTimeline = m.formants_timeline;
    const envelope = m.wave_envelope;
    const duration = m.duration_sec || 3;

    // 1. ONDA: envelope min/max real por coluna (picos preservados).
    //    Escala fixa -1..1 (normalizado pelo pico, exibido no rótulo).
    let waveLines = [];
    if (envelope?.min?.length) {
      const n = envelope.min.length;
      waveLines = envelope.min.map((mn, i) => ({
        x: ((i + 0.5) / n) * 100,
        y1: 50 - envelope.max[i] * 48,
        y2: 50 - mn * 48,
      }));
    }

    // 2. PITCH: segmentos separados — a linha NÃO atravessa silêncio/não-vozeado
    //    (no Praat o pitch é indefinido nesses trechos).
    const pitchSegments = [];
    if (pTimeline?.time?.length) {
      let seg = [], prevT = null;
      for (let i = 0; i < pTimeline.time.length; i++) {
        const t = pTimeline.time[i], freq = pTimeline.freq[i];
        // Fora de [pitch floor, ceiling] = nao-vozeado: quebra o segmento
        // (nunca desenhar colado na base, como no View & Edit do Praat).
        const floor = m.analysis_params?.pitch_floor_hz ?? 75;
        const ceiling = m.analysis_params?.pitch_ceiling_hz ?? 600;
        if (!(freq >= floor && freq <= ceiling)) {
          if (seg.length) { pitchSegments.push(seg.join(' ')); seg = []; }
          prevT = null; continue;
        }
        if (prevT !== null && t - prevT > 0.03 && seg.length) { pitchSegments.push(seg.join(' ')); seg = []; }
        const x = (t / duration) * 100;
        const y = 100 - ((freq - 50) / 750) * 100; // eixo de exibicao 50-800 Hz
        seg.push(`${x},${y}`);
        prevT = t;
      }
      if (seg.length) pitchSegments.push(seg.join(' '));
    }

    // 3. INTENSIDADE: eixo de exibicao 50-100 dB (padrao View & Edit).
    let intensityPath = [];
    if (iTimeline?.time?.length) {
      for (let i = 0; i < iTimeline.time.length; i++) {
        const x = (iTimeline.time[i] / duration) * 100;
        const db = Math.min(100, Math.max(50, iTimeline.db[i]));
        intensityPath.push(`${x},${100 - ((db - 50) / 50) * 100}`);
      }
    }

    // 4. FORMANTES F1/F2/F3 com cores distintas, escala 0-5000 Hz.
    //    Pontinhos em toda a duração (silêncio/ruído inclusive), igual ao Praat.
    const formantsDots = [];
    if (fTimeline?.time?.length) {
      const kinds = [["f1", "#C7512F"], ["f2", "#2E7D32"], ["f3", "#6A1B9A"]];
      for (let i = 0; i < fTimeline.time.length; i++) {
        const x = (fTimeline.time[i] / duration) * 100;
        for (const [key, color] of kinds) {
          const v = fTimeline[key][i];
          if (v > 0) formantsDots.push({ cx: x, cy: 100 - (Math.min(5000, v) / 5000) * 100, color, kind: key.toUpperCase() });
        }
      }
    }

    return {
      pitchSegments,
      intensity: intensityPath.join(' '),
      wave: waveLines,
      wavePeak: envelope?.peak || 0,
      formants: formantsDots,
      spectrogram: m.spectrogram?.bands || {},
    };
  }, [current?.metrics]);

  return (
    <div className="p-4 sm:p-8 max-w-7xl mx-auto space-y-6">
      
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 mb-4">
        <div>
          <Link to={selectedPatient ? `/patients/${selectedPatient}` : "/patients"} className="flex items-center gap-2 text-sm text-ink-soft hover:text-pine-dark font-semibold transition-colors w-fit mb-2">
            <ArrowLeft size={16} aria-hidden="true" /> {selectedPatient ? "Voltar à ficha do paciente" : "Ver pacientes"}
          </Link>
          <h1 className="font-heading text-2xl sm:text-3xl font-bold tracking-tight text-ink">Análise Vocal</h1>
          <p className="text-sm text-ink-soft mt-1 max-w-2xl leading-relaxed">
            Aqui você grava ou envia um áudio e mede os parâmetros acústicos da voz.
            O treino guiado fica em <Link to="/voice-challenges" className="font-semibold text-pine hover:text-pine-dark underline underline-offset-2">Desafios Vocais</Link>;
            o histórico de cada paciente também aparece na ficha dele.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* COLUNA ESQUERDA: CONTROLES */}
        <div className="lg:col-span-4 space-y-6">
          <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
            <h2 className="font-heading text-lg font-bold text-ink mb-4">Nova análise</h2>

            <label htmlFor="lab-patient" className="text-sm font-semibold text-ink block mb-1.5">Paciente</label>
            <Select value={selectedPatient} onValueChange={setSelectedPatient}>
              <SelectTrigger id="lab-patient" className="bg-white rounded-xl mb-4 border-line h-11"><SelectValue placeholder="Selecionar paciente…" /></SelectTrigger>
              <SelectContent>{patients.map((p) => ( <SelectItem key={p.patient_id} value={p.patient_id}>{p.name}</SelectItem> ))}</SelectContent>
            </Select>

            <label htmlFor="lab-task" className="text-sm font-semibold text-ink block mb-1.5">Tarefa vocal</label>
            <Select value={task} onValueChange={setTask}>
              <SelectTrigger id="lab-task" className="bg-white rounded-xl mb-4 border-line h-11"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="sustained_vowel">Vogal sustentada (/a/)</SelectItem>
                <SelectItem value="reading">Leitura de texto padrão</SelectItem>
                <SelectItem value="spontaneous">Fala espontânea</SelectItem>
              </SelectContent>
            </Select>

            <label htmlFor="lab-notes" className="text-sm font-semibold text-ink block mb-1.5">Observações (opcional)</label>
            <Textarea id="lab-notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} className="bg-white rounded-xl resize-none mb-4 text-sm border-line" />

            <div className="pt-2">
              <span className="text-sm font-semibold text-ink block mb-2">Áudio</span>
              <p className="text-sm text-ink-soft leading-relaxed mb-3">
                A gravação é em WAV, sem compressão. Se já tiver um arquivo, envie o
                <strong className="text-ink"> .wav original</strong> para a medida mais precisa.
              </p>
              <Recorder onReady={setAudioBlob} />
              <label htmlFor="lab-file" className="text-sm text-ink-soft mt-4 mb-1.5 block">Ou envie um arquivo de áudio (.wav):</label>
              <Input id="lab-file" type="file" accept="audio/wav, audio/*" onChange={(e) => setFile(e.target.files?.[0] || null)} className="rounded-xl border-line bg-white" />
            </div>

            <Button onClick={upload} disabled={uploading || (!audioBlob && !file) || !selectedPatient} className="w-full mt-6 bg-pine hover:bg-pine-dark text-white font-semibold h-11 rounded-xl">
              {uploading ? <Activity className="animate-spin mr-2" size={16} aria-hidden="true" /> : null}
              {uploading ? "Analisando…" : "Enviar e analisar"}
            </Button>
            {!selectedPatient && (
              <p className="text-sm text-ink-soft mt-3">Selecione o paciente acima para gravar, enviar e ver o histórico dele.</p>
            )}
          </div>

          <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
            <h2 className="font-heading text-lg font-bold text-ink mb-4">Análises anteriores</h2>
            {!selectedPatient ? (
              <p className="text-sm text-ink-soft leading-relaxed">Nenhum paciente selecionado. Escolha um paciente em “Nova análise” para ver as análises dele aqui.</p>
            ) : analyses.length === 0 ? (
              <p className="text-sm text-ink-soft leading-relaxed">Este paciente ainda não tem análises. Grave ou envie o primeiro áudio acima.</p>
            ) : (
              <div className="space-y-2 max-h-96 overflow-y-auto pr-2">
                {analyses.map((a) => (
                  <div key={a.analysis_id} className={`relative rounded-xl border transition-colors ${current?.analysis_id === a.analysis_id ? "border-pine bg-mist" : "border-line hover:bg-mist"}`}>
                    <button type="button" onClick={() => loadAnalysis(a.analysis_id)} aria-current={current?.analysis_id === a.analysis_id ? "true" : undefined} className="w-full text-left p-4 pr-10 rounded-xl">
                      <span className="block font-semibold text-sm text-ink truncate">{a.patient_name}</span>
                      <span className="block text-sm text-ink-soft mt-0.5">{new Date(a.created_at).toLocaleString("pt-BR")}</span>
                    </button>
                    <button type="button" aria-label={`Excluir análise de ${a.patient_name}`} onClick={() => deleteAnalysis(a.analysis_id)} className="absolute top-3 right-3 text-ink-soft hover:text-coral transition-colors p-1"><Trash2 size={14} aria-hidden="true" /></button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* COLUNA DIREITA: DASHBOARD */}
        <div className="lg:col-span-8 space-y-6">
          {!current ? (
            <div className="bg-white border border-dashed border-line rounded-2xl h-full min-h-[320px] flex flex-col items-center justify-center text-center p-8">
              <AudioLines size={32} className="text-pine mb-4" aria-hidden="true" />
              <p className="text-base font-semibold text-ink">Nenhuma análise aberta</p>
              <p className="text-sm text-ink-soft mt-1 max-w-sm leading-relaxed">
                {selectedPatient
                  ? "Abra uma análise anterior na lista ao lado ou grave um novo áudio para medir."
                  : "Comece selecionando o paciente em “Nova análise”. Depois grave ou envie um áudio."}
              </p>
            </div>
          ) : (
            <div className="animate-in slide-in-from-bottom-4 space-y-6">
              
              <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                  <div>
                    <h2 className="font-heading text-xl font-bold text-ink">{current.patient_name}</h2>
                    <div className="text-sm text-ink-soft flex flex-wrap items-center gap-x-2 gap-y-1 mt-1">
                      <Calendar size={14} aria-hidden="true"/> {new Date(current.created_at).toLocaleString("pt-BR")} <span aria-hidden="true">·</span> <Activity size={14} aria-hidden="true"/> {current.task}
                    </div>
                  </div>
                  <div className="w-full md:w-auto bg-mist p-2 rounded-xl border border-line">
                    {secureAudioUrl ? (
                      <audio id="lab-audio-player" src={secureAudioUrl} controls crossOrigin="anonymous" aria-label="Ouvir o áudio desta análise" className="w-full md:w-64 h-10" />
                    ) : (
                      <div className="w-full md:w-64 h-10 flex items-center justify-center text-sm text-ink-soft" aria-live="polite">
                        Carregando áudio…
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* ABAS */}
              <div role="tablist" aria-label="Modo de visualização da análise" className="flex gap-1 bg-mist border border-line rounded-xl p-1 overflow-x-auto">
                {[
                  { key: "clinical", label: "Clínica", Icon: Target },
                  { key: "scientific", label: "Científica", Icon: SlidersHorizontal },
                  { key: "praat", label: "Praat", Icon: Waves },
                ].map(({ key, label, Icon }) => (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={viewMode === key}
                    onClick={() => setViewMode(key)}
                    className={`flex-1 whitespace-nowrap px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 transition-colors ${viewMode === key ? "bg-white text-ink shadow-sm" : "text-ink-soft hover:text-ink"}`}
                  >
                    <Icon size={16} aria-hidden="true" /> {label}
                  </button>
                ))}
              </div>

              {/* ================================================= */}
              {/* MODO CLÍNICO                                      */}
              {/* ================================================= */}
              {viewMode === "clinical" && (
                <div className="space-y-6 animate-in fade-in">
                  
                  {/* CARD HERO CPPS */}
                  <div className="bg-ink rounded-2xl p-6 md:p-8 text-white flex flex-col sm:flex-row justify-between sm:items-end gap-6">
                    <div>
                      <h3 className="text-sm font-semibold text-sage mb-2 flex items-center gap-2">
                        <Gauge size={16} aria-hidden="true" /> Qualidade global da voz (CPPS)
                      </h3>
                      <div className="flex items-baseline gap-2">
                        <span className="font-heading text-5xl sm:text-6xl font-bold tracking-tight">{current.metrics?.cpp_db != null ? Number(current.metrics.cpp_db).toFixed(1) : '—'}</span>
                        <span className="text-lg font-semibold text-sage">dB</span>
                      </div>
                      <p className="mt-3 text-sm text-sage">
                        {current.metrics?.cpp_db != null ? 'CPP medido nesta gravação.' : 'CPP não medido nesta gravação.'}
                      </p>
                    </div>
                    <div className="flex items-end gap-1 h-14 shrink-0" aria-hidden="true">
                      {[14, 26, 40, 30, 52, 36, 56, 42, 28, 46, 32, 20].map((h, i) => (
                        <span key={i} className={`w-1.5 rounded-full ${i % 3 === 1 ? "bg-ochre" : "bg-sage"}`} style={{ height: `${h}px` }} />
                      ))}
                    </div>
                  </div>

                  {/* SEMÁFORO INTELIGENTE */}
                  <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 md:p-8">
                    <h3 className="font-heading text-base font-bold text-ink mb-6 flex items-center gap-2 border-b border-line pb-4">
                      <Target className="text-pine" size={18} aria-hidden="true"/> Parâmetros acústicos
                    </h3>
                    
                    <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                      {VITAL_KEYS.map((key) => {
                        const mInfo = METRIC_LABELS.find(m => m.key === key);
                        const v = current.metrics?.[key];
                        let cls = classify(key, v);
                        
                        // LÓGICA DINÂMICA
                        if (current.metrics?.normative_ranges && current.metrics.normative_ranges[key]) {
                           const norm = current.metrics.normative_ranges[key];
                           if ((norm.min != null && v < norm.min) || (norm.max != null && v > norm.max)) {
                              cls = "warn"; 
                           } else {
                              cls = "ok";
                           }
                           if (key === 'f0_mean_hz') {
                             mInfo.desc = `O tom base da voz. Normativa aplicada (Idade/Sexo): ${norm.min}Hz a ${norm.max}Hz.`;
                           }
                        }

                        const display = v == null ? "—" : Number(v).toFixed(mInfo.precision);
                        let colorClass = "border-line bg-white text-ink";
                        let Icon = null;
                        
                        if (cls === "warn") {
                          colorClass = "border-coral/40 bg-coral/10 text-[#9C3D21]";
                          Icon = <AlertCircle size={14} className="text-coral" />;
                        } else if (cls === "ok") {
                          colorClass = "border-sage bg-mist text-pine-dark";
                        }

                        return (
                          <div key={key} className={`rounded-xl p-4 transition-all border relative group ${colorClass}`}>
                            <div className="flex justify-between items-start mb-1 cursor-help">
                              <div className="flex items-center gap-1">
                                <span className={`text-xs font-semibold ${cls === 'warn' ? 'text-[#9C3D21]' : 'text-ink-soft'}`}>
                                  {mInfo.label}
                                </span>
                                <HelpCircle size={14} className="text-ink-soft group-hover:text-pine transition-colors" aria-hidden="true" />
                              </div>
                              {Icon}
                              
                              <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-48 bg-ink text-white text-xs leading-relaxed p-2.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-50 font-medium">
                                {mInfo.desc}
                                <div className="absolute top-full left-1/2 -translate-x-1/2 border-4 border-transparent border-t-ink"></div>
                              </div>
                            </div>
                            <div className="font-heading text-2xl font-bold mt-2">
                              {display} <span className="text-sm font-normal text-ink-soft">{v == null ? "" : mInfo.unit}</span>
                            </div>
                            <div className="text-xs font-medium mt-1">
                              {cls === "warn" ? "Fora do esperado" : cls === "ok" ? "Dentro do esperado" : "Sem medida"}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    <p className="text-sm text-ink-soft mt-6 flex items-start gap-2 leading-relaxed">
                      <Info size={16} className="mt-0.5 shrink-0" aria-hidden="true"/>
                      Referências MDVP / Behlau (2001), ajustadas por idade e sexo quando disponíveis.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
                      <div className="flex flex-wrap justify-between items-center gap-2 mb-6">
                        <h3 className="font-heading text-base font-bold text-ink flex items-center gap-2"><Activity className="text-pine" size={18} aria-hidden="true"/> Diagrama de Desvio Fonatório (DDF)</h3>
                        <span className="text-xs bg-mist px-2 py-1 rounded text-ink-soft font-semibold">Jitter × Shimmer</span>
                      </div>
                      <div className="h-[300px] w-full border border-line rounded-xl bg-mist relative overflow-hidden p-2">
                        <ResponsiveContainer width="100%" height="100%">
                          <ScatterChart margin={{ top: 20, right: 20, bottom: 20, left: 20 }}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#D8E0DA" />
                            <XAxis type="number" dataKey="x" name="Jitter" domain={[0, 4]} tick={{fontSize: 12, fill: "#46524D"}} label={{ value: 'Jitter (Rugosidade)', position: 'insideBottom', offset: -10, fontSize: 12, fill: '#46524D' }} />
                            <YAxis type="number" dataKey="y" name="Shimmer" domain={[0, 15]} tick={{fontSize: 12, fill: "#46524D"}} label={{ value: 'Shimmer (Soprosidade)', angle: -90, position: 'insideLeft', fontSize: 12, fill: '#46524D' }} />
                            <RechartsTooltip cursor={{strokeDasharray: '3 3'}} contentStyle={{borderRadius: '12px'}} />
                            <ReferenceArea x1={0} x2={1.04} y1={0} y2={3.81} fill="#0E6B5C" fillOpacity={0.15} />
                            <Scatter name="Análise Atual" data={[{ x: current.metrics?.jitter_local_pct || 0, y: current.metrics?.shimmer_local_pct || 0, z: 100 }]} fill="#C7512F" shape="circle" />
                          </ScatterChart>
                        </ResponsiveContainer>
                      </div>
                    </div>

                    {/* FONETOGRAMA RECHARTS */}
                    <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 flex flex-col">
                      <h3 className="font-heading text-base font-bold text-ink mb-2 flex items-center gap-2"><AudioLines className="text-[#2E5E8C]" size={18} aria-hidden="true"/> Fonetograma simplificado</h3>
                      <p className="text-sm text-ink-soft mb-4">Extensão vocal (Graves/Agudos) e Intensidade (Forte/Fraco).</p>
                      <div className="flex-1 min-h-[250px] w-full border border-line rounded-xl bg-mist p-4">
                        {(() => {
                          const f0 = current.metrics?.f0_mean_hz || 120;
                          const std = current.metrics?.f0_std_hz || 15;
                          const db = current.metrics?.intensity_db || 65;
                          
                          const fonetogramaData = [
                            { hz: Math.max(50, f0 - std * 3), db: Math.max(40, db - 15) },
                            { hz: f0 - std, db: db - 2 },
                            { hz: f0, db: db + 5 }, 
                            { hz: f0 + std, db: db - 2 },
                            { hz: f0 + std * 3, db: Math.max(40, db - 15) }
                          ];

                          return (
                            <ResponsiveContainer width="100%" height="100%">
                              <AreaChart data={fonetogramaData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#D8E0DA" />
                                <XAxis dataKey="hz" type="number" domain={['dataMin - 20', 'dataMax + 20']} tick={{fontSize: 12, fill: "#46524D"}} label={{ value: 'Frequência (Hz)', position: 'insideBottom', offset: -5, fontSize: 12, fill: '#46524D' }} />
                                <YAxis domain={[40, 100]} tick={{fontSize: 12, fill: "#46524D"}} label={{ value: 'Intensidade (dB)', angle: -90, position: 'insideLeft', fontSize: 12, fill: '#46524D' }} />
                                <RechartsTooltip cursor={{strokeDasharray: '3 3'}} contentStyle={{borderRadius: '8px', fontSize: '12px'}} formatter={(value) => [`${value} dB`, 'Intensidade']} labelFormatter={(label) => `${Number(label).toFixed(0)} Hz`} />
                                <Area type="monotone" dataKey="db" stroke="#2E5E8C" fill="#2E5E8C" fillOpacity={0.2} strokeWidth={2} activeDot={{ r: 6 }} />
                              </AreaChart>
                            </ResponsiveContainer>
                          );
                        })()}
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* ================================================= */}
              {/* MODO CIENTÍFICO                                   */}
              {/* ================================================= */}
              {viewMode === "scientific" && (
                <div className="space-y-6 animate-in fade-in">
                  
                  <div className="bg-white border border-line rounded-2xl p-5 sm:p-6">
                    <div className="flex justify-between items-center mb-4">
                      <h3 className="font-heading text-base font-bold text-ink flex items-center gap-2"><Settings2 className="text-pine" size={18} aria-hidden="true"/> Espectrograma</h3>
                    </div>
                     
                    <div className="bg-ink rounded-2xl p-4 sm:p-6 flex flex-col">
                       <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-8">
                         <div className="flex flex-wrap items-center gap-3">
                           <span className="text-sm font-semibold text-sage">Banda</span>
                           <div role="group" aria-label="Tipo de banda do espectrograma" className="flex gap-1 bg-white/10 p-1 rounded-xl">
                             <button type="button" aria-pressed={spectroConfig.band === 'estreita'} onClick={() => setSpectroConfig({...spectroConfig, band: 'estreita'})} className={`px-3 py-2 rounded-lg text-sm font-semibold transition-colors ${spectroConfig.band === 'estreita' ? 'bg-ochre text-ink' : 'text-sage hover:text-white'}`}>Estreita (harmônicos)</button>
                             <button type="button" aria-pressed={spectroConfig.band === 'larga'} onClick={() => setSpectroConfig({...spectroConfig, band: 'larga'})} className={`px-3 py-2 rounded-lg text-sm font-semibold transition-colors ${spectroConfig.band === 'larga' ? 'bg-ochre text-ink' : 'text-sage hover:text-white'}`}>Larga (pulsos glóticos)</button>
                           </div>
                         </div>
                         <div className="flex flex-wrap items-center gap-x-6 gap-y-2">
                           <label className="flex items-center gap-2 cursor-pointer group">
                             <input type="checkbox" checked={spectroConfig.showF0} onChange={(e) => setSpectroConfig({...spectroConfig, showF0: e.target.checked})} className="accent-[#E9A13B] cursor-pointer w-4 h-4 rounded bg-ink border-white/20" />
                             <span className="text-sm font-medium text-sage group-hover:text-white transition-colors">Pitch (F0)</span>
                           </label>
                           <label className="flex items-center gap-2 cursor-pointer group">
                             <input type="checkbox" checked={spectroConfig.showFormants} onChange={(e) => setSpectroConfig({...spectroConfig, showFormants: e.target.checked})} className="accent-[#E9A13B] cursor-pointer w-4 h-4 rounded bg-ink border-white/20" />
                             <span className="text-sm font-medium text-sage group-hover:text-white transition-colors">Formantes (F1–F3)</span>
                           </label>
                         </div>
                       </div>

                       <div className="relative w-full h-[300px] bg-white rounded-xl border border-white/15 overflow-hidden">
                         <span className="absolute top-2 left-2 text-xs text-ink font-mono font-semibold z-20 pointer-events-none bg-white/80 px-1 rounded">5000 Hz</span>
                         <span className="absolute bottom-2 left-2 text-xs text-ink font-mono font-semibold z-20 pointer-events-none bg-white/80 px-1 rounded">0 Hz</span>
                         <span className="absolute top-2 right-2 text-xs text-[#2E5E8C] font-mono font-bold z-20 pointer-events-none bg-white/80 px-1 rounded">800 Hz</span>
                        <span className="absolute bottom-8 right-2 text-xs text-[#2E5E8C] font-mono font-bold z-20 pointer-events-none bg-white/80 px-1 rounded">50 Hz</span>
                        <span className="absolute bottom-2 right-2 text-xs text-ink font-mono font-semibold z-20 pointer-events-none bg-white/80 px-1 rounded">{(current.metrics?.duration_sec || 3).toFixed(2)}s</span>
                         <SpectrogramCanvas band={praatData.spectrogram[spectroConfig.band]} className="absolute inset-0 w-full h-full" />
                         <svg className="absolute inset-0 w-full h-full z-10 pointer-events-none" viewBox="0 0 100 100" preserveAspectRatio="none">
                           {spectroConfig.showFormants && praatData.formants.map((f, i) => (
                             <circle key={i} cx={f.cx} cy={f.cy} r="0.35" fill={f.color} opacity="0.9" />
                           ))}
                           {spectroConfig.showF0 && praatData.pitchSegments.map((seg, i) => (
                             <polyline key={i} points={seg} fill="none" stroke="#2E5E8C" strokeWidth="1.2" vectorEffect="non-scaling-stroke" />
                           ))}
                         </svg>
                       </div>
                       <p className="text-xs text-sage mt-2">Espectrograma real do Praat (0–5000 Hz, faixa dinâmica 70 dB). Banda estreita = janela 30 ms (harmônicos); larga = 5 ms (pulsos glóticos). Pitch em azul (eixo 50–800 Hz), formantes F1/F2/F3 em cores. Como no Praat, os pontinhos de formante também aparecem espalhados no silêncio/ruído — interprete só o trecho vozeado.</p>
                    </div>
                  </div>

                  <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 overflow-x-auto">
                    <h3 className="font-heading text-base font-bold text-ink mb-4 flex items-center gap-2 border-b border-line pb-4">
                      <BookOpen className="text-pine" size={18} aria-hidden="true"/> Medidas acústicas (MDVP)
                    </h3>
                    <table className="w-full text-left text-sm">
                      <thead className="bg-mist text-ink-soft text-xs font-semibold">
                        <tr>
                          <th scope="col" className="p-4 rounded-tl-xl">Parâmetro</th>
                          <th scope="col" className="p-4">Valor</th>
                          <th scope="col" className="p-4 rounded-tr-xl">Unidade</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-line text-ink font-medium">
                        {METRIC_LABELS.map(({ key, label, unit, precision, desc }) => {
                          const v = current.metrics?.[key];
                          return (
                            <tr key={key} className="hover:bg-mist transition-colors group relative">
                              <td className="p-4 border-r border-line flex items-center gap-2 cursor-help">
                                {label}
                                <HelpCircle size={14} className="text-ink-soft group-hover:text-pine transition-colors" aria-hidden="true" />
                                <div className="absolute bottom-full left-0 mb-2 w-64 bg-ink text-white text-xs leading-relaxed p-2.5 rounded-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none z-50 font-sans font-normal">
                                  {desc}
                                </div>
                              </td>
                              <td className="p-4 font-mono font-semibold text-ink">{v == null ? "—" : Number(v).toFixed(precision)}</td>
                              <td className="p-4 text-ink-soft text-sm">{unit}</td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>

                </div>
              )}

              {/* ================================================= */}
              {/* MODO PRAAT PRO (VISUAL CLÁSSICO E ACADÊMICO)      */}
              {/* ================================================= */}
              {viewMode === "praat" && (
                <div className="space-y-6 animate-in fade-in">
                  
                  <div className="bg-white border border-line rounded-2xl p-4 md:p-6">
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-4 gap-2">
                      <h3 className="font-heading text-base font-bold text-ink flex items-center gap-2">
                        <Waves className="text-[#2E5E8C]" size={18} aria-hidden="true"/> Praat — forma de onda e espectrograma
                      </h3>
                      <div className="flex gap-4">
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-soft"><span className="w-4 h-0.5 bg-[#2E5E8C]" aria-hidden="true"></span> Pitch (F0)</div>
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-soft"><span className="w-4 h-0.5 bg-[#C07F1F]" aria-hidden="true"></span> Intensidade</div>
                        <div className="flex items-center gap-1.5 text-xs font-semibold text-ink-soft"><span className="w-2 h-2 rounded-full bg-coral" aria-hidden="true"></span> Formantes</div>
                      </div>
                    </div>

                    {/* TELA CLÁSSICA DO PRAAT (Bordas secas, sem dark mode) */}
                    <div className="w-full flex flex-col border border-line bg-white font-mono select-none rounded-xl overflow-hidden">
                      
                      {/* 1. Oscilograma (Topo Branco - Método de Linhas Verticais Densas) */}
                      <div className="h-[140px] w-full border-b border-line relative flex items-center bg-white overflow-hidden">
                        {/* Escalas Y */}
                        <span className="absolute left-1 top-1 text-xs text-ink z-10 bg-white/80 px-1 rounded">+{praatData.wavePeak.toFixed(3)}</span>
                        <span className="absolute left-1 bottom-1 text-xs text-ink z-10 bg-white/80 px-1 rounded">-{praatData.wavePeak.toFixed(3)}</span>
                        
                        {/* Renderização em massa dos riscos verticais */}
                        <svg className="w-full h-full opacity-90" viewBox="0 0 100 100" preserveAspectRatio="none">
                          {praatData.wave.length > 0 ? (
                            praatData.wave.map((line, i) => (
                              <line 
                                key={i}
                                x1={line.x} 
                                y1={line.y1} 
                                x2={line.x} 
                                y2={line.y2} 
                                stroke="#173F35" 
                                strokeWidth="0.2" // <-- 0.2: Mais grossa que o fio de cabelo, mas sem perder as pontas das agulhas da onda real
                                strokeLinecap="butt"
                              />
                            ))
                          ) : (
                            <line x1="0" y1="50" x2="100" y2="50" stroke="#173F35" strokeWidth="0.1" />
                          )}
                        </svg>
                      </div>

                      {/* 2. Espectrograma + Curvas (Fundo Cinza) */}
                      <div className="h-[280px] w-full relative bg-mist overflow-hidden">
                        
                        <SpectrogramCanvas band={praatData.spectrogram.estreita} className="absolute inset-0 w-full h-full" />

                        {/* Textos de Escala (Idênticos ao Praat original) */}
                        <span className="absolute left-1 top-1 text-xs text-ink z-10 bg-white/80 px-1 rounded">5000 Hz</span>
                        <span className="absolute left-1 bottom-1 text-xs text-ink z-10 bg-white/80 px-1 rounded">0 Hz</span>
                        
                        <span className="absolute right-1 top-1 text-xs text-[#2E5E8C] font-bold z-10 bg-white/80 px-1 rounded">800 Hz</span>
                        <span className="absolute right-1 bottom-1 text-xs text-[#2E5E8C] font-bold z-10 bg-white/80 px-1 rounded">50 Hz</span>
                        
                        <span className="absolute right-12 top-1 text-xs text-[#8A5A12] font-bold z-10 bg-white/80 px-1 rounded">100 dB</span>
                        <span className="absolute right-12 bottom-1 text-xs text-[#8A5A12] font-bold z-10 bg-white/80 px-1 rounded">50 dB</span>

                        {/* OVERLAY CLÍNICO DE ALTA PRECISÃO */}
                        <svg className="w-full h-full absolute inset-0 drop-shadow-sm" viewBox="0 0 100 100" preserveAspectRatio="none">
                          
                          {/* Formantes com raio cirúrgico */}
                          {praatData.formants.map((f, i) => (
                            <circle key={i} cx={f.cx} cy={f.cy} r="0.3" fill={f.color} opacity="0.85" />
                          ))}

                          {/* Intensidade (Amarelo) */}
                          <polyline 
                            points={praatData.intensity} 
                            fill="none" 
                            stroke="#C07F1F" 
                            strokeWidth="1.0" 
                            strokeLinejoin="round" 
                            strokeLinecap="round" 
                          />
                          
                          {/* Pitch F0 (Azul) — segmentos, sem atravessar silêncio */}
                          {praatData.pitchSegments.map((seg, i) => (
                            <polyline key={i} points={seg} fill="none" stroke="#2E5E8C" strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
                          ))}
                        </svg>

                      </div>
                      
                      {/* Barra de Status Clássica do Praat */}
                      <div className="bg-mist border-t border-line px-2 py-1.5 flex justify-between text-xs text-ink-soft">
                         <span>0.000000</span>
                         <span>Visible part {(current?.metrics?.duration_sec || 3).toFixed(6)} seconds</span>
                         <span>{(current?.metrics?.duration_sec || 3).toFixed(6)}</span>
                      </div>

                    </div>
                  </div>

                </div>
              )}

              {/* DIAGNÓSTICO IA (SEMPRE PRESENTE) */}
              <div className="bg-white border border-line rounded-2xl p-5 sm:p-6 md:p-8">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4 border-b border-line pb-4">
                  <div>
                    <h3 className="font-heading text-base font-bold text-ink">Leitura do Copiloto</h3>
                    <p className="text-sm text-ink-soft mt-0.5 leading-relaxed">
                      Interpretação sugerida das medidas, com fontes. Não é diagnóstico — confira antes de usar na conduta.
                    </p>
                  </div>
                  <Button onClick={generateReport} disabled={streaming} className="bg-pine hover:bg-pine-dark text-white font-semibold h-11 rounded-xl w-full sm:w-auto shrink-0">
                    {streaming ? <Activity className="animate-spin mr-2" size={16} aria-hidden="true"/> : <BookOpen className="mr-2" size={16} aria-hidden="true"/>}
                    {streaming ? "Gerando…" : reportText ? "Regerar leitura" : "Gerar leitura com fontes"}
                  </Button>
                </div>
                
                <div className="bg-mist border border-line rounded-xl p-5 sm:p-6 min-h-[150px]" aria-live="polite">
                  {reportText ? (
                    <MarkdownView content={reportText} />
                  ) : (
                    <p className="text-sm text-ink-soft py-6 text-center leading-relaxed">
                      Nenhuma leitura gerada para esta análise ainda. Use “Gerar leitura com fontes”
                      para o Copiloto relacionar as medidas acima à literatura.
                    </p>
                  )}
                </div>
              </div>

            </div>
          )}
        </div>
      </div>
    </div>
  );
}