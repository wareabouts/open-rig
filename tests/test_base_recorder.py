"""Compile the real recorder against a small failing/in-memory filesystem."""
import pathlib,subprocess,tempfile,unittest
class RecorderTests(unittest.TestCase):
 def test_ring_rotation_preservation_and_failed_writes(self):
  header=pathlib.Path('firmware/base_remote/BaseFlightRecorder.h').resolve()
  arduino=r'''
#pragma once
#include <cstdint>
#include <cstdio>
#include <string>
#include <map>
struct Stream{void println(const char*){} void println(const std::string&){} void print(const char*){}};
'''
  fs=r'''
#pragma once
#include "Arduino.h"
inline std::map<std::string,std::string> files;
inline bool failWrites=false,mountOK=true,formatRequested=false;
struct File{
 std::string path;bool valid=false;size_t cursor=0;
 explicit operator bool()const{return valid;}
 size_t size(){return files[path].size();}
 void close(){} void flush(){}
 size_t write(const uint8_t* p,size_t n){if(failWrites)return 0;files[path].append((const char*)p,n);return n;}
 bool available(){return cursor<files[path].size();}
 std::string readStringUntil(char c){auto& s=files[path];auto end=s.find(c,cursor);if(end==std::string::npos)end=s.size();auto line=s.substr(cursor,end-cursor);cursor=end+1;return line;}
};
struct FS{
 bool begin(bool format){formatRequested=format;return mountOK;}
 File open(const char* p,const char* mode){if(mode[0]=='a')files.try_emplace(p);return {p,files.count(p)>0,0};}
 bool exists(const char* p){return files.count(p);}
 bool remove(const char* p){return files.erase(p)>0;}
 bool rename(const char* a,const char* b){if(!files.count(a))return false;files[b]=files[a];files.erase(a);return true;}
} inline LittleFS;
'''
  code=f'#include "{header}"\n#include <cassert>\n'+r'''
int main(){
 files["/powered.jsonl"]="prior diagnostic";
 BaseFlightRecorder r;r.begin(7);assert(r.healthy&&!formatRequested);
 for(int i=1;i<=40;i++)r.sample(i*250,100,-100,i,-i,3);
 assert(r.pending()==32&&r.overwritten==8);
 r.event("stop","test",11000,1,2);assert(r.pending()==0&&r.writes==1);
 r.note("encoder_gap","left",11001,1,2);assert(r.pending()==1&&r.writes==1);
 r.note("encoder_recovered","left",11050,1,2);assert(r.pending()==2&&r.writes==1);
 r.event("release","",11100,1,2);assert(r.pending()==0&&r.writes==2);
 auto log=files["/base-events.jsonl"];
 assert(log.find("encoder_gap")!=std::string::npos&&log.find("encoder_recovered")!=std::string::npos);
 assert(log.find("\"ms\":250,")==std::string::npos);
 assert(log.find("\"ms\":2250,")!=std::string::npos);
 assert(log.find("\"event\":\"stop\"")!=std::string::npos);
 for(int i=0;i<17;i++)r.note("encoder_gap","left",11200+i,1,2);
 assert(r.pending()==16&&r.noteDrops==1);r.event("stop","",11300,1,2);assert(r.pending()==0);
 files["/base-events.jsonl"]=std::string(65536,'x');r.event("boot","1",0,0,0);
 assert(files["/base-events.previous.jsonl"].size()==65536);
 assert(files["/powered.jsonl"]=="prior diagnostic");
 failWrites=true;r.sample(12000,0,0,0,0,3);r.event("stop","write fails",12000,0,0);
 assert(!r.healthy&&r.errors==1&&r.pending()==1);
 mountOK=false;BaseFlightRecorder bad;bad.begin(8);assert(!bad.healthy&&bad.errors==1&&!formatRequested);
}
'''
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);(root/'Arduino.h').write_text(arduino);(root/'LittleFS.h').write_text(fs);(root/'test.cpp').write_text(code)
   subprocess.run(['clang++','-std=c++17','-I',d,str(root/'test.cpp'),'-o',str(root/'test')],check=True)
   subprocess.run([str(root/'test')],check=True)
