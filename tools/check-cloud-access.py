"""No-motion production access check. Creates and removes two disposable Firebase users."""
import json
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = 'openrig-cd7c9'
URL = 'https://openrig-cd7c9-default-rtdb.firebaseio.com/'
IDENTITY = 'https://identitytoolkit.googleapis.com/v1/accounts:'
KEY = 'AIzaSyAQ2vxsLr-md3q-yoyf_4rK6bnsRPcHcYw'
HOSTING = Path(__file__).resolve().parents[1] / 'hosting'

def request(url, method, data=None):
    req = urllib.request.Request(url, method=method, headers={'Content-Type':'application/json'},
                                 data=json.dumps(data).encode() if data is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as e:
        return e.code, None

def admin(action, path, *args):
    subprocess.run(['firebase','database:'+action,path,*args,'--force','--project',PROJECT],
                   cwd=HOSTING, stdout=subprocess.DEVNULL, check=True)

def run():
    users = []
    registered = False
    try:
        for _ in range(2):
            status, u = request(IDENTITY+'signUp?key='+KEY,'POST',{'returnSecureToken':True})
            assert status == 200, 'Anonymous device sign-in unavailable'
            users.append(u)
        uid = users[0]['localId']
        assert uid.isalnum() and len(uid) >= 20
        prefix = 'rigLive/'+uid+'/'
        def check(label, who, method, path, expected, payload=None):
            url = URL+path+'.json'+('?auth='+users[who]['idToken'] if who is not None else '')
            status, _ = request(url, method, payload)
            if status not in expected:
                raise RuntimeError(f'{label} returned {status}, expected {expected}')
            print(f'{label} ({status})')
        record = {'at':{'.sv':'timestamp'},'board':{'rig_id':'0000000000fe'}}
        check('Unpaired device cannot publish',0,'PUT',prefix+'report',[401,403],record)
        admin('set','/rigRegistry/'+uid,'--data','"0000000000fe"')
        registered = True
        check('Paired device publishes own report',0,'PUT',prefix+'report',[200],record)
        check('Paired device reads its own command slot',0,'GET',prefix+'control',[200])
        check('Sibling device cannot read commands',1,'GET',prefix+'control',[401,403])
        check('Sibling device cannot overwrite report',1,'PUT',prefix+'report',[401,403],record)
        check('Device cannot authorize commands',0,'PUT',prefix+'control',[401,403],{'events':'STOP'})
        check('Device cannot enumerate rigs',0,'GET','rigRegistry',[401,403])
        check('Signed-out browser cannot read telemetry',None,'GET',prefix+'report',[401,403])
    finally:
        try:
            if registered:
                admin('remove','/rigRegistry/'+uid)
                admin('remove','/'+prefix+'report')
        finally:
            for user in users:
                status,_=request(IDENTITY+'delete?key='+KEY,'POST',{'idToken':user['idToken']})
                if status != 200: raise RuntimeError('Temporary identity cleanup failed')

if __name__ == '__main__':
    run()
