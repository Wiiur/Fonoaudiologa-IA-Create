# Voice Lab x Praat real — comparação mesmo áudio (2026-12-18)

Método: baixado o **Praat 7.0.03 oficial** (barren, fon.hum.uva.nl) e rodado
`praat-reference.praat` sobre `teste-vogal-sintetica.wav` (vogal /a/ sintética
3 s, F0 130→160 Hz + vibrato, silêncio 0–0,3 s, ruído 2,2–2,5 s, vogal
150 Hz 2,5–2,9 s; formantes-alvo F1 730 / F2 1090 / F3 2440 Hz).
Mesmo arquivo passado pelo `analyze_audio` do Voice Lab (`run_voicelab.py`).
Dados fictícios, sem paciente. Saída bruta: `praat-reference.txt`,
`voicelab-metrics.json`, imagem `antes-depois-praat.png`.

## Números: batiam (o motor já era Praat via parselmouth)

| Medida | Praat 7.0.03 | Voice Lab |
|---|---|---|
| F0 médio / desvio | 145,79 / 8,30 Hz | 145,79 / 8,30 Hz |
| Jitter local | 0,242 % | 0,242 % |
| Shimmer local | 0,844 % | 0,844 % |
| Intensidade média | 77,74 dB | 77,74 dB |
| HNR | 24,72 dB | 24,77 dB (versão do Praat no parselmouth) |
| F1/F2/F3 (0,4–2,1 s) | 800 / 1188 / 2431 Hz | timeline idêntica ponto a ponto |

## Gráficos: NÃO batiam — corrigido

1. **Espectrograma era falso**: fundo de ruído decorativo (`feTurbulence`)
   na aba Praat; na aba científica, barras FFT em tempo real com rótulos
   invertidos (0 Hz no topo, 22,05 kHz embaixo), botão banda estreita/larga
   sem efeito e toggles F0/formantes desenhando linhas horizontais fixas.
   → Backend agora calcula o espectrograma real do Praat (janela 30 ms
   estreita / 5 ms larga, 0–5000 Hz, faixa dinâmica 70 dB, grade base64
   ~132 KB/análise) e o frontend desenha essa grade com overlays reais.
2. **Pitch atravessava o silêncio**: polyline ligava 2,19 s → 2,51 s por
   cima do trecho não-vozeado (no Praat é indefinido). → segmentos quebrados.
3. **Onda perdia picos**: 1 amostra a cada N (pico desenhado 0,738 vs real
   1,0) + auto-zoom + rótulo fixo ±0,0500 falso. → envelope min/max por
   coluna, rótulo com o pico real.
4. **Intensidade achatada**: escala 50–100 dB escondia o silêncio (36 dB).
   → escala fixa 30–100 dB rotulada.
5. **Formantes indistinguíveis**: todos vermelhos. → F1/F2/F3 em cores.
6. **Tempo de fonação sempre 0,0** e sem F0 min/máx/mediana. → calculados
   (fonação 2,29 s; F0 127,8 / 147,9 / 160,6 Hz no teste).
7. Cursor vertical fixo no centro removido; `voice_plot.py` (não usado)
   alinhado aos mesmos parâmetros (pitch 75–500, formante 5500).

Análises antigas (sem a grade) mostram aviso para reenviar o áudio.
Testes: `backend/tests/test_voice_lab_praat.py` 4/4; build frontend OK.
**Não deployado** — aguardando aprovação do Willian (screenshot antes/depois).
