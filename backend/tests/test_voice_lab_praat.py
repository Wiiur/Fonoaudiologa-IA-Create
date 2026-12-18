"""Voice Lab x Praat real (2026-12-18): mesmo áudio sintético, mesmos números.

Referência: Praat 7.0.03 (praat_barren) rodando
docs/praat-comparison-2026-12-18/praat-reference.praat sobre
teste-vogal-sintetica.wav (vogal /a/ sintética, F0 130->160 Hz,
silêncio + ruído no meio). Métricas do Voice Lab bateram com o Praat;
os gráficos é que mentiam (espectrograma era ruído decorativo).
Este teste trava as correções gráficas/dados.
"""
import ast
import base64
import os
import struct
import wave

import numpy as np
import pytest

parselmouth = pytest.importorskip("parselmouth")
from parselmouth.praat import call  # noqa: E402

BACKEND = os.path.join(os.path.dirname(__file__), "..")


def _analyze():
    src = open(os.path.join(BACKEND, "server.py")).read()
    fn = [n for n in ast.parse(src).body
          if isinstance(n, ast.FunctionDef) and n.name == "analyze_audio"][0]
    ns = {"__file__": os.path.join(BACKEND, "server.py"), "base64": base64,
          "os": os, "np": np, "parselmouth": parselmouth, "call": call}
    exec(compile(ast.Module([fn], []), "server.py", "exec"), ns)
    return ns["analyze_audio"]


@pytest.fixture(scope="module")
def metrics(tmp_path_factory):
    sr, dur = 44100, 3.0
    t = np.arange(int(sr * dur)) / sr
    f0 = np.zeros_like(t)
    m1 = (t >= 0.3) & (t < 2.2)
    f0[m1] = 130 + 30 * (t[m1] - 0.3) / 1.9 + 3 * np.sin(2 * np.pi * 5 * t[m1])
    m2 = (t >= 2.5) & (t < 2.9)
    f0[m2] = 150
    phase = np.cumsum(2 * np.pi * f0 / sr)
    y = np.zeros_like(t)
    for k in range(1, 40):
        fk = k * 140
        env = sum(np.exp(-0.5 * ((fk - F) / B) ** 2)
                  for F, B in [(730, 120), (1090, 150), (2440, 250)])
        y += (env / k) * np.sin(k * phase)
    env = np.zeros_like(t)
    env[m1] = np.minimum(1, (t[m1] - 0.3) / 0.05) * np.minimum(1, (2.2 - t[m1]) / 0.05)
    env[m2] = np.minimum(1, (t[m2] - 2.5) / 0.03) * np.minimum(1, (2.9 - t[m2]) / 0.03)
    y *= env
    rng = np.random.default_rng(42)
    nm = (t >= 2.2) & (t < 2.5)
    y[nm] += rng.normal(0, 0.25, len(t))[nm]
    y += rng.normal(0, 0.002, len(t))
    y = 0.7 * y / np.max(np.abs(y))
    path = tmp_path_factory.mktemp("praat") / "teste.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(struct.pack("<%dh" % len(y), *(y * 32767).astype(np.int16)))
    return _analyze()(str(path))


def test_metrics_match_real_praat(metrics):
    # Praat 7.0.03: f0 145.79±8.30, jitter 0.242, shimmer 0.844,
    # intensidade 77.74, HNR 24.72 (parselmouth embarca Praat mais antigo)
    assert metrics["f0_mean_hz"] == pytest.approx(145.79, abs=0.5)
    assert metrics["f0_std_hz"] == pytest.approx(8.30, abs=0.5)
    assert metrics["jitter_local_pct"] == pytest.approx(0.242, abs=0.1)
    assert metrics["shimmer_local_pct"] == pytest.approx(0.844, abs=0.1)
    assert metrics["intensity_db"] == pytest.approx(77.74, abs=0.5)
    assert metrics["hnr_db"] == pytest.approx(24.72, abs=0.5)


def test_phonation_time_and_f0_range(metrics):
    assert metrics["phonation_time_sec"] > 2.0  # antes: sempre 0.0
    assert 120 < metrics["f0_min_hz"] < 135
    assert 155 < metrics["f0_max_hz"] < 165


def test_wave_envelope_preserves_peaks(metrics):
    env = metrics["wave_envelope"]
    assert len(env["min"]) == len(env["max"]) == 1000
    assert max(env["max"]) == pytest.approx(1.0, abs=0.01)  # pico real
    assert min(env["min"]) == pytest.approx(-1.0, abs=0.1)


def test_real_spectrogram_both_bands(metrics):
    bands = metrics["spectrogram"]["bands"]
    assert set(bands) == {"estreita", "larga"}
    for band in bands.values():
        raw = base64.b64decode(band["values_b64"])
        assert len(raw) == band["rows"] * band["cols"]
        assert max(raw) == 255  # energia máxima presente
    # energia concentrada na vogal (meio), não no silêncio inicial
    b = bands["estreita"]
    grid = np.frombuffer(base64.b64decode(b["values_b64"]), dtype=np.uint8)
    grid = grid.reshape(b["rows"], b["cols"])
    assert grid[:, :20].mean() < grid[:, b["cols"] // 3:2 * b["cols"] // 3].mean()


def test_formant_dots_in_silence_and_noise_like_praat(metrics):
    # Padronização pedida 2026-12-18: no Praat os pontinhos de formante
    # aparecem também no silêncio/ruído (valores Burg espalhados).
    ft = metrics["formants_timeline"]
    assert len(ft["time"]) >= 290  # toda a duração (3 s a cada 0,01 s)
    for lo, hi in [(0.0, 0.3), (2.2, 2.5)]:  # silêncio inicial e ruído
        idx = [i for i, t in enumerate(ft["time"]) if lo <= t < hi]
        assert idx, f"sem amostras de formante em {lo}-{hi}s"
        dots = sum(1 for i in idx for k in ("f1", "f2", "f3") if ft[k][i] > 0)
        assert dots > 0, f"sem pontinhos de formante em {lo}-{hi}s"


def test_voice_report_params_75_600(metrics):
    # Correcao 2026-12-18: ceiling era 500; Voice Report = 75/600, step auto.
    ap = metrics["analysis_params"]
    assert ap["pitch_floor_hz"] == 75 and ap["pitch_ceiling_hz"] == 600
    assert ap["time_step_sec"] == 0.0
    assert ap["jitter"]["max_period_factor"] == 1.3
    assert ap["shimmer"]["max_amplitude_factor"] == 1.6
    assert ap["display"] == {"spectrogram_hz": [0, 5000], "pitch_hz": [50, 800],
                             "intensity_db": [50, 100]}
    # Praat 7.0.03 real a 75/600: f0 145.79, jitter 0.242, shimmer 0.844
    assert metrics["jitter_local_pct"] == pytest.approx(0.242, abs=0.05)
    assert metrics["shimmer_local_pct"] == pytest.approx(0.844, abs=0.05)
    # pitch timeline: so vozeado dentro de [floor, ceiling]
    assert all(75 <= f <= 600 for f in metrics["pitch_timeline"]["freq"])
