from threading import RLock
from time import time
from unittest import TestCase
from unittest.mock import Mock

from hosted_rig import SiteRig


class SiteRigTest(TestCase):
    def setUp(self):
        self.b = Mock(lock=RLock(), port=object(), transport='wifi')
        self.site = SiteRig(self.b)
        self.auth = self.site.pair({'host':'test', 'id':'test'})

    def request(self, path, body, at=None):
        return self.site.request(dict(self.auth, path=path, body=body, at=at or time()*1000))

    def test_scoped_commands(self):
        self.request('/api/action', {'action':'heartbeat'})
        self.b.action.assert_called_once_with('heartbeat')
        for path,body in [('/api/base',{'kind':'configure'}),('/api/provision_wifi',{}),
                          ('/api/action',{'action':'pan_left'})]:
            with self.assertRaises(ValueError):
                self.request(path, body)
        with self.assertRaises(ValueError):
            self.request('/api/base',{'kind':'start','action':'stop'},1)
        self.request('/api/base',{'kind':'stop'},1)
        self.b.base_remote.action.assert_called_once_with({'kind':'stop'})

    def test_no_access_without_matching_session_and_socket(self):
        with self.assertRaises(ValueError):
            self.site.request({'path':'disconnect'})
        self.b.port = object()
        with self.assertRaises(ValueError):
            self.request('disconnect', {})
        self.b.disconnect.assert_not_called()

    def test_delayed_release_reaches_matching_gesture_guard(self):
        for path, method in [('/api/base',self.b.base_remote.action),('/api/joystick',self.b.joystick)]:
            end={'kind':'end','gesture':'old-gesture'}
            self.request(path,end,1)
            method.assert_called_with(end)
            with self.assertRaises(ValueError): self.request(path,dict(end,kind='update'),1)
