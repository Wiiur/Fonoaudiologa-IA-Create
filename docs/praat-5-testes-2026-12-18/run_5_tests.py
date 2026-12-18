"""5 testes Vox Voice Lab x Praat real 7.0.03 — audios sinteticos variados, sem paciente.
Gera wav, roda analyze_audio (Vox local corrigido) e binario oficial Praat nos MESMOS arquivos,
mesmos parametros (pitch 75-500, formantes 5500, espectrograma 30ms 0-5000Hz).
Saida: 5 imagens lado a lado + 1 resumo + tabela CSV/MD com diferencas."""
import ast, base64, csv, json, os, re, struct, subprocess, sys, wave
import numpy as np
import parselmouth
from parselmouth.praat import call
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.dirname(os.path.abspath(__file__))
PRAAT = os.path.expanduser('~/workspace/tools/praat/praat_barren')
SR = 44100; DUR = 3.0
t = np.arange(int(SR * DUR)) / SR

# ---------- sintese ----------
def vowel(f0_track, formants, amp=1.0, jitter_amt=0.0, shimmer_amt=0.0, noise_amt=0.0, seed=1):
    """f0_track: array Hz (0 = silencio). formants: lista (F,B) ou funcao t->lista."""
    rng = np.random.default_rng(seed)
    f0 = f0_track.copy().astype(float)
    voiced = f0 > 0
    if jitter_amt > 0:  # perturbacao ciclo a ciclo aprox: ruido filtrado no f0
        n = rng.normal(0, 1, len(t))
        k = np.ones(220) / 220
        n = np.convolve(n, k, mode='same') * 15
        f0 = np.where(voiced, f0 * (1 + jitter_amt * n), 0)
    phase = np.cumsum(2 * np.pi * f0 / SR)
    y = np.zeros_like(t)
    # envelope de amplitude por segmento vozeado (fade 40ms nas bordas)
    env = np.zeros_like(t)
    idx = np.where(voiced)[0]
    if len(idx):
        breaks = np.where(np.diff(idx) > 1)[0]
        starts = [idx[0]] + [idx[b + 1] for b in breaks]
        ends = [idx[b] for b in breaks] + [idx[-1]]
        fade = int(0.04 * SR)
        for s, e in zip(starts, ends):
            seg = np.ones(e - s + 1)
            fl = min(fade, len(seg) // 2)
            if fl > 0:
                seg[:fl] *= np.linspace(0, 1, fl); seg[-fl:] *= np.linspace(1, 0, fl)
            env[s:e + 1] = seg
    if shimmer_amt > 0:
        n = rng.normal(0, 1, len(t)); k = np.ones(300) / 300
        env = env * (1 + shimmer_amt * np.convolve(n, k, mode='same') * 17)
    for harm in range(1, 45):
        # formantes podem variar no tempo (teste 5): calcula ganho por amostra via f0 medio
        if callable(formants):
            gains = np.zeros_like(t)
            for F, B in [(700, 900)]:  # placeholder substituido abaixo
                pass
            # ganho espectral variavel: soma gaussianas com centros variaveis
            centers = formants(t)  # dict F1,F2,F3 arrays
            fk = harm * np.maximum(f0, 1)
            g = np.zeros_like(t)
            for key, B in [('F1', 130), ('F2', 170), ('F3', 280)]:
                g += np.exp(-0.5 * ((fk - centers[key]) / B) ** 2)
            y += (g / harm) * np.sin(harm * phase)
        else:
            fk = harm * 150
            g = sum(np.exp(-0.5 * ((fk - F) / B) ** 2) for F, B in formants)
            y += (g / harm) * np.sin(harm * phase)
    y = y * env * amp
    if noise_amt > 0:
        y = y + rng.normal(0, noise_amt, len(t)) * env
    return y

def add_noise_burst(y, a, b, amp=0.25, seed=7, hp=False):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, amp, len(t))
    if hp:  # fricativa: passa-altas simples
        n = np.diff(np.concatenate([[0], n])) * 1.8
    m = (t >= a) & (t < b)
    fade = np.minimum(1, (t - a) / 0.02) * np.minimum(1, (b - t) / 0.02)
    y = y.copy(); y[m] += n[m] * np.clip(fade[m], 0, 1)
    return y

def finish(y, seed=3):
    rng = np.random.default_rng(seed)
    y = y + rng.normal(0, 0.002, len(t))  # ruido de fundo igual p/ todos
    peak = np.max(np.abs(y))
    if peak > 0: y = 0.7 * y / peak
    return y

def save_wav(y, path):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(struct.pack('<%dh' % len(y), *(np.clip(y, -1, 1) * 32767).astype(np.int16)))

TESTS = []
# 1: /a/ grave estavel (masculina) + silencio + ruido
f0 = np.zeros_like(t); m = (t >= 0.3) & (t < 2.2); f0[m] = 105 + 8 * (t[m] - 0.3) / 1.9 + 1.5 * np.sin(2*np.pi*5*t[m])
m2 = (t >= 2.5) & (t < 2.9); f0[m2] = 110
y = add_noise_burst(vowel(f0, [(730,120),(1090,150),(2440,250)]), 2.2, 2.5)
TESTS.append(dict(id=1, name='Teste 1 — vogal /a/ grave estável', desc='F0 ~105–113 Hz · silêncio 0–0,3 s · ruído 2,2–2,5 s',
                  y=finish(y), fseg=(0.5, 2.0), pitch_ylim=(70, 150),
                  spans=[(0,0.3,'silêncio'),(0.3,2.2,'/a/ grave'),(2.2,2.5,'ruído'),(2.5,2.9,'/a/')]))
# 2: /i/ aguda subindo (feminina)
f0 = np.zeros_like(t); m = (t >= 0.25) & (t < 2.75); f0[m] = 210 + 55 * (t[m] - 0.25) / 2.5 + 4 * np.sin(2*np.pi*5.5*t[m])
y = vowel(f0, [(270,80),(2290,220),(3010,300)])
TESTS.append(dict(id=2, name='Teste 2 — vogal /i/ aguda subindo', desc='F0 210→265 Hz · formantes /i/ (F1 baixo, F2 alto)',
                  y=finish(y), fseg=(0.6, 2.4), pitch_ylim=(180, 300),
                  spans=[(0,0.25,'silêncio'),(0.25,2.75,'/i/ subindo')]))
# 3: /u/ descendo com pausa no meio
f0 = np.zeros_like(t)
m = (t >= 0.3) & (t < 1.4); f0[m] = 185 - 25 * (t[m] - 0.3) / 1.1
m = (t >= 1.7) & (t < 2.8); f0[m] = 150 - 22 * (t[m] - 1.7) / 1.1
y = vowel(f0, [(300,90),(870,140),(2240,260)])
TESTS.append(dict(id=3, name='Teste 3 — vogal /u/ descendo, com pausa', desc='F0 185→128 Hz · pausa 1,4–1,7 s (pitch tem que quebrar)',
                  y=finish(y), fseg=(0.5, 1.3), pitch_ylim=(100, 210),
                  spans=[(0,0.3,'silêncio'),(0.3,1.4,'/u/'),(1.4,1.7,'pausa'),(1.7,2.8,'/u/')]))
# 4: /a/ rouca: jitter+shimmer+ruido (HNR baixo)
f0 = np.zeros_like(t); m = (t >= 0.3) & (t < 2.7); f0[m] = 140 + 3 * np.sin(2*np.pi*4*t[m])
y = vowel(f0, [(730,140),(1090,180),(2440,300)], jitter_amt=0.012, shimmer_amt=0.05, noise_amt=0.10, seed=11)
TESTS.append(dict(id=4, name='Teste 4 — vogal /a/ rouca (irregular)', desc='F0 ~140 Hz com jitter/shimmer altos + ruído · HNR baixo esperado',
                  y=finish(y, seed=5), fseg=(0.6, 2.4), pitch_ylim=(110, 175),
                  spans=[(0,0.3,'silêncio'),(0.3,2.7,'/a/ rouca')]))
# 5: silabas a-i-u com fricativa entre elas, intensidade variando
f0 = np.zeros_like(t)
for a, b, base in [(0.25,0.85,175),(1.15,1.75,195),(2.05,2.75,165)]:
    m = (t >= a) & (t < b); f0[m] = base + 18 * np.sin(np.pi * (t[m]-a)/(b-a))
def formants_t(tt):
    F1 = np.where(tt < 1.0, 730, np.where(tt < 1.9, 270, 300)).astype(float)
    F2 = np.where(tt < 1.0, 1090, np.where(tt < 1.9, 2290, 870)).astype(float)
    F3 = np.where(tt < 1.0, 2440, np.where(tt < 1.9, 3010, 2240)).astype(float)
    return {'F1': F1, 'F2': F2, 'F3': F3}
y = vowel(f0, formants_t)
y = add_noise_burst(y, 0.9, 1.1, amp=0.16, seed=21, hp=True)
y = add_noise_burst(y, 1.8, 2.0, amp=0.16, seed=22, hp=True)
TESTS.append(dict(id=5, name='Teste 5 — sílabas /a/–/i/–/u/ com fricativa', desc='formantes mudam por sílaba · ruído /s/ entre elas · F0 165–213 Hz',
                  y=finish(y, seed=6), fseg=(0.35, 0.75), pitch_ylim=(140, 235),
                  spans=[(0.25,0.85,'/a/'),(0.9,1.1,'/s/'),(1.15,1.75,'/i/'),(1.8,2.0,'/s/'),(2.05,2.75,'/u/')]))

# ---------- Vox analyze_audio (extraido do server.py local corrigido) ----------
src = open(os.path.join(ROOT, 'backend/server.py')).read()
tree = ast.parse(src)
fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'analyze_audio'][0]
ns = {'__file__': os.path.join(ROOT, 'backend/server.py'), 'base64': base64, 'os': os,
      'np': np, 'parselmouth': parselmouth, 'call': call}
exec(compile(ast.Module([fn], []), 'server.py', 'exec'), ns)
analyze_audio = ns['analyze_audio']

# ---------- Praat real ----------
def run_praat(wav_name, fseg):
    a, b = fseg
    script = f'''
sound = Read from file: "{wav_name}"
selectObject: sound
pitch = To Pitch: 0, 75, 500
f0mean = Get mean: 0, 0, "Hertz"
f0std = Get standard deviation: 0, 0, "Hertz"
f0min = Get minimum: 0, 0, "Hertz", "Parabolic"
f0max = Get maximum: 0, 0, "Hertz", "Parabolic"
f0median = Get quantile: 0, 0, 0.5, "Hertz"
selectObject: sound
intensity = To Intensity: 100, 0, "yes"
intmean = Get mean: 0, 0, "energy"
intmin = Get minimum: 0, 0, "Parabolic"
intmax = Get maximum: 0, 0, "Parabolic"
selectObject: sound
formant = To Formant (burg): 0, 5, 5500, 0.025, 50
f1 = Get mean: 1, {a}, {b}, "Hertz"
f2 = Get mean: 2, {a}, {b}, "Hertz"
f3 = Get mean: 3, {a}, {b}, "Hertz"
selectObject: sound, pitch
pulses = To PointProcess (cc)
jitter = Get jitter (local): 0, 0, 0.0001, 0.02, 1.3
selectObject: sound, pulses
shimmer = Get shimmer (local): 0, 0, 0.0001, 0.02, 1.3, 1.6
selectObject: sound
harm = To Harmonicity (cc): 0.01, 75, 0.1, 1.0
hnr = Get mean: 0, 0
writeFileLine: "praat-metrics.txt", "f0_mean=", fixed$(f0mean,2)
appendFileLine: "praat-metrics.txt", "f0_std=", fixed$(f0std,2)
appendFileLine: "praat-metrics.txt", "f0_min=", fixed$(f0min,2)
appendFileLine: "praat-metrics.txt", "f0_max=", fixed$(f0max,2)
appendFileLine: "praat-metrics.txt", "f0_median=", fixed$(f0median,2)
appendFileLine: "praat-metrics.txt", "jitter_pct=", fixed$(jitter*100,3)
appendFileLine: "praat-metrics.txt", "shimmer_pct=", fixed$(shimmer*100,3)
appendFileLine: "praat-metrics.txt", "hnr=", fixed$(hnr,2)
appendFileLine: "praat-metrics.txt", "intensity_mean=", fixed$(intmean,2)
appendFileLine: "praat-metrics.txt", "intensity_min=", fixed$(intmin,2)
appendFileLine: "praat-metrics.txt", "intensity_max=", fixed$(intmax,2)
appendFileLine: "praat-metrics.txt", "f1=", fixed$(f1,1)
appendFileLine: "praat-metrics.txt", "f2=", fixed$(f2,1)
appendFileLine: "praat-metrics.txt", "f3=", fixed$(f3,1)
writeFileLine: "praat-timelines.csv", "t,pitch,intensity,f1,f2,f3"
for i from 0 to 300
  tt = i/100
  selectObject: pitch
  pv = Get value at time: tt, "Hertz", "Linear"
  selectObject: intensity
  iv = Get value at time: tt, "Cubic"
  selectObject: formant
  a1 = Get value at time: 1, tt, "Hertz", "Linear"
  a2 = Get value at time: 2, tt, "Hertz", "Linear"
  a3 = Get value at time: 3, tt, "Hertz", "Linear"
  appendFileLine: "praat-timelines.csv", fixed$(tt,2), ",", fixed$(pv,2), ",", fixed$(iv,2), ",", fixed$(a1,1), ",", fixed$(a2,1), ",", fixed$(a3,1)
endfor
selectObject: sound
spec = To Spectrogram: 0.03, 5000, 0.002, 20, "Gaussian"
selectObject: spec
matrix = To Matrix
selectObject: matrix
Save as text file: "praat-spec-matrix.txt"
appendInfoLine: "export ok"
'''
    sp = os.path.join(OUT, 'tmp-praat.praat')
    open(sp, 'w').write(script)
    r = subprocess.run([PRAAT, '--FULL-TRUST', '--run', sp], cwd=OUT, capture_output=True, text=True, timeout=300)
    if 'export ok' not in r.stdout:
        raise RuntimeError(f'Praat falhou {wav_name}: {r.stdout} {r.stderr}')
    metrics = {}
    for line in open(os.path.join(OUT, 'praat-metrics.txt')):
        k, v = line.strip().split('=')
        metrics[k] = float(v) if v != '--undefined--' else float('nan')
    rows = list(csv.DictReader(open(os.path.join(OUT, 'praat-timelines.csv'))))
    def col(name):
        return np.array([float(r[name]) if r[name] != '--undefined--' else np.nan for r in rows])
    tl = {k: col(k) for k in ('t', 'pitch', 'intensity', 'f1', 'f2', 'f3')}
    txt = open(os.path.join(OUT, 'praat-spec-matrix.txt')).read()
    ny = int(re.search(r'\bny = (\d+)', txt).group(1)); nx = int(re.search(r'\bnx = (\d+)', txt).group(1))
    vals = np.array(re.findall(r'z \[\d+\] \[\d+\] = ([-\d.e+]+)', txt), dtype=float)
    spec = vals.reshape(ny, nx)
    db = 10 * np.log10(spec + 1e-12)
    rp, cp = 4, 4; pr, pc = ny // rp * rp, nx // cp * cp
    pooled = db[:pr, :pc].reshape(pr // rp, rp, pc // cp, cp).max(axis=(1, 3))
    grid = np.clip((pooled - (pooled.max() - 70)) / 70, 0, 1)
    os.remove(os.path.join(OUT, 'praat-spec-matrix.txt'))
    return metrics, tl, grid

TEAL, DARK = '#0E5A4C', '#263238'
def fmt(v, dec=2):
    if v is None or (isinstance(v, float) and np.isnan(v)): return '—'
    return f'{v:.{dec}f}'.replace('.', ',')

all_rows = []
summary_data = []

for test in TESTS:
    wav = f"teste{test['id']}.wav"
    save_wav(test['y'], os.path.join(OUT, wav))
    vox = analyze_audio(os.path.join(OUT, wav))
    praat_m, ptl, praat_grid = run_praat(wav, test['fseg'])
    json.dump({k: v for k, v in vox.items() if k != 'spectrogram'},
              open(os.path.join(OUT, f"teste{test['id']}-vox.json"), 'w'), indent=1)
    json.dump(praat_m, open(os.path.join(OUT, f"teste{test['id']}-praat.json"), 'w'), indent=1)

    a, b = test['fseg']
    vft = vox['formants_timeline']
    def vox_fmean(key):
        tt = np.array(vft['time']); yy = np.array(vft[key], float)
        sel = (tt >= a) & (tt <= b) & ~np.isnan(yy)
        return float(np.mean(yy[sel])) if sel.any() else float('nan')
    praat_phonation = float(np.sum(~np.isnan(ptl['pitch'])) * 0.01)
    rows_t = [
        ('F0 médio (Hz)', vox['f0_mean_hz'], praat_m['f0_mean'], 2),
        ('F0 desvio-padrão (Hz)', vox['f0_std_hz'], praat_m['f0_std'], 2),
        ('F0 mínimo (Hz)', vox['f0_min_hz'], praat_m['f0_min'], 2),
        ('F0 mediana (Hz)', vox['f0_median_hz'], praat_m['f0_median'], 2),
        ('F0 máximo (Hz)', vox['f0_max_hz'], praat_m['f0_max'], 2),
        ('Jitter local (%)', vox['jitter_local_pct'], praat_m['jitter_pct'], 3),
        ('Shimmer local (%)', vox['shimmer_local_pct'], praat_m['shimmer_pct'], 3),
        ('HNR (dB)', vox['hnr_db'], praat_m['hnr'], 2),
        ('Intensidade média (dB)', vox['intensity_db'], praat_m['intensity_mean'], 2),
        ('Intensidade mínima (dB)', min(vox['intensity_timeline']['db']), praat_m['intensity_min'], 2),
        ('Intensidade máxima (dB)', max(vox['intensity_timeline']['db']), praat_m['intensity_max'], 2),
        (f'F1 médio {fmt(a,1)}–{fmt(b,1)} s (Hz)', vox_fmean('f1'), praat_m['f1'], 0),
        (f'F2 médio {fmt(a,1)}–{fmt(b,1)} s (Hz)', vox_fmean('f2'), praat_m['f2'], 0),
        (f'F3 médio {fmt(a,1)}–{fmt(b,1)} s (Hz)', vox_fmean('f3'), praat_m['f3'], 0),
        ('Tempo de fonação (s)', vox['phonation_time_sec'], praat_phonation, 2),
        ('Duração (s)', vox['duration_sec'], 3.00, 2),
    ]
    for label, v, p, dec in rows_t:
        all_rows.append([test['id'], test['name'], label, v, p, (v - p) if v is not None and not np.isnan(p) else ''])
    summary_data.append((test, vox, praat_m, rows_t))

    # ---- imagem lado a lado ----
    band = vox['spectrogram']['bands']['estreita']
    vox_grid = np.frombuffer(base64.b64decode(band['values_b64']), dtype=np.uint8).reshape(band['rows'], band['cols']) / 255.0
    fig = plt.figure(figsize=(16, 22.5))
    gs = GridSpec(6, 2, height_ratios=[1.0, 2.1, 1.15, 1.0, 1.35, 3.4], hspace=0.55, wspace=0.13,
                  left=0.055, right=0.985, top=0.925, bottom=0.02)
    fig.suptitle(f"{test['name']} — Vox Voice Lab × Praat real 7.0.03\n{test['desc']}\n"
                 'mesmo áudio sintético (sem paciente) · esquerda: seu sistema (correção local, NÃO deployada) · direita: Praat oficial · escalas idênticas',
                 fontsize=15, fontweight='bold')
    def style(ax, title, color):
        ax.set_xlim(0, 3); ax.grid(alpha=0.18)
        ax.set_title(title, loc='left', fontsize=11.5, color=color, fontweight='bold')
        for s in ('top', 'right'): ax.spines[s].set_visible(False)
    env = vox['wave_envelope']; x = np.linspace(0, 3, len(env['min']))
    for j, (name, color) in enumerate([('VOX VOICE LAB — forma de onda', TEAL), ('PRAAT — forma de onda', DARK)]):
        ax = fig.add_subplot(gs[0, j])
        ax.fill_between(x, env['min'], env['max'], color=color, lw=0.4)
        ax.set_ylim(-1.1, 1.1); ax.set_ylabel('Amplitude\n(normalizada)'); style(ax, name, color)
        for (sa, sb, lab) in test['spans']:
            ax.axvspan(sa, sb, color='orange', alpha=0.07)
            ax.text((sa + sb) / 2, 0.92, lab, ha='center', fontsize=8.5, color='#555')
    vpt = vox['pitch_timeline']
    for j, (name, color, grid) in enumerate([
            ('VOX — espectrograma 30 ms + F1/F2/F3 + pitch', TEAL, vox_grid),
            ('PRAAT — espectrograma 30 ms + F1/F2/F3 + pitch', DARK, praat_grid)]):
        ax = fig.add_subplot(gs[1, j])
        ax.imshow(grid, extent=[0, 3, 0, 5000], aspect='auto', cmap='gray_r', origin='lower', vmin=0, vmax=1, interpolation='nearest')
        if j == 0:
            for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
                ax.plot(vft['time'], vft[key], '.', ms=2.5, color=c, label=key.upper())
            tt = np.array(vpt['time']); f = np.array(vpt['freq'], float)
            f = np.where(np.diff(tt, prepend=tt[0]) > 0.03, np.nan, f)
            ax.plot(tt, 75 + (f - 75) / 425 * 5000, color='#1565C0', lw=1.6, label='Pitch')
        else:
            for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
                ax.plot(ptl['t'], ptl[key], '.', ms=2.5, color=c, label=key.upper())
            ax.plot(ptl['t'], 75 + (ptl['pitch'] - 75) / 425 * 5000, color='#1565C0', lw=1.6, label='Pitch')
        ax.set_ylim(0, 5000); ax.set_ylabel('Hz'); ax.legend(loc='upper right', fontsize=8, ncol=4, framealpha=0.85); style(ax, name, color)
    for j, (name, color) in enumerate([('VOX — pitch F0', TEAL), ('PRAAT — pitch F0', DARK)]):
        ax = fig.add_subplot(gs[2, j])
        if j == 0:
            tt = np.array(vpt['time']); f = np.array(vpt['freq'], float)
            f[np.diff(tt, prepend=tt[0]) > 0.03] = np.nan
            ax.plot(tt, f, color='#1565C0', lw=1.8)
        else:
            ax.plot(ptl['t'], ptl['pitch'], color='#1565C0', lw=1.8)
        ax.set_ylim(*test['pitch_ylim']); ax.set_ylabel('F0 (Hz)\nescala ampliada'); style(ax, name, color)
    vit = vox['intensity_timeline']
    for j, (name, color) in enumerate([('VOX — intensidade', TEAL), ('PRAAT — intensidade', DARK)]):
        ax = fig.add_subplot(gs[3, j])
        ax.plot(vit['time'], vit['db'], color='#AD1457', lw=1.6) if j == 0 else ax.plot(ptl['t'], ptl['intensity'], color='#AD1457', lw=1.6)
        ax.set_ylim(30, 100); ax.set_ylabel('dB'); style(ax, name, color)
    for j, (name, color) in enumerate([('VOX — formantes F1/F2/F3 (pontinhos no ruído/silêncio = igual Praat)', TEAL),
                                       ('PRAAT — formantes F1/F2/F3', DARK)]):
        ax = fig.add_subplot(gs[4, j])
        if j == 0:
            for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
                ax.plot(vft['time'], vft[key], '.', ms=3, color=c, label=key.upper())
        else:
            for key, c in [('f1', '#E64A19'), ('f2', '#2E7D32'), ('f3', '#7B1FA2')]:
                ax.plot(ptl['t'], ptl[key], '.', ms=3, color=c, label=key.upper())
        ax.set_ylim(0, 3800); ax.set_ylabel('Hz'); ax.set_xlabel('Tempo (s)'); ax.legend(loc='upper right', fontsize=9, ncol=3); style(ax, name, color)
    ax = fig.add_subplot(gs[5, :]); ax.axis('off')
    ax.set_title('NÚMEROS — mesmo áudio, mesmos parâmetros (pitch 75–500 Hz · formantes até 5500 Hz · espectrograma 0–5000 Hz)',
                 loc='left', fontsize=12.5, fontweight='bold', color='#111')
    cell_text = []
    for label, v, p, dec in rows_t:
        mark = '✓ igual' if round(v, dec) == round(p, dec) else f'Δ {fmt(v - p, dec)}'
        cell_text.append([label, fmt(v, dec), fmt(p, dec), mark])
    table = ax.table(cellText=cell_text, colLabels=['Medida', 'VOX VOICE LAB (seu sistema)', 'PRAAT real 7.0.03', 'Diferença'],
                     bbox=[0, 0.14, 1, 0.84], cellLoc='center', colWidths=[0.34, 0.24, 0.24, 0.18])
    table.auto_set_font_size(False); table.set_fontsize(12.5); table.scale(1, 1.35)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor('#B0BEC5')
        if r == 0:
            cell.set_facecolor('#0E5A4C' if c == 1 else '#263238' if c == 2 else '#37474F')
            cell.set_text_props(color='white', fontweight='bold')
        elif r % 2 == 0:
            cell.set_facecolor('#ECEFF1')
    ax.text(0, 0.10, 'Leitura: compare as curvas dos dois lados — forma de onda, espectrograma, pitch (quebrando no silêncio/pausa/ruído), '
            'intensidade e formantes (com os pontinhos espalhados no silêncio/ruído, padronizado com o Praat). '
            'Diferenças pequenas de HNR/intensidade mínima = versão do Praat dentro do parselmouth e amostragem da linha do tempo.',
            transform=ax.transAxes, fontsize=11, va='top', wrap=True,
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#FFF8E1', edgecolor='#E5B95C'))
    out = os.path.join(OUT, f"teste{test['id']}-vox-vs-praat.png")
    fig.savefig(out, dpi=130); plt.close(fig)
    print('saved', out)
    for label, v, p, dec in rows_t:
        print(f"  T{test['id']} {label}: vox={fmt(v,dec)} praat={fmt(p,dec)} diff={fmt(v-p,dec)}")

# ---------- resumo 5 testes ----------
with open(os.path.join(OUT, 'resultados-5-testes.csv'), 'w', newline='') as fh:
    w = csv.writer(fh); w.writerow(['teste', 'nome', 'medida', 'vox', 'praat', 'diferenca_vox_menos_praat'])
    w.writerows(all_rows)

fig = plt.figure(figsize=(16, 19))
gs = GridSpec(6, 1, height_ratios=[0.55, 1, 1, 1, 1, 1], hspace=0.5, left=0.04, right=0.99, top=0.94, bottom=0.02)
fig.suptitle('RESUMO — 5 testes Vox Voice Lab × Praat real 7.0.03 (mesmos áudios sintéticos, sem paciente)\n'
             'seu sistema = correção local ainda NÃO deployada · números-chave lado a lado',
             fontsize=15, fontweight='bold')
keys = [('F0 médio (Hz)', 2), ('Jitter local (%)', 3), ('Shimmer local (%)', 3), ('HNR (dB)', 2),
        ('Intensidade média (dB)', 2), ('Tempo de fonação (s)', 2)]
ax = fig.add_subplot(gs[0]); ax.axis('off')
ax.text(0.5, 0.55, 'Cada teste tem sua imagem completa lado a lado (onda · espectrograma · pitch · intensidade · formantes · tabela). '
        'Abaixo, só os números-chave dos 5 testes.', ha='center', va='center', fontsize=12,
        bbox=dict(boxstyle='round,pad=0.6', facecolor='#E0F2F1', edgecolor=TEAL))
for i, (test, vox, praat_m, rows_t) in enumerate(summary_data):
    ax = fig.add_subplot(gs[i + 1]); ax.axis('off')
    ax.set_title(f"{test['name']} — {test['desc']}", loc='left', fontsize=12.5, fontweight='bold', color=TEAL)
    d = {label: (v, p) for label, v, p, dec in rows_t}
    cells = []
    for label, dec in keys:
        v, p = d[label]
        cells.append([label, fmt(v, dec), fmt(p, dec), '✓ igual' if round(v, dec) == round(p, dec) else f'Δ {fmt(v-p, dec)}'])
    # formantes do trecho
    for label, v, p, dec in rows_t:
        if label.startswith('F1 médio') or label.startswith('F2 médio') or label.startswith('F3 médio'):
            cells.append([label, fmt(v, dec), fmt(p, dec), '✓ igual' if round(v, dec) == round(p, dec) else f'Δ {fmt(v-p, dec)}'])
    table = ax.table(cellText=cells, colLabels=['Medida', 'VOX (seu sistema)', 'PRAAT real', 'Diferença'],
                     bbox=[0, 0, 1, 0.92], cellLoc='center', colWidths=[0.4, 0.2, 0.2, 0.2])
    table.auto_set_font_size(False); table.set_fontsize(11.5); table.scale(1, 1.3)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor('#B0BEC5')
        if r == 0:
            cell.set_facecolor('#0E5A4C' if c == 1 else '#263238' if c == 2 else '#37474F')
            cell.set_text_props(color='white', fontweight='bold')
        elif r % 2 == 0:
            cell.set_facecolor('#ECEFF1')
out = os.path.join(OUT, 'resumo-5-testes-vox-vs-praat.png')
fig.savefig(out, dpi=130); plt.close(fig)
print('saved', out)
print('DONE')
