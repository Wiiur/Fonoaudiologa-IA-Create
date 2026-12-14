import React, { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import api from "@/lib/api";

/* Formulário público do paciente (link por token).
   Identidade calma da clínica: tinta/pinho/ocre sobre névoa,
   texto grande, alvos ≥52px, progresso visível. */
function WaveMark() {
  return (
    <div className="flex items-end gap-1 h-8" aria-hidden="true">
      {[10, 18, 26, 20, 30, 22, 14].map((h, i) => (
        <span
          key={i}
          className={`w-1.5 rounded-full ${i % 3 === 1 ? "bg-ochre" : "bg-pine"}`}
          style={{ height: `${h}px` }}
        />
      ))}
    </div>
  );
}

export default function ProtocolForm() {
  const { token } = useParams();
  const [answers, setAnswers] = useState({});
  const [done, setDone] = useState(false);
  const { data, isLoading, isError } = useQuery({
    queryKey: ["public_protocol", token],
    queryFn: async () => (await api.get(`/public/protocols/${token}`)).data,
    retry: false,
  });
  const submit = useMutation({
    mutationFn: () => api.post(`/public/protocols/${token}`, { answers }),
    onSuccess: () => setDone(true),
  });

  if (isLoading) {
    return (
      <main className="min-h-screen bg-mist px-4 py-10">
        <p className="max-w-xl mx-auto text-base text-ink-soft" aria-live="polite">
          Carregando formulário…
        </p>
      </main>
    );
  }
  if (isError) {
    return (
      <main className="min-h-screen bg-mist px-4 py-10">
        <div className="max-w-xl mx-auto bg-white border border-line rounded-2xl p-6">
          <WaveMark />
          <h1 className="font-heading text-2xl font-bold text-ink mt-4">Link inválido ou expirado</h1>
          <p className="text-base text-ink-soft leading-relaxed mt-2">
            Este formulário não está mais disponível. Peça um novo link à clínica para responder.
          </p>
        </div>
      </main>
    );
  }
  if (done) {
    return (
      <main className="min-h-screen bg-mist px-4 py-10">
        <div className="max-w-xl mx-auto bg-white border border-line rounded-2xl p-6">
          <CheckCircle2 size={36} className="text-pine" aria-hidden="true" />
          <h1 className="font-heading text-2xl font-bold text-ink mt-4">Respostas enviadas</h1>
          <p className="text-base text-ink-soft leading-relaxed mt-2">
            Obrigado. A clínica já recebeu seu formulário e vai considerar as respostas no seu acompanhamento.
          </p>
        </div>
      </main>
    );
  }

  const questions = data?.questions || [];
  const answered = questions.filter((_, i) => answers[`q${i + 1}`] !== undefined).length;
  const complete = questions.length > 0 && answered === questions.length;

  return (
    <main className="min-h-screen bg-mist px-4 py-8 sm:py-10">
      <div className="max-w-xl mx-auto">
        <WaveMark />
        <h1 className="font-heading text-2xl sm:text-3xl font-bold text-ink mt-4">Questionário da clínica</h1>
        <p className="text-base text-ink-soft leading-relaxed mt-2">
          Responda pensando na sua voz nas últimas semanas. Para cada item, escolha um número:
          <strong className="text-ink"> 1 = nunca</strong> e <strong className="text-ink">5 = sempre</strong>.
          Suas respostas vão direto para a clínica.
        </p>

        <div className="mt-6" aria-live="polite">
          <p className="text-sm font-medium text-ink-soft">
            {answered} de {questions.length} {questions.length === 1 ? "pergunta respondida" : "perguntas respondidas"}
          </p>
          <div
            className="h-2.5 bg-sage rounded-full overflow-hidden mt-2"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={questions.length}
            aria-valuenow={answered}
            aria-label="Progresso do questionário"
          >
            <div
              className="h-full bg-pine rounded-full transition-all duration-300"
              style={{ width: questions.length ? `${(answered / questions.length) * 100}%` : "0%" }}
            />
          </div>
        </div>

        {questions.map((q, i) => (
          <fieldset key={i} className="mt-5 bg-white border border-line rounded-2xl p-5">
            <legend className="float-left w-full text-base font-semibold text-ink leading-relaxed">
              {i + 1}. {q}
            </legend>
            <div className="clear-both flex gap-2 pt-3">
              {[1, 2, 3, 4, 5].map((v) => {
                const selected = answers[`q${i + 1}`] === v;
                return (
                  <button
                    key={v}
                    type="button"
                    aria-pressed={selected}
                    aria-label={`Nota ${v} de 5${v === 1 ? " — nunca" : v === 5 ? " — sempre" : ""}`}
                    onClick={() => setAnswers({ ...answers, [`q${i + 1}`]: v })}
                    className={`flex-1 min-h-[52px] rounded-xl text-lg font-bold transition-colors ${
                      selected
                        ? "bg-pine text-white"
                        : "bg-mist text-ink border border-line hover:border-pine"
                    }`}
                  >
                    {v}
                  </button>
                );
              })}
            </div>
            <div className="flex justify-between text-sm text-ink-soft mt-2" aria-hidden="true">
              <span>1 · nunca</span>
              <span>5 · sempre</span>
            </div>
          </fieldset>
        ))}

        <button
          type="button"
          disabled={!complete || submit.isPending}
          onClick={() => submit.mutate()}
          className="w-full min-h-[56px] rounded-xl bg-coral hover:bg-[#9C3D21] disabled:opacity-50 disabled:hover:bg-coral text-white font-semibold text-base mt-6 transition-colors"
        >
          {submit.isPending ? "Enviando…" : "Enviar respostas"}
        </button>
        {!complete && (
          <p className="text-sm text-ink-soft text-center mt-3">
            Responda todas as perguntas para enviar.
          </p>
        )}
        {submit.isError && (
          <p className="text-sm font-medium text-[#9C3D21] text-center mt-3" role="alert">
            Não foi possível enviar agora. Confira sua conexão e tente de novo — suas respostas continuam aqui.
          </p>
        )}
      </div>
    </main>
  );
}
