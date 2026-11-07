import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
rows=json.loads(Path('runs/cube-pan-comparison.json').read_text())
fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
for view,rr,color in [('Original view',rows[:3],'#777777'),('Two-face view',rows[3:],'#257bad')]:
 for direction,marker in [(1,'^'),(-1,'v')]:
  chosen=[r for r in rr if np.sign(r['encoder_delta'])==direction]
  axes[0].scatter([(r['start_encoder']+r['end_encoder'])/2 for r in chosen],[r['camera_encoder_ratio'] for r in chosen],marker=marker,color=color,label=view+(' increasing' if direction>0 else ' decreasing'))
axes[0].axhline(1,color='black',lw=.8,ls='--');axes[0].set(xlabel='Midpoint pan encoder angle (degrees)',ylabel='Camera rotation / encoder change',title='Local pan scale across direction and viewpoint');axes[0].legend(fontsize=8)
axes[1].scatter([abs(r['encoder_delta']) for r in rows],[r['camera_delta'] for r in rows],label='Encoder',color='#b75d26')
axes[1].scatter([abs(r['attitude_delta']) for r in rows],[r['camera_delta'] for r in rows],label='Gimbal attitude',color='#257bad')
axes[1].plot([2.5,4.1],[2.5,4.1],'k--',lw=.8);axes[1].set(xlabel='Gimbal-reported angle change (degrees)',ylabel='Camera rotation (degrees)',title='Settled endpoint comparison');axes[1].legend()
fig.savefig('runs/cube-pan-comparison.png',dpi=160)
