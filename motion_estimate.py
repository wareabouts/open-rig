"""Display-only short-horizon forecasts. Never changes a measured pose."""
import cv2
import numpy as np
from tracking_overlay import add_orientation_overlay

class MotionEstimate:
    def __init__(self): self.history=[]
    def update(self, result, calibration, cube):
        result['motion_estimate'] = None
        usable = bool(result.get('valid') and cube and len(result.get('visible_ids',[]))>=2 and result.get('reprojection_px',99)<1.2 and not result.get('excluded_ids'))
        result['measurement_quality'] = dict(level='strong' if usable else 'limited' if result.get('valid') else 'rejected', calibrated_uncertainty=False)
        if not usable:
            self.history=[]
            return result
        now=result.get('capture_epoch_ms')
        if not isinstance(now,(int,float)): return result
        sample=(now,np.array(result['rotation']),np.array(result['translation_mm']))
        if self.history and not 15<=now-self.history[-1][0]<=100:self.history=[]
        self.history=(self.history+[sample])[-3:]
        if len(self.history)<3:return result
        velocities=[]
        for a,b in zip(self.history,self.history[1:]):
            dt=(b[0]-a[0])/1000
            velocities.append((cv2.Rodrigues(b[1]@a[1].T)[0].flatten()/dt,(b[2]-a[2])/dt))
        (w0,v0),(w,v)=velocities
        if np.linalg.norm(w)>np.pi or np.linalg.norm(v)>1000 or np.linalg.norm(w-w0)>1 or np.linalg.norm(v-v0)>150:return result
        forecasts=[]
        for ms in [33,66,100]:
            rotation=cv2.Rodrigues(w*ms/1000)[0]@sample[1]
            t=sample[2]+v*ms/1000
            predicted=dict(valid=True,rvec=cv2.Rodrigues(rotation)[0].flatten().tolist(),rotation=rotation.tolist(),translation_mm=t.tolist(),visible_ids=result['visible_ids'])
            add_orientation_overlay(predicted,calibration,cube)
            forecasts.append(dict(horizon_ms=ms,cube_overlay=predicted['cube_overlay'],overlay_axes=predicted['overlay_axes']))
        result['motion_estimate']=dict(display_only=True,method='constant velocity; quality and velocity consistency gated',forecasts=forecasts)
        return result
