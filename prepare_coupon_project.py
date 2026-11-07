"""Prepare a separate Bambu Studio source project from the UI-saved coupon."""
import argparse
import json
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).parent
source=ROOT/'output/cube-tags/coupon/coupon-preparation.3mf'
parser=argparse.ArgumentParser()
parser.add_argument('--kind',choices=['coupon','cube'],default='coupon')
parser.add_argument('--start-id',type=int,default=1)
args=parser.parse_args()
kind=args.kind
start_id=args.start_id
output=ROOT/'output/cube-tags'/(('p1s' if kind=='coupon' else 'p1s-cube') + (f'-ids-{start_id}' if start_id!=1 else ''))
output.mkdir(exist_ok=True)
target=output/f'{kind}-source.3mf'
with zipfile.ZipFile(source) as z: files={n:z.read(n) for n in z.namelist()}
d=json.loads(files['Metadata/project_settings.config'])
d.update(layer_height='0.2',initial_layer_print_height='0.2',initial_layer_line_width='0.42',
         first_layer_print_sequence=['1','2'],
         elefant_foot_compensation='0',brim_type='no_brim',skirt_loops='0',enable_support='0',raft_layers='0',
         enable_prime_tower='0',enable_arc_fitting='0',wall_generator='arachne',
         initial_layer_speed='20',initial_layer_infill_speed='25',outer_wall_speed='40',inner_wall_speed='50',
         top_surface_speed='30',internal_solid_infill_speed='50',infill_direction='0',
         sparse_infill_density='15%',sparse_infill_pattern='rectilinear',top_shell_layers='5',bottom_shell_layers='5',filament_colour=['#000000','#FFFFFF'],
         filament_settings_id=['Coupon ordinary PLA black','Coupon ordinary PLA white'],
         filament_type=['PLA','PLA'],filament_max_volumetric_speed=['8']*4,
         nozzle_temperature=['220']*4,nozzle_temperature_initial_layer=['220']*4,
         textured_plate_temp=['60']*2,textured_plate_temp_initial_layer=['60']*2,
         filament_flow_ratio=['0.98']*4,filament_scarf_seam_type=['none']*2,
         reduce_crossing_wall='1',timelapse_type='0')
d['different_settings_to_system']=[';'.join(d.keys())]*4
files['Metadata/project_settings.config']=json.dumps(d,indent=2).encode()
r=ET.fromstring(files['Metadata/model_settings.config'])
for part in r.findall('./object/part'):
 num=part.attrib['id'];ET.SubElement(part,'metadata',key='extruder',value=num)
 part.find("metadata[@key='name']").set('value','BLACK first layer only' if num=='1' else 'WHITE fill shell hinges')
files['Metadata/model_settings.config']=ET.tostring(r,encoding='utf-8',xml_declaration=True)
# Replace the UI-saved template's geometry with the current generator output.
# Native component transforms center each mesh; retain those exact transforms.
from cube_tags import layout, specification, meshes
ns={'m':'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
ET.register_namespace('',ns['m'])
ET.register_namespace('p','http://schemas.microsoft.com/3dmanufacturing/production/2015/06')
ET.register_namespace('BambuStudio','http://schemas.bambulab.com/package/2021')
main=ET.fromstring(files['3D/3dmodel.model'])
parts=ET.fromstring(files['3D/Objects/object_1.model'])
for component,solid in zip(main.findall('.//m:component',ns),meshes(layout(specification({'kind':kind,'start_id':start_id})))):
 offset=list(map(float,component.attrib['transform'].split()))[-3:]
 obj=parts.find(".//m:object[@id='%s']"%component.attrib['objectid'],ns)
 mesh=obj.find('m:mesh',ns);mesh.clear()
 vertices=ET.SubElement(mesh,'{'+ns['m']+'}vertices')
 triangles=ET.SubElement(mesh,'{'+ns['m']+'}triangles')
 generated=solid.to_mesh()
 for point in generated.vert_properties[:,:3]:
  ET.SubElement(vertices,'{'+ns['m']+'}vertex',**{axis:format(float(value)-origin,'.9f') for axis,value,origin in zip('xyz',point,offset)})
 for a,b,c in generated.tri_verts:
  ET.SubElement(triangles,'{'+ns['m']+'}triangle',v1=str(a),v2=str(b),v3=str(c))
files['3D/Objects/object_1.model']=ET.tostring(parts,encoding='utf-8',xml_declaration=True)
# The slice will be audited for black-before-white rather than assuming color order.
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
 for n,b in files.items():z.writestr(n,b)
print(target)
