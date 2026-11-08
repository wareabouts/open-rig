import io
import time
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from video_receiver import VideoReceiver, jpeg_frames

class VideoTests(unittest.TestCase):
    def test_chunked_frames_and_trailing_garbage(self):
        class Pieces:
            def __init__(self): self.pieces=iter([b'noise\xff',b'\xd8abc\xff',b'\xd9\xff\xd8def\xff\xd9',b''])
            def read(self, _): return next(self.pieces)
        self.assertEqual(list(jpeg_frames(Pieces())), [b'\xff\xd8abc\xff\xd9',b'\xff\xd8def\xff\xd9'])

    def test_stale_frames_are_not_served_and_stop_clears_memory(self):
        receiver=VideoReceiver()
        receiver.frame=b'frame'
        receiver.updated=time.monotonic()
        self.assertEqual(receiver.latest(),b'frame')
        frame,number,age=receiver.preview_frame();self.assertEqual(frame,b'frame');self.assertGreaterEqual(age,0);self.assertLess(age,100)
        receiver.updated-=3
        self.assertEqual(receiver.latest(),b'')
        receiver.stop()
        self.assertEqual(receiver.frame,b'')
        self.assertNotIn('password',receiver.status())

    def test_rejects_nonlocal_destination_before_launch(self):
        receiver=VideoReceiver()
        with patch('video_receiver.local_addresses',return_value=['192.168.1.2']),patch('video_receiver.subprocess.Popen') as launch:
            with self.assertRaises(ValueError): receiver.start('0.0.0.0')
            with self.assertRaises(ValueError): receiver.start('192.168.1.3')
            launch.assert_not_called()

    def test_import_matches_receiver_destination_and_encryption(self):
        receiver=VideoReceiver();receiver.address='192.168.1.2'
        root=ElementTree.fromstring(receiver.stream_settings())
        self.assertEqual(root.findtext('service/servers/server/url'),'srt://192.168.1.2:8890')
        self.assertEqual(root.findtext('service/credentials/password'),receiver.password)
        self.assertEqual(root.find('service/profiles/profile/config').get('codec'),'H264')

class VideoHTTPTests(unittest.TestCase):
    def handler(self, path, token=None):
        from usb_bridge_server import make_handler
        from unittest.mock import Mock
        self.video=Mock();self.video.preview_frame.return_value=(b'frame',12,40)
        cls=make_handler(Mock(),'test-session',8766,self.video)
        handler=cls.__new__(cls)
        handler.path=path;handler.headers={'Host':'127.0.0.1:8766'}
        if token: handler.headers['X-Session-Token']=token
        handler.respond=Mock()
        return handler

    def test_frames_require_token(self):
        for token in (None,'wrong'):
            h=self.handler('/api/video/frame',token);h.do_GET()
            self.assertEqual(h.respond.call_args.args[0],403)
            self.video.preview_frame.assert_not_called()
        h=self.handler('/api/video/frame','test-session');h.do_GET()
        h.respond.assert_called_once_with(200,b'frame','image/jpeg',{'X-Frame-Number':12,'X-Frame-Age-Ms':40})

    def test_stale_frame_has_no_body(self):
        h=self.handler('/api/video/frame','test-session');self.video.preview_frame.return_value=(b'',12,3000);h.do_GET()
        h.respond.assert_called_once_with(204,b'','image/jpeg',{'X-Frame-Number':12,'X-Frame-Age-Ms':3000})

    def test_foreign_origin_cannot_start_receiver(self):
        h=self.handler('/api/video/start','test-session');h.headers['Origin']='https://unrelated.example';h.do_POST()
        self.assertEqual(h.respond.call_args.args[0],403)
        self.video.start.assert_not_called()

class VideoDiagnosticTests(unittest.TestCase):
    def test_receiver_key_survives_restart_with_private_permissions(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'receiver-key'
            first=VideoReceiver(secret_path=path)
            second=VideoReceiver(secret_path=path)
            self.assertEqual(first.password,second.password)
            self.assertEqual(path.stat().st_mode & 0o777,0o600)

    def test_authentication_diagnostic_redacts_key_and_provides_recovery(self):
        from unittest.mock import Mock
        receiver=VideoReceiver()
        proc=Mock();proc.stderr=io.BytesIO(('SRT badsecret passphrase='+receiver.password+'\n').encode())
        receiver.process=proc
        receiver._errors(proc)
        self.assertNotIn(receiver.password,receiver.detail)
        self.assertIn('authentication failed',receiver.error)
        self.assertIn('retry streaming',receiver.error)

    def test_successful_frames_clear_old_auth_failure_before_disconnect(self):
        from unittest.mock import Mock
        receiver=VideoReceiver();receiver.error='SRT authentication failed';receiver.detail='old rejection'
        proc=Mock();proc.stdout=io.BytesIO(b'\xff\xd8frame\xff\xd9');proc.poll.return_value=0
        receiver.process=proc
        receiver._read(proc)
        self.assertEqual(receiver.frames,1)
        self.assertEqual(receiver.detail,'')
        self.assertNotIn('authentication',receiver.error)
        self.assertIn('Stream ended',receiver.error)
