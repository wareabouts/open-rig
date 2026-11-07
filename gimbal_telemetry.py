"""Read-only SDK queries and tentative X3 SE telemetry layout.

Offsets are traced in PROTOCOL-READBACK.md. Values remain device reports,
not calibrated ground truth. Unsupported/short responses retain raw bytes.
"""
import struct

READ_QUERIES = {'running_state':0x84, 'ble_version':0x34, 'gimbal_version':0x35, 'charge_status':0x49, 'ble_version_v2':0x34, 'product_info':0x53, 'product_date':0x54}

EXTRA_QUERIES = {
    'follow_parameters':'aa55060000565cff',
    'settings':'aa55060000575dff',
    'follow_speed':'aa551200009a070000000000000000000000b3ff',
    'custom_follow_speed':'aa551200009a0d0000000000000000000000b9ff',
    'motor_force':'aa550c00009a0c0000000000b2ff',
    'accelerometer_offset':'aa551200009a010000000000000000000000adff',
    'encoder_offset':'aa551200009a030000000000000000000000afff',
    'tone':'aa551200009a090000000000000000000000b5ff',
    'ab_seconds':'aa55100000d203000000000000000000e5ff',
    'ab_minutes':'aa55100000d201000000000000000000e3ff',
    'inception':'aa550e0000c10300000000000000d2ff',
    'sensor_control':'aa55100000c301000000000000000000d4ff',
}
# Named read builders at 0x1511c0–0x1513ac: selector plus eleven zeros.
for name,selector in [('remote_parameters',0),('remote_version',1),('remote_name',2),('remote_serial',3),('remote_state',11)]:
    body=bytes([18,0,0,0xcb,selector])+bytes(11)
    EXTRA_QUERIES[name]=(b'\xaa\x55'+body+bytes([sum(body)&255,255])).hex()

READ_QUERIES.update({name:bytes.fromhex(frame)[5] for name,frame in EXTRA_QUERIES.items()})

def query(name):
    if name in EXTRA_QUERIES: return bytes.fromhex(EXTRA_QUERIES[name])
    if name=='ble_version_v2': return bytes.fromhex('aa5507000034013cff')
    opcode=READ_QUERIES[name]
    return bytes((0xaa,0x55,6,0,0,opcode,(6+opcode)&255,255))

def decode(frame):
    opcode=frame[5];payload=frame[6:-2]
    result={'opcode':f'{opcode:02x}','raw_frame':frame.hex(),'payload_hex':payload.hex()}
    if opcode==0x35 and len(payload)>=8:
        result['gimbal_version']=payload[:8].decode('ascii',errors='replace')
    if opcode==0x34 and len(payload)==6:
        result['legacy_ble_version']='%d.%03d.%03d'%tuple(payload[3:6])
    if opcode==0x34 and len(payload)==7 and payload[0]==1:
        result['ble_version_v2']='%d.%03d.%03d'%tuple(payload[4:7])
    if opcode==0x57 and len(payload)>=16:
        result['settings_raw']=dict(pan_direction=payload[0],pan_speed=payload[1],tilt_direction=payload[2],tilt_speed=payload[3],
            preserved_byte4=payload[4],motor_force_raw=payload[5],preserved_byte6=payload[6],auto_roll_turn_raw=payload[7],
            activation_sequence_hex=payload[8:12].hex(),unassigned_byte12=payload[12],rocker_left_right_selection=payload[13],work_mode=payload[14],follow_speed_mode=payload[15])
        result['x3se_motor_force_index']=payload[5] if payload[5]<3 else 1
        result['auto_roll_turn_enabled']=payload[7]>=2
    if opcode==0x9a and payload:
        result['subcommand']=payload[0]
        if len(payload)>=4 and payload[0] in (1,3):
            result['offsets_axis_order_unverified']=[(x-100)/20 for x in payload[1:4]]
        if len(payload)>=4 and payload[0]==7:
            result['follow_speed_raw']=dict(zip(('tilt','pan','roll'),payload[1:4]))
        if len(payload)>=6 and payload[0]==12:
            result['motor_force_raw']=dict(zip(('tilt','roll','pan'),payload[1:4]))
            result['auto_state_raw']=payload[4]
        if len(payload)>=6 and payload[0]==13:
            result['custom_follow_raw']=dict(zip(('pan','tilt','roll','mode','custom'),payload[1:6]))
        if len(payload)>=2 and payload[0]==9: result['tone_raw']=payload[1]
    if opcode==0xd2 and len(payload)>=3:
        result['subcommand']=payload[0]
        if payload[0] in (1,2): result['ab_seconds']=payload[1]*60
        if payload[0] in (3,4): result['ab_seconds']=int.from_bytes(payload[1:3],'big')
    if opcode==0xc1 and len(payload)>=3:
        result['inception_speed_raw']=payload[1];result['inception_time_raw']=payload[2]
    if opcode==0xc3 and len(payload)>=7:
        result['sensor_control_raw']=dict(orientation=payload[1]>>4,tilt_sensitivity=payload[1]&15,roll_sensitivity=payload[2],pan_sensitivity=payload[3],tilt_enabled=payload[4]&15,tilt_speed=payload[4]>>4,roll_enabled=payload[5]&15,roll_speed=payload[5]>>4,pan_enabled=payload[6]&15,pan_speed=payload[6]>>4)
    if opcode==0x84 and len(payload)>=12:
        values=struct.unpack('>6h',payload[:12])
        result['gyro_deg']=dict(zip(('tilt','roll','pan'),[v/10 for v in values[:3]]))
        result['encoder_deg']=dict(zip(('tilt','roll','pan'),[v/10 for v in values[3:]]))
        if len(frame)>=36:
            result.update(ai_state_raw=payload[15]//10,orientation_quadrant_deg_unverified=(payload[15]%10)*90,orientation_packed_raw=payload[15],unknown_tail_hex=payload[24:].hex(),remote_flags_raw=payload[23],work_mode_raw=payload[16], motor_torque_raw=dict(zip(("tilt","roll","pan"),payload[12:15])), voltage=int.from_bytes(payload[17:19],'big')/1000,
                battery_total_bars=payload[19]&15,battery_filled_bars=payload[20]&15,
                charging=bool(payload[20]&128),sleep_raw=payload[21],
                overload_raw=payload[22],remote_connected=bool(payload[23]&128))
    if opcode==0xcb and payload:
        result['subcommand']=payload[0]
        if payload[0]==1 and len(payload)>=7:
            result['remote_version_1']='%d.%03d.%03d'%tuple(payload[1:4])
            result['remote_version_2']='%d.%03d.%03d'%tuple(payload[4:7])
        if payload[0] in (2,3):result['remote_name' if payload[0]==2 else 'remote_serial']=payload[1:].rstrip(b'\0').decode('ascii',errors='replace')
    if opcode==0x54 and len(payload)>=8 and payload[:8].isdigit():
        result['production_date']=payload[:4].decode()+'-'+payload[4:6].decode()+'-'+payload[6:8].decode()
        result['serial_code_ascii']=payload[8:].rstrip(b'\0').decode('ascii',errors='replace')
    if opcode in (0x53,0x54):
        result['identity_ascii']=payload.rstrip(b'\0').decode('ascii',errors='replace')
    if opcode==0x49 and len(payload)>=4:
        result['charge_status_raw']=list(payload[:2]);result['voltage']=int.from_bytes(payload[2:4],'big')/1000
    if opcode==0x6c and len(payload)>=2:
        result['angle_control_flags_raw']=list(payload[:2])
        result['sdk_result_enum']=1+(payload[0]==1)+2*(payload[1]==1)
    return result
