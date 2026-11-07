"""Inspect captured HCI/ATT events around a journal timeout.
PacketLogger's file clock here stores local wall time as UTC; align +7h to journal.
"""
import json,struct,datetime,sys
from pathlib import Path
p=Path(sys.argv[3] if len(sys.argv)>3 else 'runs/horizontal-wide-hci-0.pklg');b=p.read_bytes();o=0
start=float(sys.argv[1]);end=start+float(sys.argv[2] if len(sys.argv)>2 else 3)
while o+13<=len(b):
 n,sec,usec=struct.unpack_from('>III',b,o)
 if n<9 or o+4+n>len(b):break
 typ=b[o+12];d=b[o+13:o+4+n];o+=4+n;t=sec+usec/1e6+25200
 if not start<=t<=end:continue
 if typ in (2,3) and len(d)>=9:
  handle=int.from_bytes(d[:2],'little')&0xfff;cid=int.from_bytes(d[6:8],'little')
  if cid==4:print(datetime.datetime.fromtimestamp(t,datetime.timezone.utc).isoformat(), 'send' if typ==2 else 'recv',hex(handle),'ATT',d[8:].hex())
 elif typ in (0,1) and (d[:1]==b'\x05' or d[:2]==b'\x06\x04'):print('HCI',typ,d.hex())
