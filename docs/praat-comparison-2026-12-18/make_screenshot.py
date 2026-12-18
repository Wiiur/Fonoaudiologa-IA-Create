import json, base64
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
m=json.load(open('docs/praat-comparison-2026-12-18/voicelab-metrics.json'))
fig,axes=plt.subplots(3,1,figsize=(13,9),sharex=True)
fig.suptitle('Voice Lab x Praat real (7.0.03) — mesmo áudio sintético /a/ F0 130→160 Hz\n(dados fictícios de teste, sem paciente)',fontsize=12)
# wave envelope
env=m['wave_envelope']; x=np.linspace(0,3,len(env['min']))
axes[0].fill_between(x,env['min'],env['max'],color='#173F35',lw=0.5)
axes[0].set_ylabel('Amplitude'); axes[0].set_title('Forma de onda — envelope min/max real (picos preservados)',loc='left',fontsize=10)
# before: fake noise
rng=np.random.default_rng(1)
axes[1].imshow(rng.random((90,470)),extent=[0,3,0,5000],aspect='auto',cmap='Greys',alpha=0.35,origin='lower')
pt=m['pitch_timeline']; axes[1].plot(pt['time'],[75+(f-75)/425*5000 for f in pt['freq']],color='#2E5E8C',lw=1.5)
axes[1].set_ylabel('Hz'); axes[1].set_title('ANTES: espectrograma era ruído decorativo (feTurbulence) + pitch atravessava o silêncio',loc='left',fontsize=10,color='#B3261E')
# after real
b=m['spectrogram']['bands']['estreita']
grid=np.frombuffer(base64.b64decode(b['values_b64']),dtype=np.uint8).reshape(b['rows'],b['cols'])
axes[2].imshow(grid,extent=[0,3,0,5000],aspect='auto',cmap='gray_r',origin='lower',vmin=0,vmax=255)
ft=m['formants_timeline']
for key,color in [('f1','#C7512F'),('f2','#2E7D32'),('f3','#6A1B9A')]:
    axes[2].plot(ft['time'],ft[key],'.',ms=2,color=color,label=key.upper())
# pitch segments broken
seg_t,seg_f,prev=[],[],None
for t,f in zip(pt['time'],pt['freq']):
    if prev is not None and t-prev>0.03:
        axes[2].plot(seg_t,[75+(v-75)/425*5000 for v in seg_f],color='#2E5E8C',lw=1.5); seg_t,seg_f=[],[]
    seg_t.append(t); seg_f.append(f); prev=t
axes[2].plot(seg_t,[75+(v-75)/425*5000 for v in seg_f],color='#2E5E8C',lw=1.5,label='Pitch 75-500Hz')
axes[2].legend(loc='upper right',fontsize=8,ncol=4)
axes[2].set_ylabel('Hz'); axes[2].set_xlabel('Tempo (s)')
axes[2].set_title('DEPOIS: espectrograma real do Praat (harmônicos + formantes F1/F2/F3, pitch quebra no silêncio/ruído)',loc='left',fontsize=10,color='#1B5E20')
plt.tight_layout()
plt.savefig('docs/praat-comparison-2026-12-18/antes-depois-praat.png',dpi=110)
print('png ok')
