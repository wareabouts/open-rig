"""Validated cube layouts and frame-local joint pose solving. No motor control."""
import cv2
import numpy as np

class CubeTarget:
    def __init__(self, doc):
        try:
            assert doc['schema']=='open-gimbal-cube-layout' and doc['version']==1
            assert doc['units']=='mm' and doc['spec']['kind']=='cube'
            assert doc['spec']['dictionary']=='DICT_4X4_50'
            assert doc['corner_order']==['top-left','top-right','bottom-right','bottom-left']
            assert len(doc['faces'])==6 and isinstance(doc['cube_id'],str)
            size=float(doc['spec']['size']); width=float(doc['spec']['marker_size'])
            assert 10<=size<=100 and 5<width<size
            self.faces={}
            normals=[]
            for face in doc['faces']:
                mid=face['id']; assert type(mid) is int and 0<=mid<50 and mid not in self.faces
                points=np.asarray(face['corners_mm'],dtype=np.float64)
                normal=np.asarray(face['outward'],dtype=np.float64)
                assert points.shape==(4,3) and normal.shape==(3,) and np.isfinite(points).all() and np.isfinite(normal).all()
                assert np.isclose(np.linalg.norm(normal),1)
                center=points.mean(axis=0)
                right=(points[1]-points[0])/width; down=(points[3]-points[0])/width
                assert np.allclose(points[2],points[1]+points[3]-points[0],atol=1e-5)
                assert np.allclose([np.linalg.norm(right),np.linalg.norm(down),right@down],[1,1,0],atol=1e-5)
                assert np.allclose(np.cross(right,down),-normal,atol=1e-5)
                assert np.allclose(center,normal*size/2,atol=1e-5)
                self.faces[mid]=dict(points=points,normal=normal,center=center,basis=np.column_stack([right,down,-normal]),name=str(face['name']))
                normals.append(normal)
            assert np.allclose(np.sort(np.asarray(normals),axis=0),np.sort(np.r_[np.eye(3),-np.eye(3)],axis=0))
            assert len({tuple(n) for n in normals})==6
        except (AssertionError,KeyError,TypeError,ValueError):
            raise ValueError('Invalid cube layout. Choose the full cube layout.json from its print folder, with six unique faces in millimetres. Your previous target is preserved.') from None
        self.doc=doc

    def solve(self,corners,ids,k,d):
        result = self._solve(corners,ids,k,d)
        result['excluded_ids'] = []
        detected = [] if ids is None else [int(i) for i in ids.flatten()]
        target = [i for i in detected if i in self.faces]
        # A disagreeing pair cannot tell us which face is wrong. Require a
        # majority of at least two independently agreeing faces for recovery.
        if result['valid'] or len(target)<3 or len(set(target))!=len(target):
            return result
        recovered=[]
        for excluded in target:
            keep=[j for j,i in enumerate(detected) if i!=excluded]
            candidate=self._solve([corners[j] for j in keep],np.array([[detected[j]] for j in keep]),k,d)
            if candidate['valid'] and len(candidate['visible_ids'])>=2:
                recovered.append((excluded,candidate))
        if not recovered:
            return result
        # Multiple contradictory subsets are not evidence for choosing one.
        for _,a in recovered:
            for _,b in recovered:
                angle=np.linalg.norm(cv2.Rodrigues(np.array(a['rotation'])@np.array(b['rotation']).T)[0])
                if angle>np.deg2rad(2) or np.linalg.norm(np.array(a['translation_mm'])-b['translation_mm'])>3:
                    return result
        excluded,best=min(recovered,key=lambda item:item[1]['reprojection_px'])
        best.update(detected_ids=detected,ignored_ids=result['ignored_ids'],excluded_ids=[excluded])
        best['message']+=f' · excluded inconsistent face {excluded}'
        return best

    def _solve(self,corners,ids,k,d):
        detected=[] if ids is None else [int(i) for i in ids.flatten()]
        result=dict(valid=False,target='cube',cube_id=self.doc['cube_id'],detected_ids=detected,visible_ids=[],ignored_ids=[i for i in detected if i not in self.faces],faces=[])
        if any(detected.count(i)>1 for i in detected if i in self.faces):
            return dict(result,message='Duplicate cube IDs in view. Remove the coupon or other cubes using the same IDs.')
        selected=[]
        for points,mid in zip(corners,detected):
            if mid not in self.faces: continue
            pts=np.asarray(points,dtype=np.float64).reshape(4,2)
            edges=np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1)
            if min(edges)<35 or abs(cv2.contourArea(pts.astype(np.float32)))/max(edges)<25: continue
            selected.append((mid,pts))
        if not selected:
            return dict(result,message='Cube lost or edge-on. Show a complete cube marker with its white margin, or move the camera closer. No angle inferred.')
        result['visible_ids']=[i for i,_ in selected]
        result['faces']=[dict(id=i,name=self.faces[i]['name'],corners=p.tolist()) for i,p in selected]
        obj=np.concatenate([self.faces[i]['points'] for i,_ in selected]);img=np.concatenate([p for _,p in selected])
        candidates=[]
        # Seed with both planar solutions from every visible face. Refine each
        # against ALL visible corners in the fixed cube coordinate system.
        for mid,pts in selected:
            face=self.faces[mid]
            local=(face['points']-face['center'])@face['basis']
            local[:,2]=0
            ok,rs,ts,_=cv2.solvePnPGeneric(local,pts,k,d,flags=cv2.SOLVEPNP_IPPE)
            if not ok: continue
            for r,t in zip(rs,ts):
                rotation=cv2.Rodrigues(r)[0]@face['basis'].T
                t=t-rotation@face['center'].reshape(3,1)
                r=cv2.Rodrigues(rotation)[0]
                if len(selected)>1:
                    ok,r,t=cv2.solvePnP(obj,img,k,d,r.copy(),t.copy(),True,cv2.SOLVEPNP_ITERATIVE)
                    if not ok: continue
                if not np.isfinite(r).all() or not np.isfinite(t).all(): continue
                rotation=cv2.Rodrigues(r)[0]
                if np.min((obj@rotation.T+t.reshape(1,3))[:,2])<=0: continue
                if any((rotation@self.faces[i]['normal'])@(rotation@self.faces[i]['center']+t.flatten())>=0 for i,_ in selected):continue
                projected=cv2.projectPoints(obj,r,t,k,d)[0].reshape(-1,2)
                errors=np.sqrt(np.mean(np.sum((projected-img).reshape(-1,4,2)**2,axis=2),axis=1))
                error=float(np.sqrt(np.mean(errors**2)))
                if any(np.linalg.norm(cv2.Rodrigues(rotation@old[3].T)[0])<1e-4 for old in candidates): continue
                candidates.append((error,r,t,rotation,errors))
        if not candidates:return dict(result,message='Cube pose could not be resolved. Improve lighting and show two faces.')
        candidates.sort(key=lambda v:v[0]);error,r,t,rotation,errors=candidates[0]
        ambiguous=len(candidates)>1 and candidates[1][0]-error<.15 and np.linalg.norm(cv2.Rodrigues(rotation@candidates[1][3].T)[0])>np.deg2rad(1)
        result.update(reprojection_px=error,ambiguous=bool(ambiguous),rotation=rotation.tolist(),rvec=r.flatten().tolist(),translation_mm=t.flatten().tolist(),face_errors_px={str(i):float(e) for (i,_),e in zip(selected,errors)})
        if max(errors)>2:
            return dict(result,message='Cube faces disagree with the layout or image is blurred. Hold still, remove overlapping-ID targets, and check folds are square. Pose rejected.')
        if ambiguous:return dict(result,message='Single-face pose is ambiguous. Turn slightly to show a second face; no angle inferred.')
        return dict(result,valid=True,message=f"Tracking cube {self.doc['cube_id']} · faces "+', '.join(map(str,result['visible_ids'])))
