import json,pathlib,subprocess,tempfile,unittest
class StatusJsonTests(unittest.TestCase):
 def test_real_writer_escaping_types_and_overflow(self):
  header=pathlib.Path('firmware/base_remote/StatusJson.h').resolve()
  code=f'#include "{header}"\n'+r'''
#include <cassert>
int main(){
 char b[512];StatusJson j(b,sizeof(b));j.text("message","Quote \" slash \\ newline\n");j.boolean("ok",true);j.number("count",4294967295LL);j.pair("pair",-4,5);j.decimal("volts",20.3);j.null("missing");j.angles("angles",1.2,-3.4,0);assert(j.finish());puts(b);
 char small[8];StatusJson overflow(small,sizeof(small));overflow.text("long","value");assert(!overflow.finish());
 char exact[3];StatusJson empty(exact,sizeof(exact));assert(empty.finish());assert(!strcmp(exact,"{}"));
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);(p/'t.cpp').write_text(code);subprocess.run(['clang++','-std=c++17',str(p/'t.cpp'),'-o',str(p/'t')],check=True)
   r=json.loads(subprocess.check_output([str(p/'t')]))
  self.assertEqual(r,{'message':'Quote " slash \\ newline\n','ok':True,'count':4294967295,'pair':[-4,5],'volts':20.3,'missing':None,'angles':[1.2,-3.4,0]})
