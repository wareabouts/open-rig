"""Replace exactly the coupon's sole AMS change with an attended manual pause.
Does not communicate with a printer. Rejects unexpected sliced input.
"""
from pathlib import Path
import argparse
import hashlib,json,re,zipfile
parser=argparse.ArgumentParser()
parser.add_argument('--kind',choices=['coupon','cube'],default='coupon')
parser.add_argument('--start-id',type=int,default=1)
args=parser.parse_args()
kind=args.kind
start_id=args.start_id
ROOT=Path(__file__).parent/'output/cube-tags'/(('p1s' if kind=='coupon' else 'p1s-cube') + (f'-ids-{start_id}' if start_id!=1 else ''))
source=ROOT/f'{kind}-sliced-source.3mf'
with zipfile.ZipFile(source) as z:files={n:z.read(n) for n in z.namelist()}
key='Metadata/plate_1.gcode';original=files[key].decode()
start=original.index(';=P1S 20251031=\n')
end=original.index('M621 S1A\n',start)+len('M621 S1A\n')
block=original[start:end]
assert original.count(';=P1S 20251031=\n')==1
assert re.findall(r'^T\d+\s*$',block,re.M)==['T1']
assert original[:start].count('; CHANGE_LAYER\n')==1
assert original[end:].count('; CHANGE_LAYER\n')==5
assert 'G1 Z3.2 F1200' in block and 'G1 E-2 F1800' in block
resume=original[end:end+500]
assert 'G1 Z.2\n' in resume and 'G1 E2 F1800\n' in resume
before_unretract=resume[:resume.index('G1 E2 F1800\n')]
assert not re.search(r'^G[0123]\s.*\bE[-.\d]',before_unretract,re.M)
assert ';VT0 H-1' in original[:start]
# Coordinates and wipe movements follow the installed P1S template. The pause
# command is exactly the installed P1S machine_pause_gcode. No AMS tool selection.
manual='''; OPEN_GIMBAL_MANUAL_SWAP_BEGIN
; Layer 1: black complete. Swap external spool to WHITE while paused.
; Keep bed hot and model untouched. Purge until clean white BEFORE resuming.
M400
G90
M83
G1 Z3.2 F1200
G1 X70 F12000
G1 Y245 F12000
M106 P1 S0
M106 P2 S0
M400 U1
; Resume only after loading and purging white with the printer controls.
G90
M83
M109 S220
G1 Z3.2 F1200
G1 X70 Y245 F12000
G1 Y265 F3000
G92 E0
G1 E20 F180
M400
G92 E0
G1 E-2 F1800
M106 P1 S255
M400 S3
G1 X70 F5000
G1 X90 F3000
G1 Y255 F4000
G1 X105 F5000
G1 Y265 F5000
G1 X70 F10000
G1 X100 F5000
G1 X70 F10000
G1 X100 F5000
G1 X70 F10000
G1 X80 F15000
G1 X60
G1 X80
G1 X60
G1 X80
G1 X100 F5000
G1 X165 F15000
G1 Y256
M400
G1 Z3.2 F3000
M204 S500
;VT1 H-1
; OPEN_GIMBAL_MANUAL_SWAP_END
'''
result=original[:start]+manual+original[end:]
result=f'; OPEN GIMBAL P1S {kind.upper()}: EXTERNAL SPOOL / MANUAL BLACK TO WHITE\n; POSTPROCESSED: DO NOT RE-SLICE THIS FILE. Pause duration not in estimate.\n'+result
assert len(re.findall(r'^M400 U1\s*$',result,re.M))==1
assert not re.search(r'^T1\s*$',result,re.M)
assert result.count('; CHANGE_LAYER\n')==6
files[key]=result.encode();files['Metadata/plate_1.gcode.md5']=hashlib.md5(files[key]).hexdigest().upper().encode()
# Match Bambu's SkipModel sliced-job export: retain plate metadata and G-code,
# but omit geometry, build items, object configuration and assembly instances.
model=files['3D/3dmodel.model'].decode()
model=re.sub(r'<resources\b[^>]*>.*?</resources>', '<resources/>', model, flags=re.S)
model=re.sub(r'<build\b[^>]*>.*?</build>', '<build/>', model, flags=re.S)
files['3D/3dmodel.model']=model.encode()
for name in list(files):
 if name.startswith('3D/Objects/') or name.startswith('3D/_rels/'):
  del files[name]
metadata=files['Metadata/model_settings.config'].decode()
for tag in ('object','model_instance','assemble'):
 metadata=re.sub(r'<'+tag+r'\b[^>]*>.*?</'+tag+'>', '', metadata, flags=re.S)
files['Metadata/model_settings.config']=metadata.encode()
files['Metadata/slice_info.config']=files['Metadata/slice_info.config'].replace(b'key="pause_count" value="0"', b'key="pause_count" value="1"')
# The output is a sliced job, not a source project; machine code is authoritative.
with zipfile.ZipFile(ROOT/f'{kind}-P1S-MANUAL.gcode.3mf','w',zipfile.ZIP_DEFLATED) as z:
 for n,b in files.items():z.writestr(n,b)
(ROOT/f'{kind}-P1S-MANUAL.gcode').write_text(result)
audit=dict(source_sha256=hashlib.sha256(original.encode()).hexdigest(),output_sha256=hashlib.sha256(result.encode()).hexdigest(),
    layer_count=6,pause_count=1,pause_layer=1,swap='black -> white',
    source_toolchanges=1,ams_change_block_removed=True,remaining_real_T1_commands=0,
    xy_paths_outside_change_preserved=True,restore_z_mm=.2,restore_retraction_mm=2,
    printer='P1S 0.4',plate='Textured PEI',nozzle_c=220,bed_c=60,
    status='Statically checked; swap sequence physically validated on coupon. This regenerated print remains untested.')
(ROOT/'print-audit.json').write_text(json.dumps(audit,indent=2))
print(json.dumps(audit,indent=2))
