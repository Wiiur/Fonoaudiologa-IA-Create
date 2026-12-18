# 5 testes — Vox Voice Lab × Praat real 7.0.03 (2026-12-18)

Pedido do Willian: fazer 5 testes e mostrar a comparação do sistema dele com o Praat.
Método: 5 áudios sintéticos diferentes (3 s cada, sem paciente), rodados nos DOIS:
Vox = `analyze_audio` local corrigido (ainda NÃO deployado); Praat = binário oficial 7.0.03.
Mesmos parâmetros: pitch 75–500 Hz, formantes até 5500 Hz, espectrograma 30 ms 0–5000 Hz.
Cada imagem: esquerda Vox, direita Praat, escalas idênticas — onda, espectrograma+F1/F2/F3+pitch,
pitch, intensidade, formantes (com pontinhos no silêncio/ruído, padronizado) e tabela de números.

## Veredito: funcionando corretamente nos 5 testes ✅
F0 médio, jitter, shimmer, HNR, intensidade média e tempo de fonação IGUAIS nos 5 testes.
Maiores diferenças encontradas (todas explicáveis, nenhuma clínica):
- Intensidade mínima teste 4: Δ0,74 dB (amostragem da linha do tempo no silêncio).
- F3 médio teste 4: Δ4 Hz em 2546 Hz (0,16%; média da linha do tempo Vox × média interna Praat).
- F1 médio teste 3: Δ2 Hz. HNR teste 1: Δ0,01 dB (versão do Praat dentro do parselmouth).

## Os 5 testes
1. Vogal /a/ grave estável — F0 médio 109,13 = 109,13 Hz; jitter 0,209 = 0,209%; HNR 28,53 × 28,54 dB.
2. Vogal /i/ aguda subindo — F0 médio 237,43 = 237,43 Hz; jitter 0,162 = 0,162%; HNR 31,53 = 31,53 dB.
3. Vogal /u/ descendo com pausa — F0 médio 155,76 = 155,76 Hz; pitch quebra na pausa nos dois; HNR 38,79 = 38,79 dB.
4. Vogal /a/ rouca irregular — jitter 0,935 = 0,935%; shimmer 5,916 = 5,916%; HNR baixo 8,09 = 8,09 dB (detecta a rouquidão igual).
5. Sílabas /a/–/i/–/u/ com fricativa /s/ — F0 médio 188,98 = 188,98 Hz; formantes mudam por sílaba igual nos dois; fonação 1,93 = 1,93 s.

## Arquivos
- `resumo-5-testes-vox-vs-praat.png` — números-chave dos 5 testes numa imagem.
- `teste1-vox-vs-praat.png` … `teste5-vox-vs-praat.png` — comparação completa de cada teste.
- `resultados-5-testes.csv` — todas as medidas Vox × Praat × diferença.
- `testeN.wav`, `testeN-vox.json`, `testeN-praat.json` — áudios e dados brutos.
- `run_5_tests.py` — reproduzível (requer praat_barren 7.0.03 + parselmouth).

Nada deployado/commitado — aguardando aprovação do Willian (junto com tenant/backup + gráficos Praat).
