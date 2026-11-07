"""Local calibration and marker pose estimation. No motor commands."""
import base64
import json
import math
import hashlib
from pathlib import Path
import cv2
import numpy as np
from cube_tracking import CubeTarget
from tracking_overlay import add_orientation_overlay
from motion_estimate import MotionEstimate
cv2.setNumThreads(1)

class Vision:
    def __init__(self, directory=Path('runs/vision')):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.samples = []
        self.size = None
        self.camera = None
        self.calibration = None
        self.reference = None
        self.last_rotation = None
        self.cube = None
        self.previous_faces = None
        self.motion_estimate = MotionEstimate()
        target_path = self.directory/'tracking-target.json'
        if target_path.exists():
            self.cube = CubeTarget(json.loads(target_path.read_text()))
        path = self.directory/'calibration.json'
        if path.exists():
            self.calibration = json.loads(path.read_text())
        saved = self.directory/'calibration-samples.json'
        if saved.exists():
            sample_data = json.loads(saved.read_text())
            self.samples = [np.asarray(c,np.float32).reshape(-1,2) for c in sample_data['corners']]
            self.size = tuple(sample_data['size']) if sample_data['size'] else None
            self.camera = sample_data['camera']
        self.profile_path = self.directory/"camera-profiles.json"
        self.profiles = json.loads(self.profile_path.read_text()) if self.profile_path.exists() else {}
        self.persist_profile()
        parameters = cv2.aruco.DetectorParameters()
        parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
        self.detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), parameters)

    @staticmethod
    def profile_key(camera, size):
        return hashlib.sha256(json.dumps([camera, list(size)]).encode()).hexdigest()

    def persist_profile(self):
        # Migrate the legacy calibration and samples independently: they may belong
        # to different cameras. Frame rate does not change intrinsic geometry.
        if self.calibration:
            c=self.calibration
            key=self.profile_key(c['camera'], c['size'])
            self.profiles.setdefault(key,{})['calibration']=c
        if self.camera and self.size:
            key=self.profile_key(self.camera,self.size)
            self.profiles.setdefault(key,{})['samples']=dict(camera=self.camera,size=self.size,corners=[c.tolist() for c in self.samples])
        temp=self.profile_path.with_suffix('.tmp')
        temp.write_text(json.dumps(self.profiles));temp.replace(self.profile_path)

    def select_profile(self, data):
        camera=data.get('camera');size=data.get('size')
        if not isinstance(camera,str) or not camera or not isinstance(size,list) or len(size)!=2 or any(type(v)!=int or v<1 or v>1920 for v in size):
            raise ValueError('Invalid camera profile. Enable the camera again to retry.')
        self.persist_profile()
        profile=self.profiles.get(self.profile_key(camera,size),{})
        self.calibration=profile.get('calibration')
        saved=profile.get('samples',{})
        self.samples=[np.asarray(c,np.float32).reshape(-1,2) for c in saved.get('corners',[])]
        self.camera=camera;self.size=tuple(size)
        self.reference=None;self.last_rotation=None;self.previous_faces=None;self.motion_estimate=MotionEstimate()
        self.save_samples()
        return self.info()

    def decode(self, data):
        if isinstance(data.get('_native_image'),np.ndarray):
            image=data['_native_image']
            if image.ndim!=2 or max(image.shape)>1920:raise ValueError('Invalid native frame')
            return image,data['camera'],None
        raw = base64.b64decode(data['image'], validate=True)
        if len(raw)>1500000: raise ValueError('Compressed frame too large. Reduce camera resolution and retry. Saved calibration is preserved.')
        image = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
        if image is None or max(image.shape)>1920: raise ValueError('Invalid or oversized camera frame.')
        camera = data.get('camera','')
        if not isinstance(camera,str) or not camera: raise ValueError('Camera identity missing. Enable camera again.')
        return image, camera, raw

    def archive_calibration(self):
        import time
        folder=self.directory/'calibration-archive';folder.mkdir(exist_ok=True)
        for name in ['calibration.json','calibration-samples.json']:
            path=self.directory/name
            if path.exists():(folder/f'{time.time_ns()}-{name}').write_bytes(path.read_bytes())

    def info(self):
        return dict(samples=len(self.samples), calibration=self.calibration,
                    target='cube' if self.cube else 'flat', cube_layout=self.cube.doc if self.cube else None, profiles=[dict(key=k,camera=v['calibration']['camera'],size=v['calibration']['size'],rms=v['calibration'].get('rms')) for k,v in self.profiles.items() if v.get('calibration')])

    def save_samples(self):
        (self.directory/'calibration-samples.json').write_text(json.dumps(dict(camera=self.camera,size=self.size,corners=[c.tolist() for c in self.samples])))
        self.persist_profile()

    def sample(self, data):
        image,camera,_ = self.decode(data)
        size = image.shape[::-1]
        if self.samples and (size!=self.size or camera!=self.camera):
            raise ValueError('Camera or resolution changed. Reset samples before collecting a new calibration.')
        found, corners = cv2.findChessboardCornersSB(image,(9,6),cv2.CALIB_CB_NORMALIZE_IMAGE)
        if not found: raise ValueError('Board not found. Show all 10 x 7 squares, flatten the board, and improve lighting. Existing samples are preserved.')
        corners = np.asarray(corners,np.float32).reshape(-1,2)
        if any(np.mean(np.linalg.norm(corners-np.asarray(c).reshape(-1,2),axis=1))<18 for c in self.samples):
            raise ValueError('View is too similar to a saved sample. Move or tilt the board before capturing again.')
        self.size,self.camera=size,camera
        self.samples.append(corners)
        self.save_samples()
        return dict(**self.info(), corners=corners.reshape(-1,2).tolist(), message='Sample saved. Move and tilt the board for the next view.')

    def calibrate(self):
        if len(self.samples)<15: raise ValueError(f'Need at least 15 varied views; have {len(self.samples)}. Keep capturing.')
        obj=np.zeros((54,3),np.float32);obj[:,:2]=np.mgrid[0:9,0:6].T.reshape(-1,2)*20
        rms,k,d,rv,tv=cv2.calibrateCamera([obj]*len(self.samples),self.samples,self.size,None,None)
        errors=[]
        for points,r,t in zip(self.samples,rv,tv):
            projected,_=cv2.projectPoints(obj,r,t,k,d)
            errors.append(float(np.sqrt(np.mean(np.sum((projected.reshape(-1,2)-points.reshape(-1,2))**2,axis=1)))))
        w,h=self.size
        if not np.isfinite(k).all() or not np.isfinite(d).all() or rms>1.0 or max(errors)>2.0 or not (.2*w<k[0,0]<5*w and .2*w<k[1,1]<5*w and 0<k[0,2]<w and 0<k[1,2]<h):
            raise ValueError(f'Calibration quality insufficient: RMS {rms:.2f}px, worst view {max(errors):.2f}px. Reset samples and collect sharp, tilted views across the frame. Previous calibration is preserved.')
        self.archive_calibration()
        self.calibration=dict(camera=self.camera,size=list(self.size),matrix=k.tolist(),distortion=d.tolist(),rms=float(rms),view_errors=errors,samples=len(self.samples))
        target=self.directory/'calibration.json';temp=target.with_suffix('.tmp');temp.write_text(json.dumps(self.calibration,indent=2));temp.replace(target)
        self.reference=None
        self.persist_profile()
        return self.info()

    def track(self,data):
        result = self._track(data)
        result = add_orientation_overlay(result, self.calibration, self.cube)
        return self.motion_estimate.update(result, self.calibration, self.cube)

    def _track(self,data):
        image,camera,raw=self.decode(data)
        if not self.calibration: raise ValueError('Calibrate the camera before tracking. Capture 15 board views and click Solve calibration.')
        c=self.calibration
        if list(image.shape[::-1])!=c['size'] or camera not in [c['camera']]+c.get('camera_aliases',[]):
            raise ValueError('Camera or resolution differs from calibration. Restore the calibrated camera settings or recalibrate.')
        corners,ids,_=self.detector.detectMarkers(image)
        result=dict(valid=False, camera=camera, capture_epoch_ms=data.get('capture_epoch_ms'), frame_size=list(image.shape[::-1]), video_frame=data.get('video_frame'))
        target_ids = set(self.cube.faces) if self.cube else {0}
        result['detections'] = [dict(id=int(mid), corners=np.asarray(pts).reshape(4,2).tolist(), target=int(mid) in target_ids) for pts, mid in zip(corners, [] if ids is None else ids.flatten())]
        if data.get('save_frame') is True:
            import time
            name=f'frame-{time.time_ns()}.jpg';(self.directory/name).write_bytes(raw if raw is not None else cv2.imencode('.jpg',image)[1].tobytes());result['frame_path']=str(self.directory/name)
        if self.cube:
            result.update(self.cube.solve(corners,ids,np.array(c['matrix']),np.array(c['distortion'])))
            current=tuple(sorted(result['visible_ids']))
            result['face_changed']=self.previous_faces is not None and current!=self.previous_faces
            self.previous_faces=current
            if result['valid']:
                rotation=np.array(result['rotation'])
                self.last_rotation=rotation
                if self.reference is None: self.reference=rotation.copy()
                result['relative_rotation_deg']=(cv2.Rodrigues(rotation@self.reference.T)[0].flatten()*180/math.pi).tolist()
            return result
        if ids is None or 0 not in ids.flatten():
            return dict(result,message='Marker lost. Show all of ID 0, including its white margin. No angle inferred.')
        pts=corners[list(ids.flatten()).index(0)].reshape(4,2)
        result['corners']=pts.tolist()
        if min(np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1))<35:
            return dict(result,message='Marker too small or edge-on. Move camera closer or turn target toward camera.')
        obj=np.array([[-25,-25,0],[25,-25,0],[25,25,0],[-25,25,0]],np.float64)
        k,d=np.array(c['matrix']),np.array(c['distortion'])
        ok,rs,ts,errs=cv2.solvePnPGeneric(obj,pts,k,d,flags=cv2.SOLVEPNP_IPPE)
        if not ok: return dict(result,message='Pose solve failed. Improve marker visibility.')
        order=np.argsort(np.array(errs).reshape(-1));i=int(order[0]);r,t=rs[i],ts[i]
        error=float(np.array(errs).reshape(-1)[i]);ambiguous=len(order)>1 and float(np.array(errs).reshape(-1)[order[1]])-error<.15
        rotation=cv2.Rodrigues(r)[0]
        result.update(reprojection_px=error,ambiguous=ambiguous,rvec=r.flatten().tolist(),translation_mm=t.flatten().tolist(),rotation=rotation.tolist())
        if error>2 or float(t[2,0])<=0: return dict(result,message='Pose quality rejected. Improve lighting and marker visibility.')
        if ambiguous: return dict(result,message='Pose ambiguous. View the marker at a modest angle; do not interpret this frame as a reversal.')
        self.last_rotation=rotation
        if self.reference is None: self.reference=rotation.copy()
        relative=cv2.Rodrigues(rotation@self.reference.T)[0].flatten()*180/math.pi
        result.update(valid=True,relative_rotation_deg=relative.tolist(),message='Tracking. Relative rotation about camera X / Y / Z; these are not calibrated gimbal axes.')
        return result

    def request(self, action, data):
        if action=='select': return self.select_profile(data)
        if action=='reuse_profile':
            source=self.profiles.get(data.get('profile'),{}).get('calibration')
            if source is None or data.get('same_physical_camera') is not True:raise ValueError('Select a saved calibration and confirm the same physical camera, zoom and framing.')
            image,camera,_=self.decode(data)
            if list(image.shape[::-1])!=source['size']:raise ValueError('Selected profile has a different resolution. Choose a matching profile or change resolution first.')
            self.archive_calibration()
            self.calibration=json.loads(json.dumps(source));self.calibration['camera']=camera;self.calibration['camera_aliases']=[]
            self.reference=None;self.last_rotation=None;self.motion_estimate=MotionEstimate();self.persist_profile()
            return self.info()
        if action=='target':
            if data.get('target')=='cube':
                doc=data.get('layout')
                if data.get('printed_cube') is True:
                    doc=json.loads((Path(__file__).parent/'output/cube-tags/p1s-cube/layout.json').read_text())
                cube=CubeTarget(doc)
                path=self.directory/'tracking-target.json'
                temp=path.with_suffix('.tmp');temp.write_text(json.dumps(doc));temp.replace(path)
                self.cube=cube
            elif data.get('target')=='flat':
                (self.directory/'tracking-target.json').unlink(missing_ok=True)
                self.cube=None
            else: raise ValueError('Choose the flat ID 0 marker or a cube layout.')
            self.reference=None;self.last_rotation=None;self.previous_faces=None;self.motion_estimate=MotionEstimate()
            return self.info()
        if action=='adopt':
            if not self.calibration or data.get('same_physical_camera') is not True:
                raise ValueError('Confirm this is the same physical camera and unchanged zoom before reusing calibration.')
            image,camera,_=self.decode(data)
            if list(image.shape[::-1])!=self.calibration['size']:
                raise ValueError('Resolution differs. Select the saved calibration resolution or collect a new calibration.')
            aliases=self.calibration.setdefault('camera_aliases',[])
            if camera not in aliases: aliases.append(camera)
            (self.directory/'calibration.json').write_text(json.dumps(self.calibration,indent=2))
            self.persist_profile()
            return self.info()
        if action=='sample': return self.sample(data)
        if action=='solve': return self.calibrate()
        if action=='reset':
            self.archive_calibration()
            self.samples=[];self.save_samples();return self.info()
        if action=='undo':
            if self.samples: self.samples.pop()
            self.save_samples();return self.info()
        if action=='reference': self.reference=None;return dict(message='Next valid pose will become the reference.')
        if action=='track': return self.track(data)
        if action=='mark': return dict(message='Observed reversal marked in the shared session log.')
        if action=='info': return self.info()
        raise ValueError('Unknown vision action')
