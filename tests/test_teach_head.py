import pathlib, subprocess, tempfile, unittest
class TeachHeadTests(unittest.TestCase):
 def test_forward_and_reverse_with_feedback(self):
  with tempfile.TemporaryDirectory() as directory:
   exe=pathlib.Path(directory)/'test'
   subprocess.run(['clang++','-std=c++17','tests/teach-head.cpp','-o',str(exe)],check=True)
   subprocess.run([str(exe)],check=True)
