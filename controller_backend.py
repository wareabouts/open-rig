"""BLE session and bounded motion, independent of HTTP and browser controls."""
import asyncio
import math
import secrets
from datetime import datetime, timezone
from gimbal_status import DEVICE, SERVICE, WRITE, NOTIFY, STATUS_QUERY, Frames, Journal, mac_device, status
from gimbal_motion import velocity, position_probe
from gimbal_telemetry import query, decode, READ_QUERIES
from pan_position import PanPositioner
from pan_mapping import PanMap

class Controller:
    HEARTBEAT_TIMEOUT = 0.35
    HOLD_LIMIT = 10.0

    def __init__(self):
        self.client = None
        self.tx = None
        self.connected = False
        self.motion = None
        self.live_id = None
        self.live_value = 0
        self.live_tilt = 0
        self.live_roll = 0
        self.live_sequence = -1
        self.live_seen = 0.0
        self.stop_event = asyncio.Event()
        self.lock = asyncio.Lock()
        self.events = []
        self.error = None
        self.phase = 'disconnected'
        self.journal = Journal()
        self.mode = None
        self.telemetry = {}
        self.read_waiters = {}
        self.diagnostics = {}
        self.restore_mode = None
        self.tracking_observation = None
        self.positioner = PanPositioner(self)
        self.log('info', 'Controller started. Connect to the gimbal to begin.')

    def log(self, level, message, **details):
        event = dict(id=len(self.events)+1, time=datetime.now(timezone.utc).isoformat(), level=level, message=message, **details)
        self.events.append(event)
        self.journal.add('ui', **event)
        print(f'{level.upper()}: {message}', flush=True)

    def snapshot(self):
        try:pan_map=PanMap.load().doc
        except (ValueError,OSError,KeyError):pan_map=None
        pan_maps={}
        for profile in ('vertical','horizontal'):
            try:pan_maps[profile]=PanMap.load(profile).doc
            except (ValueError,OSError,KeyError):pass
        return dict(pan_maps=pan_maps,pan_map=pan_map,diagnostics=self.diagnostics,position=self.positioner.result, telemetry=self.telemetry, connected=self.connected, phase=self.phase, mode=self.mode, error=self.error,
                    moving=bool(self.motion and not self.motion.done()), events=self.events[-150:],
                    log_path=str(self.journal.path), live_id=self.live_id, limits=dict(speed=50, duration=0.5, hold=self.HOLD_LIMIT, heartbeat=self.HEARTBEAT_TIMEOUT),
                    capabilities=dict(pan=True, tilt=True, roll=True, easing=True, timeline_axes=["pan"]))

    async def write(self, data, response=True):
        began = asyncio.get_running_loop().time()
        self.journal.add('write_attempt', hex=data.hex(), response=response)
        try:
            await asyncio.wait_for(self.client.write_gatt_char(self.tx, data, response=response), 0.5)
        except Exception as exc:
            elapsed = asyncio.get_running_loop().time() - began
            self.journal.add('write_failed', hex=data.hex(), response=response,
                             elapsed_seconds=elapsed, error_type=type(exc).__name__,
                             error=str(exc), ble_connected=bool(self.client.is_connected), phase=self.phase)
            if isinstance(exc, asyncio.TimeoutError):
                raise RuntimeError('Bluetooth write was not acknowledged within 500 ms. Motion is stopping; reconnect before retrying.') from exc
            raise
        self.journal.add('write_completed', hex=data.hex(), response=response,
                         elapsed_seconds=asyncio.get_running_loop().time() - began)

    async def connect(self):
        async with self.lock:
            if self.connected:
                return
            if self.client and self.client.is_connected:
                self.phase = 'disconnecting'
                await asyncio.wait_for(self.client.disconnect(), 5)
            self.phase = 'connecting'
            self.error = None
            self.log('info', 'Connecting to SX3S-B4R2WR…')
            from bleak import BleakClient
            try:
                target = await mac_device(DEVICE, self.journal)
                loop = asyncio.get_running_loop()
                def disconnected(client):
                    if client is self.client:
                        loop.call_soon_threadsafe(self.lost_connection)
                self.client = BleakClient(target, timeout=20, disconnected_callback=disconnected)
                await asyncio.wait_for(self.client.connect(), 30)
                service = self.client.services.get_service(SERVICE)
                if service is None:
                    raise RuntimeError('Expected FFE0 service was not found')
                self.tx = next(c for c in service.characteristics if c.uuid == WRITE)
                rx = next(c for c in service.characteristics if c.uuid == NOTIFY)
                if 'write' not in self.tx.properties or 'notify' not in rx.properties:
                    raise RuntimeError('Expected Bluetooth characteristics are unavailable')
                frames, queue = Frames(), asyncio.Queue()
                def received(_, data):
                    self.journal.add('notification', hex=bytes(data).hex())
                    for frame in frames.feed(data):
                        decoded = decode(frame)
                        decoded["received_at"] = datetime.now(timezone.utc).isoformat()
                        self.journal.add('decoded_frame', **decoded)
                        if frame[5] in READ_QUERIES.values():
                            key = f'{frame[5]:02x}' + (f':{frame[6]:02x}' if frame[5] in (0x9a,0xd2) and len(frame)>8 else '')
                            self.telemetry[key] = decoded
                            waiter = self.read_waiters.get((frame[5], frame[6] if len(frame)>8 else None))
                            if waiter is None: waiter = self.read_waiters.get((frame[5], None))
                            if waiter and not waiter.done(): waiter.set_result(decoded)
                        parsed = status(frame)
                        if parsed is not None:
                            queue.put_nowait(parsed)
                await asyncio.wait_for(self.client.start_notify(rx, received), 5)
                await self.write(STATUS_QUERY)
                result = await asyncio.wait_for(queue.get(), 5)
                self.mode = result['candidate_mode_code']
                self.connected = True
                self.phase = 'ready'
                self.log('info', f'Connected. Status received, mode code {self.mode}.')
            except Exception as exc:
                self.error = f'Connection failed: {exc}. Close Hohem Joy, power-cycle the gimbal, then click Connect again.'
                self.log('error', self.error)
                self.connected = False
                self.phase = 'disconnected'
                if self.client and self.client.is_connected:
                    await asyncio.wait_for(self.client.disconnect(), 5)
                raise RuntimeError(self.error) from exc

    async def read_state(self):
        key=(0x84,None)
        future=asyncio.get_running_loop().create_future()
        self.read_waiters[key]=future
        try:
            await self.write(query('running_state'))
            return await asyncio.wait_for(future,.4)
        except asyncio.TimeoutError as exc:
            raise RuntimeError('Encoder feedback timed out. Stop and reconnect before retrying.') from exc
        finally:self.read_waiters.pop(key,None)

    async def read_pan(self):
        async with self.lock:
            if not self.connected or self.phase != 'ready':
                raise ValueError('Connect and wait for Ready before reading the pose.')
            await self.read_state()

    async def read_settings(self):
        key=(0x57,None)
        future=asyncio.get_running_loop().create_future()
        self.read_waiters[key]=future
        try:
            await self.write(STATUS_QUERY)
            result=await asyncio.wait_for(future, 1.5)
            return bytes.fromhex(result['payload_hex'])
        finally:
            self.read_waiters.pop(key,None)

    @staticmethod
    def mode_packet(settings, mode):
        if len(settings)!=16 or mode not in (0,1,2,3):
            raise ValueError('A fresh 16-byte settings response and a known mode are required.')
        body=bytes((10,0,0,0x7c,0,int(settings[13]==1),mode,settings[15]))
        return bytes((0xaa,0x55))+body+bytes((sum(body)&255,255))

    async def restore_test_mode(self):
        if self.restore_mode is not None:
            original=self.restore_mode
            await self.write(self.mode_packet(original,original[14]))
            restored=await self.read_settings()
            if restored != original:
                raise RuntimeError('Mode restore did not reproduce the original settings. Read diagnostics before continuing.')
            self.restore_mode=None
            self.mode=restored[14]
            self.log('info', f'Restored original mode {self.mode}; full settings match.')

    async def read_diagnostics(self):
        async with self.lock:
            if not self.connected or self.phase != 'ready':
                raise ValueError('Connect and wait for Ready before reading diagnostics.')
            for name, opcode in READ_QUERIES.items():
                future = asyncio.get_running_loop().create_future()
                packet = query(name)
                key = (opcode, packet[6] if len(packet)>8 else None)
                self.read_waiters[key] = future
                self.diagnostics[name]={'status':'reading'}
                try:
                    await self.write(packet)
                    result = await asyncio.wait_for(future, 1.5)
                    self.diagnostics[name]={'status':'received','result':result}
                    self.log('info', f'{name}: response received. See Device readback for fields.', diagnostic=name, result=result)
                except asyncio.TimeoutError:
                    self.diagnostics[name]={'status':'no response','message':'No reply in 1.5 s. May be unsupported; retry diagnostics after reconnecting.'}
                    self.log('info', f'{name}: no matching response within 1.5 seconds. This query may be unsupported.')
                finally:
                    self.read_waiters.pop(key, None)

    def lost_connection(self):
        unexpected = self.phase != 'disconnecting'
        self.connected = False
        self.live_id = None
        self.stop_event.set()
        self.phase = 'disconnected'
        if unexpected:
            self.error = 'Bluetooth disconnected. If movement continues, power off the gimbal. Close Hohem Joy and reconnect before retrying.'
            self.log('error', self.error)

    @staticmethod
    def validate(command):
        if command.get('axis') != 'pan':
            raise ValueError('Only pan is enabled. Tilt and roll still need testing.')
        speed, duration = command.get('speed'), command.get('duration')
        if type(speed) is not int or not 1 <= abs(speed) <= 50:
            raise ValueError('Pan speed must be a whole number from -50 to 50, excluding zero.')
        if type(duration) not in (int, float) or not math.isfinite(duration) or not 0 < duration <= .5:
            raise ValueError('Duration must be greater than zero and no more than 0.5 seconds.')
        return speed, duration

    async def move(self, command):
        speed, duration = self.validate(command)
        async with self.lock:
            if not self.connected:
                raise ValueError('Connect to the gimbal before moving.')
            if self.motion and not self.motion.done():
                raise ValueError('A pulse is still running or stopping. Wait for Ready before trying again.')
            self.error = None
            self.stop_event = asyncio.Event()
            self.phase = 'moving'
            self.motion = asyncio.create_task(self.run_motion(speed, duration))

    async def probe_position(self, command):
        packet = position_probe(command.get('direction'))
        async with self.lock:
            if not self.connected or self.phase != 'ready' or (self.motion and not self.motion.done()):
                raise ValueError('Connect and wait for Ready before a position probe.')
            self.stop_event = asyncio.Event()
            self.phase = 'moving'
            self.error = None
            async def probe():
                try:
                    await self.write(velocity(0))
                    self.log('info', f'Position probe {command["direction"]:+d} degree requested; on-device completion.', direction=command['direction'])
                    await self.write(packet)
                    for _ in range(10):
                        await self.write(query('running_state'))
                        if self.stop_event.is_set(): break
                        await asyncio.sleep(.2)
                except Exception as exc:
                    self.error = f'Position probe failed: {exc}. Disconnect and reconnect before retrying.'
                    self.log('error', self.error)
                finally:
                    try: await self.zeros()
                    except Exception as exc: self.error = str(exc)
                    self.phase = 'error' if self.error else 'ready'
            self.motion = asyncio.create_task(probe())

    async def start_live(self, command=None):
        guarded=(command or {}).get("guarded",False) is True
        test_mode=(command or {}).get("test_mode", "current")
        if test_mode not in ("current", "pan_follow"):
            raise ValueError("Unsupported test mode.")
        opcode = (command or {}).get("opcode", "67")
        if opcode not in ("67", "68", "6e"):
            raise ValueError("Unsupported motion command.")
        opcode = int(opcode,16)
        telemetry = (command or {}).get("telemetry", False) is True
        profile = (command or {}).get("profile", "legacy")
        if profile not in ("legacy", "deadline_ack", "deadline_no_ack"):
            raise ValueError("Unknown cadence profile. Choose one of the listed test profiles.")
        if profile == "deadline_no_ack" and "write-without-response" not in self.tx.properties:
            raise ValueError("This characteristic does not support writes without response.")
        async with self.lock:
            if not self.connected or self.phase != 'ready':
                raise ValueError('Connect and wait for Ready before starting a hold.')
            if self.motion and not self.motion.done():
                raise ValueError('Movement is still stopping. Release and try again when Ready.')
            if test_mode == 'pan_follow':
                original=await self.read_settings()
                self.restore_mode=original
                try:
                    await self.write(self.mode_packet(original,0))
                    actual=await self.read_settings()
                    expected=bytearray(original);expected[14]=0
                    if actual!=bytes(expected): raise RuntimeError('Mode readback changed unexpected settings.')
                    self.mode=0
                    self.log('info','Pan Follow test mode verified. Original settings will be restored after this hold.')
                except Exception:
                    await self.restore_test_mode()
                    raise
            self.live_guarded=guarded
            self.live_camera_required=(command or {}).get("require_camera",True) is not False
            self.live_origin=None
            if guarded:
                if self.live_camera_required:self.camera_guard()
                self.live_origin=(await self.read_state())["encoder_deg"]
            self.live_roll=0
            self.live_id = secrets.token_urlsafe(24)
            self.live_value = 0
            self.live_tilt = 0
            self.live_sequence = -1
            self.live_seen = asyncio.get_running_loop().time()
            self.stop_event = asyncio.Event()
            self.error = None
            self.phase = 'moving'
            self.motion = asyncio.create_task(self.run_motion(0, self.HOLD_LIMIT, live=True, profile=profile, opcode=opcode, telemetry=telemetry))
            self.log('info', f'Live pan/tilt hold started. Profile {profile}; maximum 10 seconds.', profile=profile, opcode=f"{opcode:02x}", telemetry=telemetry)

    async def update_live(self, command):
        if not self.live_id or command.get('id') != self.live_id or self.stop_event.is_set():
            raise ValueError('This hold has ended. Release the joystick and start a new drag.')
        value, sequence = command.get('value'), command.get('sequence')
        tilt = command.get('tilt', 0)
        roll = command.get('roll', 0)
        if type(roll) is not int or not -50<=roll<=50:raise ValueError('Roll control must be within ±50.')
        if roll and not getattr(self,'live_guarded',False):raise ValueError('Roll holds require encoder guards.')
        if type(tilt) is not int or not -50 <= tilt <= 50:
            raise ValueError('Tilt control value must be a whole number between -50 and 50.')
        if type(value) is not int or not -50 <= value <= 50:
            raise ValueError('Control value must be a whole number between -50 and 50.')
        if type(sequence) is not int or sequence <= self.live_sequence:
            raise ValueError('Stale joystick update rejected. Release and start a new drag.')
        now = asyncio.get_running_loop().time()
        if now - self.live_seen >= self.HEARTBEAT_TIMEOUT:
            self.stop_event.set()
            self.live_id = None
            raise ValueError('Heartbeat expired. Release and start a new drag.')
        if value != self.live_value or tilt != self.live_tilt:
            self.log('info', f'Live control pan {value:+d}, tilt {tilt:+d}.', value=value, tilt=tilt)
        self.live_tilt = tilt
        self.live_roll = roll
        self.live_sequence, self.live_value, self.live_seen = sequence, value, now

    def camera_guard(self):
        observation=self.tracking_observation
        if not observation or not observation['pose'].get('valid') or asyncio.get_running_loop().time()-observation['time']>.6:
            raise RuntimeError('Camera tracking is stale or lost. Face the marker toward the camera and start tracking before moving.')

    async def zeros(self, opcode=0x67):
        success = 0
        for _ in range(5):
            try:
                await self.write(velocity(0, opcode=opcode))
                success += 1
            except Exception as exc:
                self.log('error', f'Stop write failed: {str(exc) or type(exc).__name__}')
            await asyncio.sleep(.06)
        if success != 5:
            raise RuntimeError(f'Only {success}/5 stop writes succeeded. If motion continues, power off the gimbal; disconnect and reconnect before retrying.')
        self.log('info', 'Five zero-command writes acknowledged. This confirms Bluetooth receipt, not physical stopping.')

    async def run_motion(self, speed, duration, live=False, profile="legacy", opcode=0x67, telemetry=False):
        if not live:
            self.log('info', f'Pan {speed:+d} for {duration:.2f}s requested.', axis='pan', speed=speed, duration=duration)
        failure = None
        deadline = asyncio.get_running_loop().time() + duration
        try:
            await self.write(velocity(0, opcode=opcode))
            last_read = 0
            deadline = asyncio.get_running_loop().time() + duration
            next_write = asyncio.get_running_loop().time()
            while not self.stop_event.is_set() and asyncio.get_running_loop().time() < deadline:
                if live:
                    if asyncio.get_running_loop().time() - self.live_seen >= self.HEARTBEAT_TIMEOUT:
                        self.log('error', 'Heartbeat timeout. Stopping; release and start a new drag.')
                        break
                    speed = self.live_value
                if live and getattr(self,'live_guarded',False):
                    if self.live_camera_required:self.camera_guard()
                    reading=await self.read_state()
                    from pan_position import angle_delta
                    if reading.get('overload_raw',0):raise RuntimeError('Motor overload reported. Check mount balance before retrying.')
                    if any(abs(angle_delta(reading['encoder_deg'][a],self.live_origin[a]))>(10 if a=='pan' else 4) for a in self.live_origin):
                        raise RuntimeError('Travel limit reached for this hold. Release and begin a new short move.')
                    if self.stop_event.is_set():break
                packet = velocity(speed, self.live_tilt if live else 0, opcode=opcode, roll=self.live_roll if live else 0)
                if profile == "deadline_no_ack":
                    await self.write(packet, response=False)
                else:
                    await self.write(packet)
                now = asyncio.get_running_loop().time()
                if telemetry and now-last_read >= .3:
                    await self.write(query('running_state'), response=False)
                    last_read = now
                now = asyncio.get_running_loop().time()
                next_write = max(next_write + .06, now) if profile != "legacy" else now + .06
                delay = max(0, min(next_write, deadline) - now)
                try:
                    await asyncio.wait_for(self.stop_event.wait(), delay)
                except asyncio.TimeoutError:
                    pass
        except Exception as exc:
            failure = str(exc)
        finally:
            if live:
                self.live_id = None
                if asyncio.get_running_loop().time() >= deadline:
                    self.log('info', '10-second hold limit reached. Release and start a new drag.')
            self.phase = 'stopping'
            try:
                await self.zeros(opcode)
                if opcode != 0x67:
                    await self.zeros()
            except Exception as exc:
                failure = str(exc)
            try:
                await self.restore_test_mode()
            except Exception as exc:
                failure = f'{failure or ""} Original mode restoration failed: {exc}'
            if failure:
                self.error = f'Motion interrupted: {failure}. If the gimbal keeps moving, power it off. Disconnect and reconnect to retry.'
                self.log('error', self.error)
                self.phase = 'error'
                self.connected = False
            else:
                self.phase = 'ready' if self.connected else 'disconnected'

    async def stop(self):
        self.live_id = None
        self.stop_event.set()
        async with self.lock:
            self.log('info', 'Stop requested.')
            if self.motion and not self.motion.done():
                await self.motion
            elif self.client and self.client.is_connected:
                try:
                    self.phase = 'stopping'
                    await self.zeros()
                    self.phase = 'ready' if self.connected else 'disconnected'
                except Exception as exc:
                    self.error = str(exc)
                    self.phase = 'error'
                    self.connected = False
                    raise

    async def disconnect(self):
        await self.stop()
        async with self.lock:
            self.phase = 'disconnecting'
            if self.client and self.client.is_connected:
                await asyncio.wait_for(self.client.disconnect(), 5)
            self.connected = False
            self.phase = 'disconnected'
            self.log('info', 'Disconnected.')
