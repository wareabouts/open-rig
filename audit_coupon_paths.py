"""Rasterize the actual first-layer extrusion paths and decode their underside."""
import argparse
import re,json
from pathlib import Path
import cv2,numpy as np
parser=argparse.ArgumentParser()
parser.add_argument('--kind',choices=['coupon','cube'],default='coupon')
parser.add_argument('--start-id',type=int,default=1)
args=parser.parse_args()
kind=args.kind
start_id=args.start_id
root=Path('output/cube-tags')/(('p1s' if kind=='coupon' else 'p1s-cube') + (f'-ids-{start_id}' if start_id!=1 else ''))
code=(root/f'{kind}-P1S-MANUAL.gcode').read_text()
x=y=z=0.;layer=0;white=False;width=.42;segments=[];black_segments=[]
for line in code.splitlines():
 if line=='; CHANGE_LAYER':layer+=1
 if line==';VT1 H-1':white=True
 if line.startswith('; LINE_WIDTH:'):width=float(line.split(':')[1])
 if not re.match(r'^G[0123]\s',line):continue
 vals={k:float(v) for k,v in re.findall(r'([XYZEF])(-?\d*\.?\d+)',line.split(';')[0])}
 nx,ny,nz=vals.get('X',x),vals.get('Y',y),vals.get('Z',z)
 if layer==1 and abs(nz-.2)<.001 and vals.get('E',0)>0 and ('X'in vals or 'Y'in vals):
  seg=((x,y),(nx,ny),width,white);segments.append(seg)
  if not white:black_segments.append(seg)
 x,y,z=nx,ny,nz
# 30 px/mm, top-down bed view. Positive bed Y goes up.
image=np.full((7680,7680),255,np.uint8)
def pt(p):return (round(p[0]*30),round((256-p[1])*30))
for a,b,w,white in segments:cv2.line(image,pt(a),pt(b),255 if white else 0,max(1,round(w*30)),cv2.LINE_AA)
image=np.fliplr(image).copy()
cv2.imwrite(str(root/'first-layer-underside.png'),image)
det=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
corners,ids,_=det.detectMarkers(image)
assert ids is not None and sorted(ids.flatten().tolist())==list(range(start_id,start_id+(2 if kind=='coupon' else 6))),f'First-layer marker decoding failed: {ids}'
print('Actual sliced first-layer paths decode underside IDs',ids.flatten().tolist())
print('Black extrusion segments',len(black_segments),'white',len(segments)-len(black_segments))
audit=json.loads((root/'print-audit.json').read_text());audit['first_layer_raster_decoded_ids']=sorted(ids.flatten().tolist());audit['black_segments']=len(black_segments);audit['white_segments']=len(segments)-len(black_segments)
(root/'print-audit.json').write_text(json.dumps(audit,indent=2))
