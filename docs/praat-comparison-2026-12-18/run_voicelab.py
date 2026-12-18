import ast, json, os, sys
import numpy as np, parselmouth
from parselmouth.praat import call
src=open('backend/server.py').read(); tree=ast.parse(src)
fn=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='analyze_audio'][0]
ns={'__file__':'backend/server.py','base64':__import__('base64'),'os':os,'np':np,'parselmouth':parselmouth,'call':call}
exec(compile(ast.Module([fn],[]),'server.py','exec'),ns)
m=ns['analyze_audio']('docs/praat-comparison-2026-12-18/teste-vogal-sintetica.wav')
json.dump(m,open('docs/praat-comparison-2026-12-18/voicelab-metrics.json','w'),indent=1)
for k in ['duration_sec','phonation_time_sec','f0_mean_hz','f0_std_hz','jitter_local_pct','shimmer_local_pct','hnr_db','intensity_db']:
    print(k,m[k])
for name in ['pitch_timeline','intensity_timeline','formants_timeline']:
    tl=m[name]; print(name,'points',len(tl['time']),'t range',tl['time'][:2],tl['time'][-2:] if tl['time'] else [])
print('wave points',len(m['wave_timeline']),'max',max(map(abs,m['wave_timeline'])))
# pitch gap check: largest time jump in pitch timeline
ts=m['pitch_timeline']['time']; jumps=[(round(ts[i+1]-ts[i],3),ts[i],ts[i+1]) for i in range(len(ts)-1)]
print('max pitch time jump (frontend connects across it):',max(jumps))
print('intensity min/max in timeline',min(m['intensity_timeline']['db']),max(m['intensity_timeline']['db']))
