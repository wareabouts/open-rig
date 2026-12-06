"""Exercise the actual RTC-buffer handoff while the serial report is still in flight."""
import pathlib
import subprocess
import tempfile
import unittest


class CloudReportHandoffTests(unittest.TestCase):
    def test_locked_upload_and_serial_drain_do_not_mix_generations(self):
        root = pathlib.Path('firmware/base_remote').resolve()
        impl = (root/'CloudRemote.h').read_text()
        direct = impl[impl.index('static constexpr char reportPrefix'):impl.index('static std::atomic<int> lastHttp')]
        sketch = (root/'base_remote.ino').read_text()
        self.assertIn('cloudOnly?CloudRemote::beginDirectReport():serialReport.data', sketch)
        self.assertIn('if(cloudOnly){CloudRemote::finishDirectReport(complete,localFrom,localTo);', sketch)
        src = '''
#include "StatusJson.h"
#include "PendingNetworkWrite.h"
#include <cassert>
#include <atomic>
char latestReport[4160];int reportLock=0;bool taken=false,live=true;
std::atomic<bool> wantReport=true;uint32_t reportGeneration=8,reportBuiltAt=60,now=300;
uint32_t millis(){return now;}const bool pdTRUE=true;
bool xSemaphoreTake(int,int){if(taken)return false;return taken=true;}
void xSemaphoreGive(int){assert(taken);taken=false;}
''' + direct + '''
int main(){
 PendingNetworkWrite serial;assert(serial.queue("old USB frame",13,50));
 char* board=beginDirectReport();assert(board&&taken);
 StatusJson send(board,4096);send.number("uptime_ms",now);finishDirectReport(send.finish());
 assert(!taken&&!wantReport&&reportGeneration==9&&reportBuiltAt==300);
 assert(!strcmp(latestReport,"{\\"at\\":{\\".sv\\":\\"timestamp\\"},\\"board\\":{\\"uptime_ms\\":300}}"));
 board=beginDirectReport();assert(board);StatusJson slim(board,4096);slim.number("one",1);
 auto from=slim.size();slim.text("local","USB only");auto to=slim.size();slim.number("other",2);
 bool valid=slim.finish();assert(strstr(board,"USB only"));finishDirectReport(valid,from,to);
 assert(!strstr(latestReport,"USB only")&&strstr(latestReport,"other"));assert(reportGeneration==10);
 char untouched[]="abcdef";omitLocalDetails(untouched,1,999);assert(!strcmp(untouched,"abcdef"));
 assert(serial.pending()&&!memcmp(serial.data,"old USB frame",13));
 taken=true;assert(!beginDirectReport());taken=false;
 wantReport=true;board=beginDirectReport();StatusJson shortBuf(board,5);
 shortBuf.text("X","bad");finishDirectReport(shortBuf.finish());
 assert(!latestReport[0]&&reportGeneration==10&&reportBuiltAt==300&&!taken);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            (d/'test.cpp').write_text(src)
            subprocess.run(['clang++','-std=c++17','-I',str(root),str(d/'test.cpp'),'-o',str(d/'test')],check=True)
            subprocess.run([str(d/'test')],check=True)
