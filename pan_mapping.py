"""Local empirical physical-angle coordinate. Never extrapolates or changes BLE units."""
import bisect,json,math
from pathlib import Path
MAP_PATH=Path(__file__).parent/'runs/vision/pan-map.json'
class PanMap:
 def __init__(self,doc):
  self.doc=doc;self.x=doc['encoder_nodes'];self.y=doc['physical_nodes']
  if len(self.x)!=len(self.y) or len(self.x)<2 or any(not math.isfinite(v) for v in self.x+self.y) or any(b<=a for values in (self.x,self.y) for a,b in zip(values,values[1:])):raise ValueError('Pan map is invalid. Rebuild the measured map before corrected positioning.')
 @classmethod
 def load(cls,profile='vertical'):
  if profile not in ('vertical','horizontal'):raise ValueError('Choose a measured vertical or horizontal pan map.')
  path=MAP_PATH.with_name('pan-map-'+profile+'.json')
  if profile=='vertical' and not path.exists():path=MAP_PATH
  if not path.exists():raise ValueError('No measured pan map. Use Encoder coordinates or measure a map first.')
  return cls(json.loads(path.read_text()))
 def interpolate(self,value,x,y):
  if not math.isfinite(value) or not x[0]<=value<=x[-1]:raise ValueError(f'Outside calibrated pan range {x[0]:.2f} to {x[-1]:.2f}°. Choose a target inside this range; extrapolation is disabled.')
  i=min(len(x)-2,max(0,bisect.bisect_right(x,value)-1));return y[i]+(value-x[i])/(x[i+1]-x[i])*(y[i+1]-y[i])
 def physical(self,encoder):return self.interpolate(encoder,self.x,self.y)
 def encoder(self,physical):return self.interpolate(physical,self.y,self.x)
 def validate(self,state):
  cfg=self.doc['configuration'];enc=state.get('encoder_deg',{})
  if state.get('work_mode_raw')!=cfg['work_mode'] or state.get('orientation_packed_raw')!=cfg['orientation_packed_raw'] or any(abs(enc.get(axis,999)-cfg[axis+'_encoder'])>cfg['tolerance_deg'] for axis in ('tilt','roll')):
   raise ValueError('Pan map does not match this joint configuration. Stop and select the map for the current shooting setup, or use Encoder coordinates and measure a new map.')
  self.physical(enc.get('pan',float('nan')))
