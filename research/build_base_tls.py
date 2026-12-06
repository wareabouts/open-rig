"""Build the ESP32 base with the installed SDK and independently sized TLS records.
Offline. Pass a local Git object store containing the exact IDF mbedTLS submodule.
No upstream scripts, dependency resolution or file changes to the Arduino install.
"""
import argparse, concurrent.futures, hashlib, re, subprocess, zipfile
from pathlib import Path

REV = '9d669eadb1955d348986b9280156710aaaadf79f'
SDK_SHA = '4efd0f654c860b018e0ca2f858042ea6a78d8c2d57eef790b0d480d63bb56edc'
ROOT = Path(__file__).resolve().parents[1]
LIB = Path.home()/'Library/Arduino15/packages/esp32/tools/esp32-libs/3.3.12'
TOOL = Path.home()/'Library/Arduino15/packages/esp32/tools/esp-x32/2601/bin/xtensa-esp32-elf-'
def output(*args): return subprocess.check_output(args)
def build(repo, build_dir):
    build_dir.mkdir(parents=True,exist_ok=True)
    src=build_dir/'tls-profile';src.mkdir(exist_ok=True)
    def git(*args):return output('git','-C',repo,*args)
    if git('rev-parse',REV+'^{commit}').decode().strip()!=REV:raise ValueError('Incorrect SDK source revision')
    archive=Path.home()/'Library/Arduino15/staging/packages/esp32-libs-3.3.12.zip'
    with open(archive,'rb') as f:
        h=hashlib.sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    if h.hexdigest()!=SDK_SHA:raise ValueError('SDK archive mismatch')
    # Verify the installed artifacts and build configuration that determine this profile.
    with zipfile.ZipFile(archive) as z:
        for rel in ('versions.txt','lib/libmbedtls_2.a','lib/libmbedtls.a','lib/libmbedcrypto.a','lib/libmbedx509.a',
                    'qio_qspi/include/sdkconfig.h','include/mbedtls/port/include/mbedtls/esp_config.h','flags/c_flags','flags/includes','flags/defines'):
            if z.read('esp32-libs/'+rel)!=(LIB/rel).read_bytes():raise ValueError('Installed SDK differs: '+rel)
    if 'esp-idf: v5.5.5 b774170ff46' not in (LIB/'versions.txt').read_text():raise ValueError('SDK IDF revision mismatch')
    headers=LIB/'include/mbedtls/mbedtls'
    tree=dict((line.split('\t')[1],line.split()[2]) for line in git('ls-tree','-r',REV,'include','library').decode().splitlines())
    for p in headers.rglob('*.h'):
        key=str(p.relative_to(headers));b=p.read_bytes()
        if key in tree and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=tree[key]:raise ValueError('Installed header differs: '+key)
    names=output(str(TOOL)+'ar','t',LIB/'lib/libmbedtls_2.a').decode().splitlines()
    port={'esp_platform_time.c.obj','mbedtls_debug.c.obj','net_sockets.c.obj'}
    names=[name[:-4] for name in names if name not in port]
    if not {'ssl_msg.c','ssl_tls.c','ssl_tls12_client.c'}<=set(names):raise ValueError('Unexpected TLS archive')
    def compile_unit(name):
        source=src/name; obj=src/(name+'.o')
        if name!='openrig_tls_profile.c':
            if not re.fullmatch(r'[a-z0-9_]+\.c',name):raise ValueError(name)
            source.write_bytes(git('cat-file','blob',tree['library/'+name]))
        subprocess.run([str(TOOL)+'gcc','@'+str(LIB/'flags/c_flags'),'@'+str(LIB/'flags/defines'),'-Os',
                        '-DCONFIG_MBEDTLS_ASYMMETRIC_CONTENT_LEN=1','-DCONFIG_MBEDTLS_SSL_IN_CONTENT_LEN=16384',
                        '-DCONFIG_MBEDTLS_SSL_OUT_CONTENT_LEN=2048','-iprefix',str(LIB/'include')+'/',
                        '@'+str(LIB/'flags/includes'),'-I'+str(LIB/'qio_qspi/include'),'-I'+str(headers/'library'),
                        '-I'+str(headers/'include'),'-c',str(source),'-o',str(obj)],check=True)
        return obj
    (src/'openrig_tls_profile.c').write_text('#include "ssl_misc.h"\n_Static_assert(MBEDTLS_SSL_IN_CONTENT_LEN==16384 && MBEDTLS_SSL_OUT_CONTENT_LEN==2048, "unexpected TLS configuration");\nint openrig_tls_out_content_len(void){return MBEDTLS_SSL_OUT_CONTENT_LEN;}\n')
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        objects=list(pool.map(compile_unit,names+['openrig_tls_profile.c']))
    rsp=src/'objects.rsp';rsp.write_text('\n'.join('"'+str(p)+'"' for p in objects)+'\n')
    cli='/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli'
    cmd=[cli,'compile','--fqbn','esp32:esp32:esp32:PartitionScheme=huge_app','--build-path',build_dir,
         '--library',Path.home()/'Documents/Arduino/libraries/NimBLE-Arduino',
         '--build-property','compiler.c.extra_flags=-ffile-prefix-map=/Users/alex=build',
         '--build-property','compiler.cpp.extra_flags=-ffile-prefix-map=/Users/alex=build',
         '--build-property','compiler.c.elf.extra_flags=@'+str(rsp), ROOT/'firmware/base_remote']
    subprocess.run(cmd,check=True)
    m=(build_dir/'base_remote.ino.map').read_text()
    for name in ('ssl_msg.c','ssl_tls.c','ssl_tls12_client.c'):
        if str(src/(name+'.o')) not in m or 'libmbedtls_2.a('+name+'.obj)' in m:raise ValueError('Link map did not verify '+name)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('repo',type=Path);ap.add_argument('build_dir',type=Path)
    a=ap.parse_args();build(a.repo.resolve(),a.build_dir.resolve())
