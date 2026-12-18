import numpy as np, wave, struct
sr=44100; dur=3.0; t=np.arange(int(sr*dur))/sr
# ground truth: silence .3, vowel .3-2.2 F0 130->160 vibrato, noise 2.2-2.5, vowel 2.5-2.9 F0 150
f0=np.zeros_like(t)
m1=(t>=0.3)&(t<2.2); f0[m1]=130+30*(t[m1]-0.3)/1.9+3*np.sin(2*np.pi*5*t[m1])
m2=(t>=2.5)&(t<2.9); f0[m2]=150
phase=np.cumsum(2*np.pi*f0/sr)
# harmonic source with formant envelope /a/ F1 730 F2 1090 F3 2440
y=np.zeros_like(t)
for k in range(1,40):
    fk=k*140
    env=sum(np.exp(-0.5*((fk-F)/B)**2) for F,B in [(730,120),(1090,150),(2440,250)])
    y+= (env/k)*np.sin(k*phase)
env=np.zeros_like(t); env[m1]=np.minimum(1,(t[m1]-0.3)/0.05)*np.minimum(1,(2.2-t[m1])/0.05)
env[m2]=np.minimum(1,(t[m2]-2.5)/0.03)*np.minimum(1,(2.9-t[m2])/0.03)
y*=env
rng=np.random.default_rng(42); noise=rng.normal(0,0.25,len(t)); nm=(t>=2.2)&(t<2.5); y[nm]+=noise[nm]*np.minimum(1,(t[nm]-2.2)/0.02)
y+=rng.normal(0,0.002,len(t))
y=0.7*y/np.max(np.abs(y))
with wave.open('docs/praat-comparison-2026-12-18/teste-vogal-sintetica.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(struct.pack('<%dh'%len(y),*(y*32767).astype(np.int16)))
print('wav ok',len(y))
