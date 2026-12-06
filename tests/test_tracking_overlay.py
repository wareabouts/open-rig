import unittest
import cv2
import numpy as np
from tracking_overlay import add_orientation_overlay
from tests.test_cube_tracking import CubeTrackingTests


class OverlayTests(unittest.TestCase):
    setUp = CubeTrackingTests.setUp
    observations = CubeTrackingTests.observations
    def test_projected_face_normals_match_layout(self):
        rotation=cv2.Rodrigues(np.array([.4,.65,.1]))[0]
        corners,ids=self.observations(rotation)
        result=self.target.solve(corners,ids,self.k,self.d)
        calibration=dict(matrix=self.k.tolist(),distortion=self.d.tolist())
        add_orientation_overlay(result,calibration,self.target)
        self.assertEqual(len(result['overlay_axes']),len(result['visible_ids']))
        for axes in result['overlay_axes']:
            face=self.target.faces[axes['id']]
            np.testing.assert_allclose(axes['normal_camera'],rotation@face['normal'],atol=1e-5)
            expected=cv2.projectPoints(np.array([face['center'],face['center']+face['normal']*self.doc['spec']['marker_size']*.4]),cv2.Rodrigues(rotation)[0],self.t,self.k,self.d)[0].reshape(2,2)
            np.testing.assert_allclose(np.array(axes['pixels'])[[0,3]],expected,atol=.001)

    def test_cube_twin_tracks_translation_and_full_face_size(self):
        rotation=cv2.Rodrigues(np.array([.4,.65,.1]))[0]
        calibration=dict(matrix=self.k,distortion=self.d)
        for offset in [0,30]:
            t=self.t+np.array([offset,0,0])
            result=dict(valid=True,rvec=cv2.Rodrigues(rotation)[0].flatten().tolist(),translation_mm=t.tolist(),rotation=rotation.tolist(),visible_ids=[])
            add_orientation_overlay(result,calibration,self.target)
            twin=result['cube_overlay']
            self.assertEqual(len(twin['faces']),6)
            np.testing.assert_allclose(twin['position_mm'],t)
            origin=cv2.projectPoints(np.zeros((1,3)),cv2.Rodrigues(rotation)[0],t,self.k,self.d)[0].reshape(2)
            np.testing.assert_allclose(twin['axes'][0],origin)
            for rendered in twin['faces']:
                f=self.target.faces[rendered['id']]
                full=f['center']+(f['points']-f['center'])*self.doc['spec']['size']/self.doc['spec']['marker_size']
                expected=cv2.projectPoints(full,cv2.Rodrigues(rotation)[0],t,self.k,self.d)[0].reshape(4,2)
                np.testing.assert_allclose(rendered['pixels'],expected,atol=1e-6)

    def test_rejected_pose_has_no_arrows(self):
        result=dict(valid=False,detections=[dict(id=1,corners=[[1,2]]*4,target=True)])
        add_orientation_overlay(result,None,self.target)
        self.assertEqual(result['overlay_axes'],[])
        self.assertIsNone(result['cube_overlay'])
        self.assertEqual(len(result['detections']),1)

    def test_flat_normal_points_out_of_printed_surface(self):
        result=dict(valid=True,rvec=[.2,.3,0],translation_mm=[0,0,350],rotation=cv2.Rodrigues(np.array([.2,.3,0]))[0].tolist())
        add_orientation_overlay(result,dict(matrix=self.k,distortion=self.d),None)
        self.assertEqual(result['overlay_axes'][0]['id'],0)
        self.assertLess(result['overlay_axes'][0]['normal_camera'][2],0)

if __name__=='__main__':unittest.main()
