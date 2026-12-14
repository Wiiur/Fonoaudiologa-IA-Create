import React, { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation } from "@tanstack/react-query";
import api from "@/lib/api";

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
  if (isLoading) return <p style={{ padding: 24 }}>Carregando formulário…</p>;
  if (isError) return <p style={{ padding: 24 }}>Link inválido ou expirado. Peça um novo à clínica.</p>;
  if (done) return (
    <main style={{ padding: 24, maxWidth: 640, margin: "0 auto" }}>
      <h1>Respostas enviadas</h1><p>Obrigado. A clínica já recebeu seu formulário.</p>
    </main>);
  const questions = data?.questions || [];
  const complete = questions.every((_, i) => answers[`q${i + 1}`] !== undefined);
  return (
    <main style={{ padding: 24, maxWidth: 640, margin: "0 auto", fontSize: 17 }}>
      <h1>Questionário da clínica</h1>
      <p>Responda pensando na sua voz nas últimas semanas. 1 = nunca, 5 = sempre.</p>
      {questions.map((q, i) => (
        <fieldset key={i} style={{ margin: "20px 0", border: "1px solid #D8E0DA", borderRadius: 12, padding: 16 }}>
          <legend style={{ fontWeight: 700 }}>{i + 1}. {q}</legend>
          <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
            {[1, 2, 3, 4, 5].map((v) => (
              <button key={v} aria-pressed={answers[`q${i + 1}`] === v}
                onClick={() => setAnswers({ ...answers, [`q${i + 1}`]: v })}
                style={{ flex: 1, minHeight: 52, borderRadius: 10, fontWeight: 700,
                  background: answers[`q${i + 1}`] === v ? "#0E6B5C" : "#EEF3F0",
                  color: answers[`q${i + 1}`] === v ? "#fff" : "#173F35" }}>{v}</button>
            ))}
          </div>
        </fieldset>
      ))}
      <button disabled={!complete || submit.isPending} onClick={() => submit.mutate()}
        style={{ width: "100%", minHeight: 56, borderRadius: 12, background: "#C7512F",
                 color: "#fff", fontWeight: 700, fontSize: 17 }}>
        {submit.isPending ? "Enviando…" : "Enviar respostas"}</button>
    </main>
  );
}
