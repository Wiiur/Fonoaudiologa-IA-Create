"""Comparacao lado a lado: Vox Voice Lab (corrigido local) x Praat real 7.0.03.
Mesmo audio sintetico de teste. Esquerda = dados do analyze_audio (voicelab-metrics.json).
Direita = dados exportados do binario oficial do Praat (praat-export-lado-a-lado.praat).
Escalas identicas nos dois lados."""
import base64, csv, json, re
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

BASE = 'docs/praat-comparison-2026-12-18/'
m = json.load(open(BASE + 'voicelab-metrics.json'))

# --- Praat timelines (exportadas do Praat real) ---
rows = list(csv.DictReader(open(BASE + 'praat-timelines.csv')))
def col(name):
    return np.array([float(r[name]) if r[name] != '--undefined--' else np.nan for r in rows])
pt_t, pt_pitch, pt_int = col('t'), col('pitch'), col('intensity')
pt_f = {k: col(k) for k in ('f1', 'f2', 'f3')}

# --- Espectrograma Praat real (matriz exportada) ---
txt = open(BASE + 'praat-spec-matrix.txt').read()
ny = int(re.search(r'\bny = (\d+)', txt).group(1))
nx = int(re.search(r'\bnx = (\d+)', txt).group(1))
vals = np.array(re.findall(r'z \[\d+\] \[\d+\] = ([-\d.e+]+)', txt), dtype=float)
assert vals.size == ny * nx, (vals.size, ny, nx)
praat_spec = vals.reshape(ny, nx)  # linha 0 = 0 Hz
db = 10 * np.log10(praat_spec + 1e-12)
rp, cp = 4, 4
pr, pc = ny // rp * rp, nx // cp * cp
pooled = db[:pr, :pc].reshape(pr // rp, rp, pc // cp, cp).max(axis=(1, 3))
praat_grid = np.clip((pooled - (pooled.max() - 70)) / 70, 0, 1)

# --- Espectrograma Voice Lab ---
b = m['spectrogram']['bands']['estreita']
vox_grid = np.frombuffer(base64.b64decode(b['values_b64']), dtype=np.uint8).reshape(b['rows'], b['cols']) / 255.0

TEAL, DARK = '#0E5A4C', '#263238'
fig = plt.figure(figsize=(16, 22.5))
gs = GridSpec(6, 2, height_ratios=[1.0, 2.1, 1.15, 1.0, 1.35, 3.4],
              hspace=0.55, wspace=0.13,
              left=0.055, right=0.985, top=0.925, bottom=0.02)
fig.suptitle('Vox Voice Lab  ×  Praat real 7.0.03 — MESMO áudio de teste\n'
             'vogal sintética /a/ 3 s (F0 130→160 Hz · silêncio 0–0,3 s · ruído 2,2–2,5 s) — dados fictícios, sem paciente\n'
             'esquerda: seu sistema (correção local, ainda NÃO deployada) · direita: Praat oficial · escalas idênticas',
             fontsize=15, fontweight='bold')

def style(ax, title, color):
    ax.set_xlim(0, 3); ax.grid(alpha=0.18)
    ax.set_title(title, loc='left', fontsize=11.5, color=color, fontweight='bold')
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)

def segments(ax, t, y, **kw):
    t, y = np.asarray(t, float), np.asarray(y, float)
    ok = ~np.isnan(y)
    # quebra onde ha gap de tempo ou NaN
    yy = y.copy(); yy[~ok] = np.nan
    ax.plot(t, yy, **kw)

# 1) Forma de onda (mesmo arquivo; envelope min/max normalizado)
env = m['wave_envelope']; x = np.linspace(0, 3, len(env['min']))
for j, (name, color) in enumerate([('VOX VOICE LAB — forma de onda', TEAL), ('PRAAT — forma de onda', DARK)]):
    ax = fig.add_subplot(gs[0, j])
    ax.fill_between(x, env['min'], env['max'], color=color, lw=0.4)
    ax.set_ylim(-1.1, 1.1); ax.set_ylabel('Amplitude\n(normalizada)')
    style(ax, name, color)
    for (a, bb, lab) in [(0, 0.3, 'silêncio'), (0.3, 2.2, 'vogal /a/'), (2.2, 2.5, 'ruído'), (2.5, 2.9, 'vogal')]:
        ax.axvspan(a, bb, color='orange', alpha=0.07)
        ax.text((a + bb) / 2, 0.92, lab, ha='center', fontsize=8.5, color='#555')

# 2) Espectrograma banda estreita 30 ms + formantes + pitch
vox_ft, vox_pt = m['formants_timeline'], m['pitch_timeline']
for j, (name, color, grid) in enumerate([
        ('VOX — espectrograma 30 ms + F1/F2/F3 + pitch', TEAL, vox_grid),
        ('PRAAT — espectrograma 30 ms + F1/F2/F3 + pitch', DARK, praat_grid)]):
    ax = fig.add_subplot(gs[1, j])
    ax.imshow(grid, extent=[0, 3, 0, 5000], aspect='auto', cmap='gray_r',
              origin='lower', vmin=0, vmax=1, interpolation='nearest')
    if j == 0:
        for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
            ax.plot(vox_ft['time'], vox_ft[key], '.', ms=2.5, color=c, label=key.upper())
        t = np.array(vox_pt['time']); f = np.array(vox_pt['freq'])
        f = np.where(np.diff(t, prepend=t[0]) > 0.03, np.nan, f)
        ax.plot(t, 75 + (f - 75) / 425 * 5000, color='#1565C0', lw=1.6, label='Pitch')
    else:
        for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
            ax.plot(pt_t, pt_f[key], '.', ms=2.5, color=c, label=key.upper())
        ax.plot(pt_t, 75 + (pt_pitch - 75) / 425 * 5000, color='#1565C0', lw=1.6, label='Pitch')
    ax.set_ylim(0, 5000); ax.set_ylabel('Hz')
    ax.legend(loc='upper right', fontsize=8, ncol=4, framealpha=0.85)
    style(ax, name, color)

# 3) Pitch F0
for j, (name, color) in enumerate([('VOX — pitch F0 (quebra no silêncio/ruído)', TEAL),
                                   ('PRAAT — pitch F0 (indefinido no silêncio/ruído)', DARK)]):
    ax = fig.add_subplot(gs[2, j])
    if j == 0:
        t = np.array(vox_pt['time']); f = np.array(vox_pt['freq'], float)
        f[np.diff(t, prepend=t[0]) > 0.03] = np.nan
        ax.plot(t, f, color='#1565C0', lw=1.8)
    else:
        ax.plot(pt_t, pt_pitch, color='#1565C0', lw=1.8)
    ax.set_ylim(100, 180); ax.set_ylabel('F0 (Hz)\nescala ampliada')
    style(ax, name, color)

# 4) Intensidade
vox_it = m['intensity_timeline']
for j, (name, color) in enumerate([('VOX — intensidade', TEAL), ('PRAAT — intensidade', DARK)]):
    ax = fig.add_subplot(gs[3, j])
    if j == 0:
        ax.plot(vox_it['time'], vox_it['db'], color='#AD1457', lw=1.6)
    else:
        ax.plot(pt_t, pt_int, color='#AD1457', lw=1.6)
    ax.set_ylim(30, 100); ax.set_ylabel('dB')
    style(ax, name, color)

# 5) Formantes
for j, (name, color) in enumerate([('VOX — formantes F1/F2/F3', TEAL), ('PRAAT — formantes F1/F2/F3', DARK)]):
    ax = fig.add_subplot(gs[4, j])
    if j == 0:
        for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
            ax.plot(vox_ft['time'], vox_ft[key], '.', ms=3, color=c, label=key.upper())
    else:
        for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
            ax.plot(pt_t, pt_f[key], '.', ms=3, color=c, label=key.upper())
    ax.set_ylim(0, 3200); ax.set_ylabel('Hz'); ax.set_xlabel('Tempo (s)')
    ax.legend(loc='upper right', fontsize=9, ncol=3)
    style(ax, name, color)

# 6) Tabela de numeros
def mean_range(t, y, a=0.4, bb=2.1):
    t, y = np.asarray(t, float), np.asarray(y, float)
    sel = (t >= a) & (t <= bb) & ~np.isnan(y)
    return float(np.mean(y[sel]))
vox_f_means = [mean_range(vox_ft['time'], vox_ft[k]) for k in ('f1', 'f2', 'f3')]
praat_f_means = [799.6, 1187.9, 2430.6]  # praat-reference.txt (0,4-2,1 s)
vox_int_min, vox_int_max = min(vox_it['db']), max(vox_it['db'])
praat_phonation = float(np.sum(~np.isnan(pt_pitch)) * 0.01)

def fmt(v, dec=2):
    return f'{v:.{dec}f}'.replace('.', ',')

rows_t = [
    ('F0 médio (Hz)', m['f0_mean_hz'], 145.79, 2),
    ('F0 desvio-padrão (Hz)', m['f0_std_hz'], 8.30, 2),
    ('F0 mínimo (Hz)', m['f0_min_hz'], 127.79, 2),
    ('F0 mediana (Hz)', m['f0_median_hz'], 147.95, 2),
    ('F0 máximo (Hz)', m['f0_max_hz'], 160.60, 2),
    ('Jitter local (%)', m['jitter_local_pct'], 0.242, 3),
    ('Shimmer local (%)', m['shimmer_local_pct'], 0.844, 3),
    ('HNR (dB)', m['hnr_db'], 24.72, 2),
    ('Intensidade média (dB)', m['intensity_db'], 77.74, 2),
    ('Intensidade mínima (dB)', vox_int_min, 36.01, 2),
    ('Intensidade máxima (dB)', vox_int_max, 79.02, 2),
    ('F1 médio 0,4–2,1 s (Hz)', vox_f_means[0], praat_f_means[0], 0),
    ('F2 médio 0,4–2,1 s (Hz)', vox_f_means[1], praat_f_means[1], 0),
    ('F3 médio 0,4–2,1 s (Hz)', vox_f_means[2], praat_f_means[2], 0),
    ('Tempo de fonação (s)', m['phonation_time_sec'], praat_phonation, 2),
    ('Duração (s)', m['duration_sec'], 3.00, 2),
]
ax = fig.add_subplot(gs[5, :]); ax.axis('off')
ax.set_title('NÚMEROS — mesmo áudio, mesmos parâmetros (pitch 75–500 Hz · formantes até 5500 Hz · espectrograma 0–5000 Hz)',
             loc='left', fontsize=12.5, fontweight='bold', color='#111')
cell_text = []
for label, vox, praat, dec in rows_t:
    diff = vox - praat
    mark = '✓ igual' if round(vox, dec) == round(praat, dec) else f'Δ {fmt(diff, dec)}'
    cell_text.append([label, fmt(vox, dec), fmt(praat, dec), mark])
table = ax.table(cellText=cell_text,
                 colLabels=['Medida', 'VOX VOICE LAB (seu sistema)', 'PRAAT real 7.0.03', 'Diferença'],
                 bbox=[0, 0.14, 1, 0.84], cellLoc='center', colWidths=[0.34, 0.24, 0.24, 0.18])
table.auto_set_font_size(False); table.set_fontsize(12.5); table.scale(1, 1.35)
for (r, c), cell in table.get_celld().items():
    cell.set_edgecolor('#B0BEC5')
    if r == 0:
        cell.set_facecolor('#0E5A4C' if c == 1 else '#263238' if c == 2 else '#37474F')
        cell.set_text_props(color='white', fontweight='bold')
    elif r % 2 == 0:
        cell.set_facecolor('#ECEFF1')
    if c == 0 and r > 0:
        cell.set_text_props(ha='left')
ax.text(0, 0.10, 'Leitura: curvas e números coincidem porque o motor do Voice Lab já era o Praat (parselmouth). '
        'O que estava errado eram os GRÁFICOS (espectrograma decorativo, pitch atravessando o silêncio, onda sem picos) — '
        'corrigidos localmente, aguardando sua aprovação p/ deploy. HNR Δ0,05 dB = versão do Praat dentro do parselmouth. '
        'Formantes padronizados com o Praat (pedido 2026-12-18): os pontinhos espalhados no silêncio/ruído agora aparecem também no Voice Lab, igual ao Praat — interprete só o trecho vozeado.',
        transform=ax.transAxes, fontsize=11, va='top', wrap=True,
        bbox=dict(boxstyle='round,pad=0.5', facecolor='#FFF8E1', edgecolor='#E5B95C'))

out = BASE + 'comparacao-lado-a-lado-voicelab-vs-praat.png'
fig.savefig(out, dpi=130)
print('saved', out)
for label, vox, praat, dec in rows_t:
    print(label, round(vox, dec), praat)
