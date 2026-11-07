import tempfile
import unittest
from pathlib import Path
from feedback_store import save_note, read_notes, markdown
class FeedbackTests(unittest.TestCase):
    def test_retry_updates_instead_of_duplicating(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'notes.json'
            n={'id':'note-1','text':'Move this control','status':'open','targets':[{'component':'PointRow','id':'points'}],'device':'mobile'}
            save_note(n,path);save_note({**n,'text':'Updated note'},path)
            notes=read_notes(path)
            self.assertEqual(len(notes),1)
            self.assertIn('Updated note',markdown(notes))
            self.assertIn('PointRow',markdown(notes))
            save_note({**notes[0],'status':'done'},path)
            self.assertEqual(read_notes(path)[0]['status'],'done')
    def test_invalid_note_cannot_overwrite_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'notes.json'
            with self.assertRaises(ValueError):save_note({'id':'bad','text':'','status':'open','targets':[]},path)
            self.assertFalse(path.exists())
