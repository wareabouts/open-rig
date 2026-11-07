"""Read local feedback: python3 bugs.py [--all|--sent|--done ID ...|--json]."""
import argparse
from feedback_store import read_notes, save_note, markdown
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--all',action='store_true')
p.add_argument('--sent',action='store_true')
p.add_argument('--done',nargs='+')
p.add_argument('--json',action='store_true')
a=p.parse_args()
notes=read_notes()
if a.done:
    for n in notes:
        if n['id'] in a.done or ('all-sent' in a.done and n['status']=='sent'):
            save_note({**n,'status':'done'})
    notes=read_notes()
shown=notes if a.all or a.done else [n for n in notes if n['status']=='open']
if a.sent:
    for n in shown: save_note({**n,'status':'sent'})
if a.json:
    import json
    print(json.dumps(shown,indent=2))
else: print(markdown(shown))
