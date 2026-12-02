#!/usr/bin/env python3
"""Execute actual patched MPT validation/dispatch/error paths with host mocks.

No block-device writes, ARM compilation, real uevents or MMC transfers here.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

PORT = Path(__file__).resolve().parents[1]
AUDIT = Path(os.environ.get('E900_AUDIT_ROOT', PORT.parent/'coreelec-audit'))
NAME = 'drivers/amlogic/mmc/emmc_partitions.c'


def function(text, name):
    match = re.search(r'^static (?:int|void) '+name+r'\([^;]*?\)\s*\{', text, re.M)
    assert match, name
    start = text.index('{', match.start())
    end, depth = start+1, 1
    while depth:
        depth += (text[end] == '{')-(text[end] == '}')
        end += 1
    return text[match.start():end]+'\n'


with tempfile.TemporaryDirectory(prefix='e900-emmc-mpt-') as temporary:
    root = Path(temporary)
    row = next(r for r in json.loads((PORT/'tests/source-fixtures.json').read_text()) if r['path'] == NAME)
    data = (AUDIT/'sources'/NAME.replace('/', '__')).read_bytes()
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    file = root/NAME
    file.parent.mkdir(parents=True)
    file.write_bytes(data)
    for patch in ['0053-gxlx2-emmc-readonly-probe.patch', '0059-gxlx2-controlled-emmc-mpt.patch']:
        if patch.startswith('0059'):
            baseline = file.read_text()
        subprocess.run(['patch', '--batch', '--fuzz=0', '-p1', '-d', str(root),
                        '-i', str(PORT/'patches/linux'/patch)], check=True, stdout=subprocess.PIPE)
    text = file.read_text()
    # Legacy vendor body is byte-for-byte unchanged after the new early dispatch.
    assert text[text.index('\tbuffer = kmalloc(512, GFP_KERNEL);', text.index('int aml_emmc_partition_ops(')):] == baseline[baseline.index('\tbuffer = kmalloc(512, GFP_KERNEL);', baseline.index('int aml_emmc_partition_ops(')):]
    start = text.index('\tif (e900_emmc_probe_active(card))', text.index('int aml_emmc_partition_ops('))
    end = text.index('\n\tbuffer = kmalloc', start)
    dispatch = text[start:end]
    assert dispatch.index('e900_emmc_probe_active') < dispatch.index('e900_emmc_mpt_active')
    start = text.index('\tif (write &&', text.index('static int mmc_transfer('))
    end = text.index('\n\tcur_part_number =', start)
    write_gate = text[start:end]
    helpers = text[text.index('static bool e900_emmc_probe_ro;'):text.index('struct aml_dtb_rsv {')]
    helpers = re.sub(r'^__setup\(.*?\);\n', '', helpers, flags=re.M)
    code = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
typedef uint64_t u64;
#define __init
#define MESON_CPU_MAJOR_ID_GXLX2 0x2e
#define MAX_PART_NAME_LEN 16
#define MAX_MMC_PART_NUM 32
#define GFP_KERNEL 0
#define DISK_PITER_INCL_EMPTY 1
#define pr_info(...) ((void)0)
#define pr_err(...) ((void)0)
struct partitions {char name[16];u64 size,offset;unsigned mask_flags;};
struct mmc_partitions_fmt {char magic[4];unsigned char version[12];int part_num,checksum;struct partitions partitions[32];};
struct mmc_card {void *host;int emmc;};
struct gendisk {u64 capacity;int ro,parts;};
struct hd_struct {int partno;};
struct disk_part_iter {struct gendisk *disk;int pos,max;struct hd_struct part;};
static struct mmc_partitions_fmt *pt_fmt, fixture;
static struct gendisk disk;
static int cpu, allocation_error, read_error, add_error, reads, adds, drops, claims, releases;
static int get_cpu_type(void){return cpu;}
static void set_disk_ro(struct gendisk *d,int ro){d->ro=ro;}
static u64 get_capacity(struct gendisk *d){return d->capacity;}
static void *kzalloc(size_t size,int flags){(void)flags;return allocation_error?NULL:calloc(1,size);}
static void kfree(void *p){free(p);}
static void mmc_claim_host(void *host){(void)host;claims++;}
static void mmc_release_host(void *host){(void)host;releases++;}
static int mmc_read_partition_tbl(struct mmc_card *card,struct mmc_partitions_fmt *table){
 (void)card;reads++;assert(disk.ro==1);*table=fixture;return read_error;
}
static void disk_part_iter_init(struct disk_part_iter *i,struct gendisk *d,int flags){
 (void)flags;i->disk=d;i->pos=0;i->max=d->parts;
}
static struct hd_struct *disk_part_iter_next(struct disk_part_iter *i){
 if(i->pos==i->max){return NULL;}
 i->part.partno=++i->pos;return &i->part;
}
static void disk_part_iter_exit(struct disk_part_iter *i){(void)i;}
static void delete_partition(struct gendisk *d,int n){assert(n>0);d->parts--;drops++;}
static int add_emmc_partition(struct gendisk *d,struct mmc_partitions_fmt *table){
 adds++;assert(pt_fmt==table);d->parts=add_error?1:table->part_num;return add_error;
}
''' + helpers + r'''
static int is_card_emmc(struct mmc_card *card){return card->emmc;}
''' + function(text, 'e900_emmc_mpt_validate') + function(text, 'e900_emmc_drop_parts') + function(text, 'e900_emmc_mpt_open') + r'''
static int dispatch(struct mmc_card *card,struct gendisk *disk){
 if(!is_card_emmc(card)){return 0;}
''' + dispatch + r'''
 return 99;
}
static int write_gate(struct mmc_card *card,int write){
''' + write_gate + r'''
 return 99;
}
static void reset(void){
 if(pt_fmt){free(pt_fmt);pt_fmt=NULL;}
 memset(&fixture,0,sizeof(fixture));memcpy(fixture.version,"01.00.00",8);fixture.part_num=3;
 strcpy(fixture.partitions[0].name,"boot");fixture.partitions[0].offset=4096;fixture.partitions[0].size=4096;
 strcpy(fixture.partitions[1].name,"bootfiles");fixture.partitions[1].offset=8192;fixture.partitions[1].size=8192;
 strcpy(fixture.partitions[2].name,"data");fixture.partitions[2].offset=16384;fixture.partitions[2].size=32768;
 disk.capacity=128;disk.ro=0;disk.parts=2;cpu=MESON_CPU_MAJOR_ID_GXLX2;
 allocation_error=read_error=add_error=reads=adds=drops=claims=releases=0;
 e900_emmc_probe_ro=e900_emmc_mpt_ready=false;e900_emmc_mpt_mode=E900_EMMC_MPT_OFF;
}
static void reject_table(struct mmc_card *card){
 e900_emmc_mpt_mode=E900_EMMC_MPT_RW;
 assert(dispatch(card,&disk)==-EINVAL);assert(disk.ro==1&&disk.parts==2&&!adds&&!drops&&!pt_fmt);
 assert(claims==1&&releases==1&&!e900_emmc_mpt_ready);
 assert(write_gate(card,1)==-EROFS);
}
int main(void){
 struct mmc_card card={NULL,1};int mode,family,emmc,raw,active,expected;
 assert(sizeof(struct partitions)==40);
 reset();assert(!e900_emmc_mpt_setup("bad"));assert(!e900_emmc_mpt_setup(NULL));
 assert(e900_emmc_mpt_setup("ro")&&e900_emmc_mpt_mode==E900_EMMC_MPT_RO);
 assert(e900_emmc_mpt_setup("rw")&&e900_emmc_mpt_mode==E900_EMMC_MPT_RW);
 assert(!e900_emmc_mpt_setup("bad")&&e900_emmc_mpt_mode==E900_EMMC_MPT_OFF);
 assert(e900_emmc_probe_setup("1")&&e900_emmc_probe_ro);
 for(mode=0;mode<3;mode++){
  for(family=0;family<2;family++){
   for(emmc=0;emmc<2;emmc++){
    for(raw=0;raw<2;raw++){
     reset();card.emmc=emmc;cpu=family?MESON_CPU_MAJOR_ID_GXLX2:0x28;
     e900_emmc_mpt_mode=mode;e900_emmc_probe_ro=raw;active=mode&&family&&emmc;
     assert(e900_emmc_mpt_active(&card)==!!active);
     expected=!emmc?0:((raw&&family)||active?0:99);
     assert(dispatch(&card,&disk)==expected);
     assert(reads==((active&&!(raw&&family))?1:0));
     assert(write_gate(&card,0)==99);
     if(raw&&family&&emmc){assert(disk.ro==1&&!adds&&write_gate(&card,1)==-EROFS);}
     else if(active){assert(disk.parts==3&&drops==2&&adds==1&&e900_emmc_mpt_ready);assert(disk.ro==(mode==E900_EMMC_MPT_RO));assert(write_gate(&card,1)==(mode==E900_EMMC_MPT_RO?-EROFS:99));}
     else{assert(!reads&&!adds&&disk.ro==0&&write_gate(&card,1)==99);}
    }
   }
  }
 }
 card.emmc=1;
 reset();e900_emmc_mpt_mode=E900_EMMC_MPT_RW;allocation_error=1;
 assert(dispatch(&card,&disk)==-ENOMEM&&disk.ro==1&&!reads&&!drops);
 reset();e900_emmc_mpt_mode=E900_EMMC_MPT_RW;read_error=-EIO;
 assert(dispatch(&card,&disk)==-EIO&&disk.ro==1&&!adds&&!drops&&!pt_fmt&&claims==releases);
 reset();e900_emmc_mpt_mode=E900_EMMC_MPT_RW;add_error=-ENOMEM;
 assert(dispatch(&card,&disk)==-ENOMEM&&disk.ro==1&&disk.parts==0&&!pt_fmt&&!e900_emmc_mpt_ready);
 assert(write_gate(&card,1)==-EROFS);
 reset();fixture.part_num=0;reject_table(&card);
 reset();fixture.part_num=33;reject_table(&card);
 reset();fixture.version[0]='9';reject_table(&card);
 reset();memset(fixture.partitions[1].name,'X',16);reject_table(&card);
 reset();strcpy(fixture.partitions[1].name,"..");reject_table(&card);
 reset();strcpy(fixture.partitions[1].name,"bad/path");reject_table(&card);
 reset();fixture.partitions[1].name[0]=0;reject_table(&card);
 reset();strcpy(fixture.partitions[1].name,"boot");reject_table(&card);
 reset();fixture.partitions[1].offset=4096;reject_table(&card);
 reset();fixture.partitions[1].offset++;reject_table(&card);
 reset();fixture.partitions[1].size=0;reject_table(&card);
 reset();fixture.partitions[1].size=UINT64_MAX-511;reject_table(&card);
 reset();fixture.partitions[1].offset=UINT64_MAX-511;reject_table(&card);
 reset();fixture.partitions[2].size=65536;reject_table(&card);
 reset();assert(e900_emmc_mpt_validate(&fixture,128)==0);
 return 0;
}
'''
    # Exercise the actual observed 17-entry table as well as malformed synthetic
    # vectors. This evidence contains geometry only, no raw device identities.
    real = json.loads((PORT/'firmware/aml/E900V21C-GXLX2.json').read_text())
    vector = [' reset();fixture.part_num='+str(len(real['mpt']['partitions']))+';']
    for index, part in enumerate(real['mpt']['partitions']):
        vector += [f' strcpy(fixture.partitions[{index}].name,{json.dumps(part["name"])});',
                   f' fixture.partitions[{index}].offset={part["offset"]}ULL;',
                   f' fixture.partitions[{index}].size={part["size"]}ULL;']
    vector.append(' assert(e900_emmc_mpt_validate(&fixture,15269888ULL)==0);')
    code = code.replace(' reset();assert(e900_emmc_mpt_validate(&fixture,128)==0);',
                        '\n'.join(vector)+'\n reset();assert(e900_emmc_mpt_validate(&fixture,128)==0);')
    code = code.replace(' reset();fixture.part_num=0;reject_table(&card);',
                        ' reset();pt_fmt=calloc(1,sizeof(*pt_fmt));e900_emmc_mpt_mode=E900_EMMC_MPT_RW;\n'
                        ' assert(dispatch(&card,&disk)==-EBUSY&&disk.ro==1&&!reads&&!drops&&!e900_emmc_mpt_ready);\n'
                        ' reset();fixture.part_num=0;reject_table(&card);')
    source = root/'test.c'
    source.write_text(code)
    for standard in ['gnu89', 'gnu99']:
        subprocess.run([shutil.which('clang') or 'cc', '-std='+standard, '-Wall', '-Wextra',
                        '-Werror', '-Wdeclaration-after-statement', str(source), '-o', str(root/'test')], check=True)
        subprocess.run([str(root/'test')], check=True)
print('PASS: actual controlled-MPT setup, family/raw precedence, every-entry bounds and fail-closed error paths')
print('PENDING: full ARM compilation, actual partition uevents/policy and hardware ro/rw access')
