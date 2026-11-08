import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
class EncoderCounterTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang++') or shutil.which('g++'),'C++ compiler required')
    def test_actual_firmware_unwrap_and_continuity(self):
        root=Path(__file__).resolve().parents[1]
        code=r'''
#include "firmware/gimbal_usb_bridge/EncoderCounter.h"
#include <cassert>
int main(){
 EncoderCounter a;a.update(4090,true,100);a.update(5,true,200);assert(a.count==4101);assert(a.epoch==0);
 a.update(4090,true,300);assert(a.count==4090);
 a.update(0,false,350);assert(!a.valid);a.update(10,true,400);assert(a.count==10);assert(a.epoch==1);
 a.update(20,true,650);assert(a.count==20);assert(a.epoch==2);
 EncoderCounter b;b.update(5,true,100);b.update(4090,true,200);assert(b.count==-6);
 EncoderCounter c;c.update(100,true,0xffffffc0);c.update(120,true,0x24);assert(c.count==120);assert(c.epoch==0);
}'''
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'test.cpp';binary=Path(directory)/'test';source.write_text(code)
            subprocess.run([shutil.which('clang++') or shutil.which('g++'),'-std=c++17','-I',str(root),str(source),'-o',str(binary)],check=True,capture_output=True)
            subprocess.run([str(binary)],check=True,capture_output=True)
