import pathlib, subprocess, tempfile, unittest

class SignedReportTests(unittest.TestCase):
 def test_bounded_frame_and_failed_signing(self):
  header=pathlib.Path('firmware/base_remote/SignedReport.h').resolve()
  code=f'#include "{header}"\n'+r'''
#include <cassert>
#include <cstring>
int main(){
 char out[256]; unsigned calls=0;
 auto sign=[&](const char* body,size_t n,char* digest){calls++;assert(std::string(body,n)=="7|{\"ok\":true}");memset(digest,'a',64);digest[64]=0;return true;};
 size_t n=makeSignedReport(out,sizeof(out),7,"{\"ok\":true}",sign);
 assert(n==strlen("7|{\"ok\":true}")+66);assert(out[n-1]=='\n');assert(out[n]==0);assert(calls==1);
 assert(makeSignedReport(out,20,7,"{\"ok\":true}",sign)==0);assert(calls==1);
 auto fail=[](const char*,size_t,char*){return false;};
 assert(makeSignedReport(out,sizeof(out),7,"{}",fail)==0);
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'t.cpp').write_text('#include <string>\n'+code)
   subprocess.run(['clang++','-std=c++17',str(p/'t.cpp'),'-o',str(p/'t')],check=True)
   subprocess.run([str(p/'t')],check=True)
