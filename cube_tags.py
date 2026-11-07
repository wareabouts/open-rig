"""Print-flat ArUco shells. Coordinates in mm; no printer or motor control."""
import hashlib
import io
import json
import math
import struct
import zipfile
from pathlib import Path
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

import cv2
import manifold3d as m
import numpy as np
import trimesh

VERSION = 1
DICTIONARY = 'DICT_4X4_50'
# x/y on print bed, inward normal, ideal folded outside-face center.
FACES = [
    ('bottom', (1,1), (1,0,0), (0,1,0), (0,0,-1)),
    ('right', (2,1), (0,0,1), (0,1,0), (1,0,0)),
    ('top', (1,2), (1,0,0), (0,0,1), (0,1,0)),
    ('left', (0,1), (0,0,-1), (0,1,0), (-1,0,0)),
    ('front', (1,0), (1,0,0), (0,0,-1), (0,-1,0)),
    ('lid', (1,3), (1,0,0), (0,-1,0), (0,0,1)),
]
EDGES = [(0,1),(0,2),(0,3),(0,4),(2,5)]


def specification(data):
    def number(key, default, low, high):
        try: v = float(data.get(key, default))
        except (TypeError, ValueError): raise ValueError(f'{key}: enter a number.')
        if not math.isfinite(v) or not low <= v <= high:
            raise ValueError(f'{key}: use {low} to {high}.')
        return v
    size = number('size',50,25,62)
    wall = number('wall',1,.6,1.6)
    if abs(wall/.2-round(wall/.2))>1e-6:
        raise ValueError('wall: use multiples of 0.2 mm to match the layer height.')
    start = number('start_id',1,0,44)
    if start != int(start): raise ValueError('start_id: use a whole number.')
    kind = data.get('kind','cube')
    if kind not in ('cube','coupon'): raise ValueError('kind: choose cube or coupon.')
    # Coupon uses full-size printing features, but smaller panels.
    side = size if kind == 'cube' else 25.0
    pitch = side-.2  # ideal fold neutral plane at half the 0.2 mm hinge thickness
    extent = [3*pitch-.4,4*pitch-.4] if kind=='cube' else [2*pitch-.4,pitch-.4]
    if max(extent)>246: raise ValueError('size: net exceeds the 246 mm workspace with 5 mm bed margins. Reduce size.')
    return dict(version=VERSION,geometry_revision=4,kind=kind,size=side,wall=wall,start_id=int(start),
                layer=.2,hinge_thickness=.2,hinge_gap=.4,cell_corner_relief=.02,pitch=pitch,extent=extent,
                marker_size=(side-.6)*.72,dictionary=DICTIONARY)


def marker(marker_id):
    return cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50),marker_id,6).tolist()


def layout(spec):
    identity = hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()[:8].upper()
    faces = FACES if spec['kind']=='cube' else [
        ('coupon A',(0,0),(1,0,0),(0,1,0),(0,0,-1)),
        ('coupon B',(1,0),(0,0,1),(0,1,0),(1,0,0))]
    out=[]
    for i,(name,grid,u,v,normal) in enumerate(faces):
        u,v,n = map(lambda a: np.array(a,dtype=float),(u,v,normal))
        center=n*spec['size']/2
        # Canonical marker right/down when seen from outside. Printed X is mirrored.
        right,down=-u,-v
        a=spec['marker_size']/2
        corners=[(center+sx*a*right+sy*a*down).tolist() for sx,sy in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        out.append(dict(name=name,id=spec['start_id']+i,grid=list(grid),bits=marker(spec['start_id']+i),
                        center_mm=center.tolist(),right=right.tolist(),down=down.tolist(),outward=n.tolist(),corners_mm=corners))
    return dict(schema='open-gimbal-cube-layout',version=VERSION,cube_id='C'+identity,spec=spec,faces=out,
                units='mm',corner_order=['top-left','top-right','bottom-right','bottom-left'],
                coordinates='Right-handed cube frame. Bottom outside is -Z. Marker corners are as viewed from outside.',
                assembly='Ideal 90-degree folds about the middle of the 0.2 mm hinge. Verify assembled face angles and marker size before precision tracking.',
                tracking_ready=spec['kind']=='cube',
                tracker_note='Import this layout in Motion lab to track all six faces in the cube coordinate frame.')


def box(x,y,z,dx,dy,dz):
    return m.Manifold.cube((dx,dy,dz)).translate((x,y,z))


def union(parts):
    return m.Manifold.batch_boolean(parts,m.OpType.Add)


def label(text,x,y,z):
    # Flatten true font curves at enlarged scale for smooth, sub-nozzle detail.
    font=FontProperties(fname=str(Path(__file__).parent/'assets/fonts/Gabarito-Bold.ttf'))
    path=TextPath((0,0),text,size=450,prop=font)
    polygons=[]
    for contour in path.to_polygons():
        points=np.round(contour/100,4)
        points=points[np.r_[True,np.any(np.diff(points,axis=0)!=0,axis=1)]]
        if len(points)>1 and np.array_equal(points[0],points[-1]): points=points[:-1]
        if len(points)>=3: polygons.append(points)
    if not polygons: return m.Manifold()
    bounds=path.get_extents()
    # Font contours use nonzero winding: overlapping strokes must merge while
    # oppositely wound counters remain open.
    section=m.CrossSection(polygons,m.FillRule.NonZero).simplify(.005)
    return section.extrude(.21).translate((x-bounds.x0/100,y-bounds.y0/100,z-.01))


def meshes(doc):
    s=doc['spec'];p=s['pitch'];f=p-.4; t=s['wall']; bevel=t-.2
    solids=[];black=[]
    offset=np.array([128-s['extent'][0]/2,128-s['extent'][1]/2])
    grids=[face['grid'] for face in doc['faces']]
    for i,face in enumerate(doc['faces']):
        x,y=offset+np.array(face['grid'])*p
        # Flat .2 mm skin and 45-degree bevels on the inner side, all four edges.
        skin=box(x,y,0,f,f,.2)
        # extrude taper is anchored at origin: center the top by using centered section.
        upper=m.CrossSection.square((f,f),center=True).extrude(bevel,scale_top=((f-2*bevel)/f,)*2).translate((x+f/2,y+f/2,.2))
        solids.extend([skin,upper])
        a=s['marker_size'];cell=a/6; margin=(f-a)/2
        for row in range(6):
            for col in range(6):
                if face['bits'][row][col]==0:
                    # Relieve only diagonal-only contacts. Shared edges and solid
                    # four-cell junctions must not acquire tiny internal holes.
                    q=s['cell_corner_relief'];c=cell
                    def dark(r,k):
                        return 0<=r<6 and 0<=k<6 and face['bits'][r][k]==0
                    polygon=[]
                    for vx,vy,dr,dc in [(0,0,1,1),(c,0,1,-1),(c,c,-1,-1),(0,c,-1,1)]:
                        if dark(row+dr,col+dc) and not dark(row+dr,col) and not dark(row,col+dc):
                            if vx==0 and vy==0: polygon.extend([[0,q],[q,0]])
                            elif vy==0: polygon.extend([[c-q,0],[c,q]])
                            elif vx==c: polygon.extend([[c,c-q],[c-q,c]])
                            else: polygon.extend([[q,c],[0,c-q]])
                        else: polygon.append([vx,vy])
                    px=x+margin+(5-col)*cell;py=y+margin+(5-row)*cell
                    polygon=[[round(px+vx,5),round(py+vy,5)] for vx,vy in polygon]
                    black.append(m.CrossSection([polygon]))
        # Interior ID is readable from above; keep away from bevels and hinge.
        if i==0 and s['kind']=='cube':
            solids.append(label(doc['cube_id'][:5],x+3,y+3,t))
            solids.append(label(doc['cube_id'][5:]+' V1',x+3,y+10,t))
        else:
            solids.append(label(f"ID {face['id']:02d} V1",x+2,y+3,t))
    for a,b in (EDGES if s['kind']=='cube' else [(0,1)]):
        ga=np.array(grids[a]);gb=np.array(grids[b]); low=np.minimum(ga,gb)
        x,y=offset+low*p
        if ga[0]!=gb[0]: solids.append(box(x+f-.1,y+1,0,.6,f-2,.2))
        else: solids.append(box(x+1,y+f-.1,0,f-2,.6,.2))
    black=m.CrossSection.batch_boolean(black,m.OpType.Add).extrude(.2);solid=union(solids);white=solid-black
    return black,white


def stl(solid):
    mesh=solid.to_mesh();points=mesh.vert_properties[:,:3];tri=mesh.tri_verts
    out=io.BytesIO();out.write(b'Open Gimbal cube tag; mm'.ljust(80,b'\0'));out.write(struct.pack('<I',len(tri)))
    for indices in tri:
        v=points[indices];n=np.cross(v[1]-v[0],v[2]-v[0]);length=np.linalg.norm(n);n=n/length if length else n
        out.write(struct.pack('<12fH',*n,*v.flatten(),0))
    return out.getvalue()


def three_mf(black,white):
    pieces=[]
    for i,(solid,name) in enumerate([(black,'Black first-layer inlay'),(white,'White shell and hinges')],2):
        mesh=solid.to_mesh()
        vertices=''.join(f'<vertex x="{v[0]:.6f}" y="{v[1]:.6f}" z="{v[2]:.6f}"/>' for v in mesh.vert_properties)
        triangles=''.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a,b,c in mesh.tri_verts)
        pieces.append(f'<object id="{i}" type="model" name="{name}" pid="1" pindex="{i-2}"><mesh><vertices>{vertices}</vertices><triangles>{triangles}</triangles></mesh></object>')
    model='<?xml version="1.0"?><model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><basematerials id="1"><base name="Black" displaycolor="#000000FF"/><base name="White" displaycolor="#FFFFFFFF"/></basematerials>'+''.join(pieces)+'<object id="4" type="model" name="Foldable tag"><components><component objectid="2"/><component objectid="3"/></components></object></resources><build><item objectid="4"/></build></model>'
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',model)
    return buf.getvalue()


def instructions(doc):
    s=doc['spec']
    return f'''OPEN GIMBAL FOLDABLE TAG — {doc['cube_id']}
Prototype geometry; validate the coupon before a cube. Units: mm.

FILES
assembly.3mf is a generic two-part assembly, NOT a Bambu printer profile or sliced job.
black.stl and white.stl share absolute bed coordinates. Import together as ONE
object with two parts; never auto-arrange the parts separately. Keep Z=0.
layout.json records outside-view marker corners and the ideal folded cube frame.
Import layout.json in Motion lab Tracking target to enable six-face cube tracking.

DESIGN
{s['size']} mm nominal outside cube, {s['wall']} mm walls plus .2 mm interior lettering.
.2 mm first layer and layers; .2 mm thick white hinges, .4 mm fold gaps.
45-degree inside bevels clear the folds. Free edges intentionally have small gaps
for pen welding. Fold inward toward the raised labels; patterned bed side outside.
Net footprint {s['extent'][0]:.2f} x {s['extent'][1]:.2f} mm, centered on 256 x 256 bed.
Only diagonal-only black cell contacts have 0.02 mm corner relief.
Black is confined to Z=0..0.2. White fills the rest of that SAME first layer,
then covers the inlay at higher layers. Top-down flat patterns are mirrored;
view the underside to read the normal ArUco codes. Do not mirror in the slicer.

SLICING AND THE SINGLE MANUAL CHANGE
Use a 0.4 mm nozzle, PLA, initial layer .2 mm, all later layers .2 mm.
Disable supports, raft and brim for the coupon. Keep the two parts registered.
Assign black and white to the respective parts. In sliced preview, verify black
prints first on layer 1, followed by white on layer 1, with no later black paths.
There must be exactly ONE black-to-white material transition.
A pause at layer 2 is WRONG. It would print the white first-layer regions black.
The pause/manual change must be at the MATERIAL boundary INSIDE layer 1.
A generic 3MF cannot encode a reliable P1S manual-change procedure. Verify your
installed slicer's manual material-change support and the actual sliced toolchange
before printing. Do not assume virtual filament colors make a non-AMS P1S pause.
If your slicer cannot pause at that boundary, preserve this project and obtain a
reviewed, profile-specific toolchange edit before sending it to the printer.
Do not run two complete jobs with default startup/end code: homing, probing,
purge lines, bed cooldown or independently re-centered parts can spoil registration.
Keep the bed hot and the model untouched during the change. Purge white away from
the part using the printer's supported loading flow. Verify white flow before resume.
This archive intentionally contains no unverified printer G-code.

COUPON ACCEPTANCE
1. Inspect the sliced first layer: black islands, white fill, continuous white hinge.
2. Print coupon; confirm no lifted islands, smeared black or holes at color borders.
3. Check the underside codes using an ArUco DICT_4X4_50 detector. Both must decode.
4. Measure the black marker width: {s['marker_size']:.3f} mm. Check first-layer squish.
5. Fold once to 90 degrees toward the interior labels. Inspect hinge for cracking,
   delamination and springback. These are one-time folds, not working door hinges.
6. Hold square with a jig, pen-weld the free seams, and let cool before measuring.
   Keep welds off the outside marker and white margin. Do not heat/distort faces.
7. If the hinge fails, stop before the full cube and revise/test another coupon.

TRACKING
Keep layout.json with the cube. The interior label identifies its exact parameters.
The ideal geometry is not metrology: measure assembled angles and dimensions.
Do not combine cubes with overlapping marker IDs in one view. Use disjoint six-ID
blocks. Generator defaults to IDs 1..6, avoiding the existing flat ID 0 target.
Coupon uses the first two IDs; remove it before tracking a cube with those IDs.

References:
https://hackaday.com/2022/05/01/bend-your-prints-to-eliminate-supports/
https://eu.store.bambulab.com/products/p1s
'''


def package(data):
    doc=layout(specification(data));black,white=meshes(doc)
    exports=[stl(black),stl(white)]
    for data_stl in exports:
        check=trimesh.load(io.BytesIO(data_stl),file_type='stl')
        if not check.is_watertight or not check.is_winding_consistent or check.volume<=0:
            raise ValueError('Mesh validation failed for these settings. Try the default 50 mm cube, 1 mm walls and ID 1; your current settings are preserved.')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('assembly.3mf',three_mf(black,white))
        z.writestr('black.stl',exports[0]);z.writestr('white.stl',exports[1])
        z.writestr('layout.json',json.dumps(doc,indent=2));z.writestr('PRINT-FIRST.txt',instructions(doc))
    return doc,buf.getvalue()
