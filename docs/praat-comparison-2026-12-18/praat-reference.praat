sound = Read from file: "teste-vogal-sintetica.wav"
selectObject: sound
pitch = To Pitch: 0, 75, 500
f0mean = Get mean: 0, 0, "Hertz"
f0std = Get standard deviation: 0, 0, "Hertz"
f0min = Get minimum: 0, 0, "Hertz", "Parabolic"
f0max = Get maximum: 0, 0, "Hertz", "Parabolic"
selectObject: sound
intensity = To Intensity: 100, 0, "yes"
intmean = Get mean: 0, 0, "energy"
intmin = Get minimum: 0, 0, "Parabolic"
intmax = Get maximum: 0, 0, "Parabolic"
selectObject: sound
formant = To Formant (burg): 0, 5, 5500, 0.025, 50
f1 = Get mean: 1, 0.4, 2.1, "Hertz"
f2 = Get mean: 2, 0.4, 2.1, "Hertz"
f3 = Get mean: 3, 0.4, 2.1, "Hertz"
selectObject: sound, pitch
pulses = To PointProcess (cc)
jitter = Get jitter (local): 0, 0, 0.0001, 0.02, 1.3
selectObject: sound, pulses
shimmer = Get shimmer (local): 0, 0, 0.0001, 0.02, 1.3, 1.6
selectObject: sound
harm = To Harmonicity (cc): 0.01, 75, 0.1, 1.0
hnr = Get mean: 0, 0
selectObject: sound
spec = To Spectrogram: 0.03, 5000, 0.002, 20, "Gaussian"
appendInfoLine: "f0_mean=", fixed$(f0mean,2)
appendInfoLine: "f0_std=", fixed$(f0std,2)
appendInfoLine: "f0_min=", fixed$(f0min,2)
appendInfoLine: "f0_max=", fixed$(f0max,2)
appendInfoLine: "intensity_mean=", fixed$(intmean,2)
appendInfoLine: "intensity_min=", fixed$(intmin,2)
appendInfoLine: "intensity_max=", fixed$(intmax,2)
appendInfoLine: "f1_0.4-2.1=", fixed$(f1,1)
appendInfoLine: "f2_0.4-2.1=", fixed$(f2,1)
appendInfoLine: "f3_0.4-2.1=", fixed$(f3,1)
appendInfoLine: "jitter_pct=", fixed$(jitter*100,3)
appendInfoLine: "shimmer_pct=", fixed$(shimmer*100,3)
appendInfoLine: "hnr=", fixed$(hnr,2)
# timelines every 0.1s
for i from 0 to 30
  tt = i/10
  selectObject: pitch
  pv = Get value at time: tt, "Hertz", "Linear"
  selectObject: intensity
  iv = Get value at time: tt, "Cubic"
  selectObject: formant
  a1 = Get value at time: 1, tt, "Hertz", "Linear"
  a2 = Get value at time: 2, tt, "Hertz", "Linear"
  a3 = Get value at time: 3, tt, "Hertz", "Linear"
  appendInfoLine: "t=", fixed$(tt,1), " pitch=", fixed$(pv,1), " int=", fixed$(iv,1), " F1=", fixed$(a1,0), " F2=", fixed$(a2,0), " F3=", fixed$(a3,0)
endfor
