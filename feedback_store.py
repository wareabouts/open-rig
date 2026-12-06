"""Local feedback persistence shared by the HTTP endpoint and the CLI reader."""
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from bridge_paths import DATA

LOCK = threading.Lock()
PATH = DATA / '.bugs' / 'notes.json'

def read_notes(path=PATH):
    with LOCK:
        return json.loads(path.read_text()) if path.exists() else []

def save_note(note, path=PATH):
    if (not isinstance(note, dict) or not re.fullmatch(r'[a-zA-Z0-9-]{1,80}', str(note.get('id', '')))
            or not isinstance(note.get('text'), str) or not 1 <= len(note['text'].strip()) <= 2000
            or note.get('status') not in ('open', 'sent', 'done')
            or not isinstance(note.get('targets'), list) or len(note['targets']) > 25
            or len(json.dumps(note)) > 24000):
        raise ValueError('Note is invalid. Keep text under 2,000 characters and select at most 25 elements.')
    with LOCK:
        notes = json.loads(path.read_text()) if path.exists() else []
        previous = next((n for n in notes if n['id'] == note['id']), None)
        item = dict(note)
        item['text'] = item['text'].strip()
        now = datetime.now(timezone.utc).isoformat()
        item['createdAt'] = previous['createdAt'] if previous else now
        item['updatedAt'] = now
        notes = [n for n in notes if n['id'] != item['id']] + [item]
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(notes, indent=2))
        temp.replace(path)
        return item

def markdown(notes):
    blocks = []
    for number, n in enumerate(notes, 1):
        stamp = datetime.fromisoformat(n['createdAt'].replace('Z', '+00:00')).astimezone().strftime('%m/%d/%y %I:%M %p')
        blocks.append(f"#{number} [{n['status']}] — {n['text']}\n  id {n['id']} · {n.get('device','unknown')} · {n.get('route','/')} · {stamp}\n  viewport {n.get('viewport')} · {n.get('via')} · {n.get('agent','')}")
        for target in n.get('targets', []):
            blocks.append(f"  → {target.get('component','')} #{target.get('id','')} · {target.get('text','')} · {target.get('data',{})}")
    return '\n'.join(blocks) or 'No matching feedback notes.'
