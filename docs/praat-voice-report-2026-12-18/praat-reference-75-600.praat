sound = Read from file: "../praat-comparison-2026-12-18/teste-vogal-sintetica.wav"
selectObject: sound
pitch = To Pitch: 0, 75, 600
f0mean = Get mean: 0, 0, "Hertz"
selectObject: sound, pitch
pulses = To PointProcess (cc)
jitter = Get jitter (local): 0, 0, 0.0001, 0.02, 1.3
selectObject: sound, pulses
shimmer = Get shimmer (local): 0, 0, 0.0001, 0.02, 1.3, 1.6
appendInfoLine: "f0_mean=", fixed$(f0mean,2)
appendInfoLine: "jitter_pct=", fixed$(jitter*100,3)
appendInfoLine: "shimmer_pct=", fixed$(shimmer*100,3)
