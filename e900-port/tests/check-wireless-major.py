#!/usr/bin/env python3
"""Exercise the real WCN allocation branch and wireless-only cache invalidation."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent/'coreelec-audit'))
NAME = 'BSP/platform/wcn_log.c'
spec = importlib.util.spec_from_file_location('major_installer', PORT/'scripts/install-patches.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

with tempfile.TemporaryDirectory(prefix='e900-wireless-major-') as tmp:
    root = Path(tmp)
    row = next(x for x in json.loads((PORT/'tests/source-fixtures.json').read_text())
               if x['repo'] == 'CoreELEC/uwe5631-aml' and x['path'] == NAME)
    data = (AUDIT/'sources'/NAME.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    source = root/NAME
    source.parent.mkdir(parents=True)
    source.write_bytes(data)
    subprocess.run(['git', 'apply', str(PORT/'patches/wireless/0001-wcnlog-dynamic-major.patch')],
                   cwd=root, check=True)
    text = source.read_text()
    assert '#define WCN_LOG_MAJOR 0\n' in text
    assert '#define WCN_LOG_MAJOR 255\n' in data.decode()
    # Only the default changes; the existing real allocation/cleanup stays intact.
    normalized = text.replace('/* Amlogic amstream owns major 255. Use the existing dynamic allocation path. */\n', '').replace(
        '#define WCN_LOG_MAJOR 0\n', '#define WCN_LOG_MAJOR 255\n')
    assert normalized == data.decode()
    start = text.index('\tdevno = MKDEV(wcn_log_major, 0);', text.index('int log_cdev_init('))
    end = text.index('\n\tfor (i = 0;', start)
    branch = text[start:end]
    program = r'''
#include <assert.h>
#include <errno.h>
typedef unsigned dev_t;
#define WCN_LOG_MAX_MINOR 2
#define MKDEV(a,b) (((a)<<8)|(b))
#define MAJOR(a) ((a)>>8)
#define WCN_INFO(...) ((void)0)
#define WCN_ERR(...) ((void)0)
static int occupied[512],fail_alloc;
static int register_chrdev_region(dev_t dev, int count, const char *name) {
 (void)count;(void)name;int m=MAJOR(dev);
 if(occupied[m])return -EBUSY;occupied[m]=1;return 0;
}
static int alloc_chrdev_region(dev_t *dev,int minor,int count,const char *name) {
 if(fail_alloc)return -ENOMEM;
 for(int m=254;m>0;m--)if(!occupied[m]){
  *dev=MKDEV(m,minor);return register_chrdev_region(*dev,count,name);
 }
 return -EBUSY;
}
static int allocate(int *major) {
 int wcn_log_major=*major,ret=-1;dev_t devno;
''' + branch + r'''
 *major=wcn_log_major;return 0;
}
int main(void) {
 int major=255;
 assert(allocate(&major)==0 && occupied[255]); /* original load-first collision */
 assert(register_chrdev_region(MKDEV(255,0),256,"amstream")==-EBUSY);
 for(int i=0;i<512;i++)occupied[i]=0;
 major=0;assert(allocate(&major)==0 && major>0 && major!=255);
 assert(register_chrdev_region(MKDEV(255,0),256,"amstream")==0);
 /* The opposite load order must also work. */
 major=0;assert(allocate(&major)==0 && major!=255);
 fail_alloc=1;major=0;assert(allocate(&major)==-ENOMEM);
 return 0;
}
'''
    c = root/'test.c'
    c.write_text(program)
    subprocess.run([shutil.which('clang') or 'cc', '-std=gnu99', '-Wall', '-Wextra',
                    '-Werror', str(c), '-o', str(root/'test')], check=True)
    subprocess.run([str(root/'test')], check=True)

previous = dict(pins=installer.PINS, profile='decoder', host_codegen=installer.HOST_CODEGEN,
                patches=[], package_install_fixes=[], source_downloads=[])
state = copy.deepcopy(previous)
state['patches'] = [dict(source='wireless/0001-wcnlog-dynamic-major.patch', sha256='new')]
assert installer.invalidated_packages(previous, state) == ['uwe5631-aml']
assert installer.invalidated_packages(state, state) == []
assert installer.invalidated_packages(state, previous) == ['uwe5631-aml']
print('PASS: real WCN dynamic allocation avoids major255 in either load order; failures propagate')
print('PASS: wireless patch addition/removal rebuilds only uwe5631-aml, preserving kernel/toolchain')
print('PENDING: ARM wireless module build and physical Wi-Fi + decoding coexistence')
