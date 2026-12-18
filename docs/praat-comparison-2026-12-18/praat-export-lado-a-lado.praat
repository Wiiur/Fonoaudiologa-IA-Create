# Exporta dados densos do Praat real p/ comparacao lado a lado (mesmo audio)
sound = Read from file: "teste-vogal-sintetica.wav"
selectObject: sound
pitch = To Pitch: 0, 75, 500
selectObject: sound
intensity = To Intensity: 100, 0, "yes"
selectObject: sound
formant = To Formant (burg): 0, 5, 5500, 0.025, 50
selectObject: pitch
f0median = Get quantile: 0, 0, 0.5, "Hertz"
nframes = Get number of frames
appendInfoLine: "f0_median=", fixed$(f0median,2)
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
