#!/usr/bin/env python3
"""Compile real probe gates; hardware/ARM/full MMC transfer remain untested."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
NAME = 'drivers/amlogic/mmc/emmc_partitions.c'
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent/'coreelec-audit'))

with tempfile.TemporaryDirectory(prefix='e900-emmc-probe-') as temporary:
    root = Path(temporary)
    row = next(r for r in json.loads((PORT/'tests/source-fixtures.json').read_text())
               if r['path'] == NAME and r['repo'] == 'CoreELEC/linux-amlogic')
    data = (AUDIT/'sources'/NAME.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    file = root/NAME
    file.parent.mkdir(parents=True)
    file.write_bytes(data)
    subprocess.run(['git', 'apply', str(PORT/'patches/linux/0053-gxlx2-emmc-readonly-probe.patch')],
                   cwd=root, check=True)
    text = file.read_text()
    patch_root = root / 'patch-engine'
    patch_file = patch_root / NAME
    patch_file.parent.mkdir(parents=True)
    patch_file.write_bytes(data)
    with (PORT/'patches/linux/0053-gxlx2-emmc-readonly-probe.patch').open() as patch_input:
        subprocess.run(['patch', '--batch', '--fuzz=0', '-d', str(patch_root), '-p1'],
                       stdin=patch_input, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert patch_file.read_text() == text
    assert text.index('static int is_card_emmc(struct mmc_card *card);') < text.index('static bool e900_emmc_probe_active(')
    helper = text[text.index('static bool e900_emmc_probe_ro;'):text.index('struct aml_dtb_rsv {')]
    helper = helper.replace('__setup("e900_emmc_probe_ro=", e900_emmc_probe_setup);', '')
    transfer = text[text.index('static int mmc_transfer('):text.index('/*write tuning para')]
    gate = transfer[transfer.index('\tif (write &&'):transfer.index('\tcur_part_number =')]
    assert gate.index('return -EROFS;') < len(gate)
    assert transfer.index(gate) < transfer.index('mmc_switch(')
    ops = text[text.index('int aml_emmc_partition_ops('):]
    a = ops.index('\tif (e900_emmc_probe_active(card))')
    b = ops.index('\n\tbuffer = kmalloc', a)
    probe = ops[a:b]
    assert a < ops.index('mmc_claim_host(') < ops.index('emmc_key_init(')
    assert ops.index('emmc_key_init(') < ops.index('amlmmc_write_tuning_para(')
    program = r'''
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#include <errno.h>
#define __init
#define MESON_CPU_MAJOR_ID_GXLX2 0x2e
struct mmc_card {int emmc;};
struct gendisk {int ro;};
static int cpu;
static int get_cpu_type(void) { return cpu; }
static void set_disk_ro(struct gendisk *disk, int ro) {disk->ro=ro;}
#define pr_info(...) ((void)0)
''' + helper + '\nstatic int is_card_emmc(struct mmc_card *card) { return card->emmc; }\nstatic int write_gate(struct mmc_card *card,int write) {\n' + gate + r'''
return 7;
}
static int probe_gate(struct mmc_card *card, struct gendisk *disk) {
''' + probe + r'''
return 7;
}
int main(void) {
 struct mmc_card card; struct gendisk disk;
 assert(!e900_emmc_probe_ro);
 assert(e900_emmc_probe_setup("0")==0 && !e900_emmc_probe_ro);
 assert(e900_emmc_probe_setup("bad")==0 && !e900_emmc_probe_ro);
 assert(e900_emmc_probe_setup("1")==1 && e900_emmc_probe_ro);
 for(int enabled=0;enabled<2;enabled++)
 for(int family=0;family<2;family++)
 for(int emmc=0;emmc<2;emmc++) {
  e900_emmc_probe_ro=enabled; cpu=family?MESON_CPU_MAJOR_ID_GXLX2:0x28;
  card.emmc=emmc;disk.ro=0;
  bool active=enabled&&family&&emmc;
  assert(e900_emmc_probe_active(&card)==active);
  assert(write_gate(&card,0)==7);
  assert(write_gate(&card,1)==(active?-EROFS:7));
  assert(probe_gate(&card,&disk)==(active?0:7));
  assert(disk.ro==(active?1:0));
 }
 return 0;
}
'''
    c = root/'test.c'
    c.write_text(program)
    subprocess.run([shutil.which('clang') or 'cc', '-std=gnu99', '-Wall', '-Wextra',
                    '-Werror', str(c), '-o', str(root/'test')], check=True)
    subprocess.run([str(root/'test')], check=True)
    print('PASS: real probe setup/family/card/write gates; raw disk RO and early exit before vendor writes')
    print('PENDING: full ARM build, live enumeration, partition backup and hardware write-prevention validation')
