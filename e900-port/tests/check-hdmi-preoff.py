#!/usr/bin/env python3
"""Compile actual preoff callback and pinned legacy dispatcher, GNU89/99."""
from pathlib import Path
import hashlib, json, os, re, shutil, subprocess, tempfile
P = Path(__file__).resolve().parents[1]
A = Path(os.environ.get('E900_AUDIT_ROOT', P.parent/'coreelec-audit'))
path = 'drivers/amlogic/media/vout/hdmitx/hdmi_tx_20/hdmi_tx_main.c'
pm = 'drivers/amlogic/pm/lgcy_early_suspend.c'
def function(s, name):
    m = re.search(r'^(?:static (?:inline )?)?void '+name+r'\([^;]*?\)\s*\{', s, re.M)
    assert m, name
    a = s.index('{', m.start()); b = a+1; depth = 1
    while depth:
        depth += (s[b] == '{') - (s[b] == '}'); b += 1
    return s[m.start():b]
def fixture(path):
    data = (A/'sources'/path.replace('/', '__')).read_bytes()
    row = next(x for x in json.loads((P/'tests/source-fixtures.json').read_text()) if x['path'] == path)
    assert hashlib.sha256(data).hexdigest() == row['sha256']
    return data
with tempfile.TemporaryDirectory(prefix='e900-hdmi-preoff-') as tmp:
    root = Path(tmp); f = root/path; f.parent.mkdir(parents=True); f.write_bytes(fixture(path))
    subprocess.run(['git', 'init', '-q', str(root)], check=True)
    for patch in sorted((P/'patches/linux').glob('*.patch')):
        subprocess.run(['git', '-C', str(root), 'apply', '--include='+path, str(patch)], check=True)
    s = f.read_text(); dispatcher = fixture(pm).decode()
    for name in ['hdmitx_early_suspend', 'hdmitx_late_resume']:
        assert function(s, name) == function(fixture(path).decode(), name), name
    policy_decl = 'static bool gxlx2_suspend_phy_preoff = true;'
    assert s.count(policy_decl) == 1
    start = s.index('static struct early_suspend e900_phy_preoff_handler')
    decl = s[start:s.index('\n};', start)+3]
    assert '.level = INT_MIN' in decl and '.resume' not in decl
    init = s.index('HDMITX_Meson_Init(&hdmitx_device);')
    register = s.index('register_early_suspend(&e900_phy_preoff_handler);')
    assert init < register
    remove = s.index('static int amhdmitx_remove(')
    assert remove < s.index('unregister_early_suspend(&e900_phy_preoff_handler);', remove) < s.index('hdmitx_device.hwop.uninit', remove)
    program = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <limits.h>
#define READ_ONCE(x) (x)
#define SYS ""
#define pr_info(...) ((void)0)
#define mutex_lock(x) ((void)0)
#define mutex_unlock(x) ((void)0)
#define EXPORT_SYMBOL(x)
#define MESON_CPU_ID_GXL 2
#define MISC_TMDS_PHY_OP 3
#define TMDS_PHY_DISABLE 4
struct list_head {struct list_head *next, *prev;};
#define list_entry(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define list_for_each(p,h) for(p=(h)->next;p!=(h);p=p->next)
#define list_for_each_entry(p,h,m) for(p=list_entry((h)->next,__typeof__(*p),m); &p->m!=(h); p=list_entry(p->m.next,__typeof__(*p),m))
#define list_for_each_entry_reverse(p,h,m) for(p=list_entry((h)->prev,__typeof__(*p),m); &p->m!=(h); p=list_entry(p->m.prev,__typeof__(*p),m))
static void list_add_tail(struct list_head *n, struct list_head *h){n->prev=h->prev;n->next=h;h->prev->next=n;h->prev=n;}
static void list_del(struct list_head *n){n->prev->next=n->next;n->next->prev=n->prev;}
struct early_suspend {struct list_head link;int level;void (*suspend)(struct early_suspend *);void (*resume)(struct early_suspend *);void *param;};
struct hdmitx_dev {int chip_type,gxlx2_direct_hdmi;struct {int (*cntlmisc)(struct hdmitx_dev *,int,int);} hwop;};
static struct hdmitx_dev hdmitx_device;
static struct list_head early_suspend_handlers={&early_suspend_handlers,&early_suspend_handlers};
static unsigned already_early_suspend;
/* E900_POLICY_DECL */
static int family,n,events[16];
static int is_meson_gxlx2_cpu(void){return family;}
static int phy(struct hdmitx_dev *h,int cmd,int val){assert(h==&hdmitx_device);assert(cmd==MISC_TMDS_PHY_OP&&val==TMDS_PHY_DISABLE);events[n++]=1;return 0;}
static void susp(struct early_suspend *h){events[n++]=h->level;}
static void resume(struct early_suspend *h){events[n++]=-h->level;}
'''
    program = program.replace('/* E900_POLICY_DECL */', policy_decl)
    program += '\n'.join(function(dispatcher, name) for name in ['register_early_suspend','unregister_early_suspend','early_suspend','late_resume'])
    program += '\n'+function(s, 'e900_hdmi_phy_preoff')+'\n'+decl+r'''
int main(void){
 int f,d,c,on,pass,expected,i;
 struct early_suspend normal[3]={{{0,0},40,susp,resume,0},{{0,0},50,susp,resume,0},{{0,0},150,susp,resume,0}};
 hdmitx_device.hwop.cntlmisc=phy;
 /* Deliberately register the preoff callback LAST, as in actual init. */
 for(i=0;i<3;i++)register_early_suspend(&normal[i]);
 register_early_suspend(&e900_phy_preoff_handler);
 assert(early_suspend_handlers.next==&e900_phy_preoff_handler.link);
 /* Use the actual source initializer, then prove the runtime opt-out. */
 assert(gxlx2_suspend_phy_preoff);
 family=1;hdmitx_device.gxlx2_direct_hdmi=1;hdmitx_device.chip_type=MESON_CPU_ID_GXL;
 n=0;early_suspend();assert(n==4&&events[0]==1);late_resume();assert(n==7);
 gxlx2_suspend_phy_preoff=false;
 n=0;early_suspend();assert(n==3&&events[0]==40);late_resume();assert(n==6);

 for(f=0;f<2;f++)for(d=0;d<2;d++)for(c=0;c<8;c++)for(on=0;on<2;on++){
  family=f;hdmitx_device.gxlx2_direct_hdmi=d;hdmitx_device.chip_type=c;gxlx2_suspend_phy_preoff=on;
  expected=f&&d&&c==MESON_CPU_ID_GXL&&on;
  /* Two independent cycles; repeated suspend/resume calls are suppressed. */
  for(pass=0;pass<2;pass++){
   n=0;early_suspend();early_suspend();assert(n==3+expected);
   if(expected)assert(events[0]==1);
   assert(events[expected]==40&&events[expected+1]==50&&events[expected+2]==150);
   /* Flipping switch while suspended must not add a PHY write on resume. */
   gxlx2_suspend_phy_preoff=!on;late_resume();late_resume();
   assert(n==6+expected&&events[n-3]==-150&&events[n-2]==-50&&events[n-1]==-40);
   gxlx2_suspend_phy_preoff=on;
  }
 }
 unregister_early_suspend(&e900_phy_preoff_handler);
 n=0;family=1;hdmitx_device.gxlx2_direct_hdmi=1;hdmitx_device.chip_type=MESON_CPU_ID_GXL;gxlx2_suspend_phy_preoff=true;
 early_suspend();assert(n==3&&events[0]==40);late_resume();
 return 0;
}
'''
    cfile = root/'test.c'; cfile.write_text(program)
    for std in ['gnu89','gnu99']:
        subprocess.run([shutil.which('clang') or 'cc', '-std='+std, '-Wall', '-Wextra', '-Werror', str(cfile), '-o', str(root/'test')], check=True)
        subprocess.run([str(root/'test')], check=True)
print('PASS: actual preoff/dispatcher 64 guard combinations x 2 cycles; PHY precedes all handlers, actual default enabled, opt-out/non-target no write, duplicate suppression, reverse resume, unregister; original HDMI suspend/resume unchanged')
print('PENDING: default-enabled ARM image and repeated physical validation; runtime-enabled real mem/old-TV recovery passed once')
