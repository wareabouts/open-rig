import io
import unittest
import zipfile
import xml.etree.ElementTree as ET
import cv2
import numpy as np
import trimesh
from cube_tags import specification,layout,meshes,stl,three_mf,package

class CubeTests(unittest.TestCase):
    def test_solid_junction_has_no_corner_holes(self):
        doc=layout(specification({'kind':'coupon'}))
        for face in doc['faces']: face['bits']=[[0]*6 for _ in range(6)]
        black,_=meshes(doc)
        self.assertAlmostEqual(black.volume(),2*doc['spec']['marker_size']**2*.2,places=5)

    def test_validation(self):
        for args in [{'size':62},{'size':float('nan')},{'wall':.7},{'start_id':45},{'start_id':1.2},{'kind':'bad'}]:
            with self.assertRaises(ValueError):specification(args)

    def test_frames_and_identity(self):
        d=layout(specification({}))
        self.assertEqual(d,layout(specification({})))
        self.assertNotEqual(d['cube_id'],layout(specification({'start_id':7}))['cube_id'])
        self.assertEqual(len({f['id'] for f in d['faces']}),6)
        for f in d['faces']:
            pts=np.array(f['corners_mm']);n=np.array(f['outward'])
            self.assertTrue(np.allclose(pts@n,25))
            self.assertTrue(np.allclose(np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1),d['spec']['marker_size']))
            self.assertTrue(np.allclose(np.cross(f['right'],f['down']),-n))

    def test_printed_underside_decodes(self):
        d=layout(specification({}));det=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
        for f in d['faces']:
            # Printing mirrors X; looking at the underside reverses X again.
            flat=np.fliplr(np.array(f['bits'],np.uint8))
            outside=np.fliplr(flat)
            image=np.pad(cv2.resize(outside,(240,240),interpolation=cv2.INTER_NEAREST),40,constant_values=255)
            _,ids,_=det.detectMarkers(image)
            self.assertEqual(ids.flatten().tolist(),[f['id']])

    def test_print_solids(self):
        for kind in ['cube','coupon']:
            d=layout(specification({'kind':kind}));b,w=meshes(d)
            self.assertAlmostEqual((b^w).volume(),0,places=6)
            self.assertEqual(len(w.decompose()),1,'white shell must be connected through the hinges')
            for solid in [b,w,b+w]:
                t=trimesh.load(io.BytesIO(stl(solid)),file_type='stl')
                self.assertTrue(t.is_watertight);self.assertTrue(t.is_winding_consistent);self.assertGreater(t.volume,0)
                self.assertGreaterEqual(t.bounds[0,2],0)
                self.assertLessEqual(t.bounds[1,2],1.20001)
                self.assertTrue(np.all(t.bounds[:,:2]>=5));self.assertTrue(np.all(t.bounds[:,:2]<=251))
            self.assertAlmostEqual(b.bounding_box()[5],.2,places=5)
            # Verify a physical hinge cross-section: first layer only, full white bridge.
            s=d['spec'];f=s['pitch']-.4;ox=128-s['extent'][0]/2;oy=128-s['extent'][1]/2
            g=d['faces'][0]['grid'];x=ox+g[0]*s['pitch']+f+.2;y=oy+g[1]*s['pitch']+f/2
            from cube_tags import box
            probe=box(x-.05,y-.05,0,.1,.1,.2)
            self.assertAlmostEqual((w^probe).volume(),.002,places=6)
            self.assertAlmostEqual((b^probe).volume(),0,places=6)

    def test_actual_mesh_cross_section_decodes(self):
        doc=layout(specification({}));black,_=meshes(doc)
        image=np.full((2560,2560),255,np.uint8)
        paths=[np.rint(np.column_stack((p[:,0]*10,2560-p[:,1]*10))).astype(np.int32) for p in black.slice(.1).to_polygons()]
        cv2.fillPoly(image,paths,0)
        # Flip printed top view horizontally to view the physical underside.
        outside=np.fliplr(image).copy()
        detector=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
        _,ids,_=detector.detectMarkers(outside)
        self.assertIsNotNone(ids)
        self.assertEqual(sorted(ids.flatten()),list(range(1,7)))

    def test_boundary_size_exports(self):
        for size,wall in [(25,.6),(25,1.6),(61.8,.6),(61.8,1.6)]:
            doc,archive=package({'size':size,'wall':wall,'start_id':44})
            self.assertLessEqual(max(doc['spec']['extent']),246)
            with zipfile.ZipFile(io.BytesIO(archive)) as z:
                self.assertIn('layout.json',z.namelist())

    def test_3mf_assembly(self):
        d=layout(specification({'kind':'coupon'}));b,w=meshes(d)
        with zipfile.ZipFile(io.BytesIO(three_mf(b,w))) as z:
            root=ET.fromstring(z.read('3D/3dmodel.model'));ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
            self.assertEqual(len(root.findall('.//m:component',ns)),2)
            self.assertEqual(len(root.findall('.//m:build/m:item',ns)),1)
            self.assertEqual(root.attrib['unit'],'millimeter')

if __name__=='__main__':unittest.main()
