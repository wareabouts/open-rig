import base64,copy,json,tempfile,unittest
from pathlib import Path
import cv2,numpy as np
from cube_tags import layout,specification
from cube_tracking import CubeTarget
from vision import Vision

class CubeTrackingTests(unittest.TestCase):
 def setUp(self):
  self.doc=layout(specification({}));self.target=CubeTarget(self.doc)
  self.k=np.array([[900.,0,640],[0,900,360],[0,0,1.]])
  self.d=np.zeros(5);self.t=np.array([4.,-3.,350.])
 def observations(self,r,only=None):
  corners=[];ids=[]
  for mid,f in self.target.faces.items():
   if (r@f['normal'])@(r@f['center']+self.t)>=-5:continue
   if only is not None and mid not in only:continue
   p=cv2.projectPoints(f['points'],cv2.Rodrigues(r)[0],self.t,self.k,self.d)[0]
   if min(np.linalg.norm(p.reshape(4,2)-np.roll(p.reshape(4,2),1,axis=0),axis=1))<35:continue
   corners.append(p.reshape(1,4,2));ids.append([mid])
  return corners,np.array(ids)
 def test_full_rotation_handoff_and_reacquisition(self):
  seen=set();previous=None;changes=0
  for degrees in range(13,374,10):
   r=cv2.Rodrigues(np.array([0.,np.deg2rad(degrees),0.]))[0]@cv2.Rodrigues(np.array([.23,0.,.12]))[0]
   cs,ids=self.observations(r);out=self.target.solve(cs,ids,self.k,self.d)
   json.dumps(out);self.assertTrue(out['valid'],out)
   self.assertLess(np.linalg.norm(cv2.Rodrigues(np.array(out['rotation'])@r.T)[0]),1e-4)
   np.testing.assert_allclose(out['translation_mm'],self.t,atol=.01)
   seen.update(out['visible_ids']);now=tuple(out['visible_ids']);changes+=previous is not None and now!=previous;previous=now
  self.assertGreaterEqual(len(seen),4);self.assertGreater(changes,4)
  self.assertFalse(self.target.solve([],None,self.k,self.d)['valid'])
 def test_each_face_yields_same_cube_frame(self):
  for mid,f in self.target.faces.items():
   normal=f['normal'];axis=np.cross(normal,[0,0,-1]);dot=normal@np.array([0,0,-1.])
   if np.linalg.norm(axis)<.1:r=np.eye(3) if dot>0 else cv2.Rodrigues(np.array([np.pi,0,0]))[0]
   else:r=cv2.Rodrigues(axis/np.linalg.norm(axis)*np.arccos(dot))[0]
   r=cv2.Rodrigues(np.array([.2,.3,.1]))[0]@r
   cs,ids=self.observations(r,[mid]);out=self.target.solve(cs,ids,self.k,self.d)
   json.dumps(out);self.assertTrue(out['valid'],out)
   self.assertLess(np.linalg.norm(cv2.Rodrigues(np.array(out['rotation'])@r.T)[0]),1e-4)
 def test_bad_face_and_duplicate_rejected(self):
  r=cv2.Rodrigues(np.array([.4,.65,.1]))[0];cs,ids=self.observations(r)
  self.assertGreater(len(cs),1)
  cs,ids=cs[:2],ids[:2]
  cs[0]=cs[0]+[12,0]
  self.assertFalse(self.target.solve(cs,ids,self.k,self.d)['valid'])
  self.assertFalse(self.target.solve(cs+cs, np.concatenate([ids,ids]),self.k,self.d)['valid'])
 def test_one_bad_face_recovers_with_two_agreeing_faces(self):
  r=cv2.Rodrigues(np.array([.4,.65,.1]))[0];cs,ids=self.observations(r)
  self.assertEqual(len(cs),3)
  bad=int(ids[0,0]);cs[0]=cs[0]+[15,5]
  out=self.target.solve(cs,ids,self.k,self.d)
  self.assertTrue(out['valid'],out)
  self.assertEqual(out['excluded_ids'],[bad])
  self.assertEqual(len(out['visible_ids']),2)
  self.assertLess(np.linalg.norm(cv2.Rodrigues(np.array(out['rotation'])@r.T)[0]),1e-4)

 def test_layout_validation_and_persistence(self):
  with tempfile.TemporaryDirectory() as directory:
   v=Vision(Path(directory));v.request('target',{'target':'cube','layout':self.doc})
   self.assertEqual(Vision(Path(directory)).info()['cube_layout']['cube_id'],self.doc['cube_id'])
   bad=copy.deepcopy(self.doc);bad['faces'][1]['id']=bad['faces'][0]['id']
   with self.assertRaises(ValueError):v.request('target',{'target':'cube','layout':bad})
   self.assertEqual(v.cube.doc,self.doc)
   v.request('target',{'target':'flat'});self.assertIsNone(Vision(Path(directory)).cube)

 def test_rendered_markers_through_vision_and_target_reference(self):
  with tempfile.TemporaryDirectory() as directory:
   v=Vision(Path(directory));v.calibration=dict(camera='synthetic',size=[1280,720],matrix=self.k.tolist(),distortion=self.d.tolist())
   v.request('target',{'target':'cube','layout':self.doc})
   for angle in [.5,.7,1.0,1.3]:
    r=cv2.Rodrigues(np.array([.2,angle,.1]))[0]
    cs,ids=self.observations(r);image=np.full((720,1280),255,np.uint8)
    for pts,mid in zip(cs,ids.flatten()):
     marker=cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),int(mid),300)
     h=cv2.getPerspectiveTransform(np.array([[0,0],[299,0],[299,299],[0,299]],np.float32),pts.reshape(4,2).astype(np.float32))
     image=np.minimum(image,cv2.warpPerspective(marker,h,(1280,720),borderValue=255))
    data=dict(image=base64.b64encode(cv2.imencode('.jpg',image)[1]).decode(),camera='synthetic')
    out=v.track(data);json.dumps(out);self.assertTrue(out['valid'],out)
    self.assertLess(np.degrees(np.linalg.norm(cv2.Rodrigues(np.array(out['rotation'])@r.T)[0])),2)
    self.assertIn('relative_rotation_deg',out)
   reference=v.reference.copy()
   blank=dict(image=base64.b64encode(cv2.imencode('.jpg',np.full((720,1280),255,np.uint8))[1]).decode(),camera='synthetic')
   self.assertFalse(v.track(blank)['valid']);np.testing.assert_array_equal(v.reference,reference)
   self.assertTrue(v.track(data)['valid']);np.testing.assert_array_equal(v.reference,reference)
   v.request('target',{'target':'flat'});self.assertIsNone(v.reference)
