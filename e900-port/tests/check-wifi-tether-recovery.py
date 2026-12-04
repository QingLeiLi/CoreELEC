#!/usr/bin/env python3
"""Execute ConnMan's real tethering and scan paths against its pinned baseline."""
from pathlib import Path
import os,json,gzip,hashlib,re,tempfile,subprocess,shutil,importlib.util
P=Path(__file__).resolve().parents[1]
def function(s,name):
 m=re.search(r'^(?:static )?(?:int|void|gboolean) '+name+r'\([^;]*?\)\s*\{',s,re.M);assert m,name
 a=s.index('{',m.start());b=a+1;d=1
 while d:d+=(s[b]=='{')-(s[b]=='}');b+=1
 return s[m.start():b]+'\n'
old=gzip.decompress((P/'vendor/connman/wifi-1.43.c.gz').read_bytes()).decode()
assert hashlib.sha256(old.encode()).hexdigest()==json.loads((P/'vendor/connman/source.json').read_text())['sha256']
with tempfile.TemporaryDirectory(prefix='e900-tether-') as td:
 root=Path(td);target=root/'plugins/wifi.c';target.parent.mkdir();target.write_text(old)
 patch='connman/0001-e900-close-ap-before-station-scan.patch'
 subprocess.run(['patch','--batch','--fuzz=0','-p1','-d',str(root),'-i',str(P/'patches'/patch)],check=True,stdout=subprocess.PIPE)
 new=target.read_text()
 assert 'e900_cancel_tether_stop(wifi)' in function(new,'wifi_disable')
 assert 'e900_cancel_tether_stop(wifi)' in function(new,'wifi_remove')
 assert function(new,'wifi_remove').index('e900_cancel_tether_stop(wifi)')<function(new,'wifi_remove').index('g_free(wifi)')
 code=r'''
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <string.h>
#define DBG(...) ((void)0)
#define FALSE 0
#define CONNMAN_SERVICE_TYPE_WIFI 1
#define connman_error(...) (++errors)
#define connman_info(...) ((void)0)
typedef unsigned guint;typedef int gboolean;typedef void *gpointer;
typedef struct {int id;} GSupplicantInterface;
struct wifi_data;
struct connman_device {struct wifi_data *data;int refs;};
struct connman_technology {int dummy;};
struct wifi_data {struct connman_device *device;GSupplicantInterface *interface;bool tethering,e900_tether_stopping,bridged,connected;guint e900_tether_stop_timeout;int index;void *tethering_param;};
typedef struct node {void *data;struct node *next;} GList;
typedef void (*GSupplicantInterfaceCallback)(int,GSupplicantInterface *,void *);
static GSupplicantInterface face,other;
static struct connman_device dev;
static struct connman_technology tech;
static struct wifi_data wifi;
static GList node,*iface_list;
static const char *flag;
static GSupplicantInterfaceCallback pending;
static void *pending_arg;
static gboolean (*timer_cb)(gpointer);
static gpointer timer_arg;
static int requests,removes,autoscans,errors,cancels,enable_calls,send_error,oom_timer,scan_calls,notifications;
static guint active_timer;
static void *connman_device_get_data(struct connman_device *d){return d->data;}
static void connman_device_ref(struct connman_device *d){d->refs++;}
static void connman_device_unref(struct connman_device *d){assert(d->refs>1);d->refs--;}
static void wifi_data_free_tethering_info(struct wifi_data *w){assert(w==&wifi);}
static void start_autoscan(struct connman_device *d){assert(d==&dev);autoscans++;}
static int g_supplicant_interface_disconnect(GSupplicantInterface *f,GSupplicantInterfaceCallback cb,void *arg){assert(f==&face);requests++;if(send_error)return send_error;assert(!pending);pending=cb;pending_arg=arg;return 0;}
static void g_supplicant_interface_cancel(GSupplicantInterface *f){assert(f==&face);cancels++;pending=0;}
static guint g_timeout_add_seconds(guint seconds,gboolean (*cb)(gpointer),gpointer arg){assert(seconds==15);if(oom_timer)return 0;assert(!active_timer);active_timer=7;timer_cb=cb;timer_arg=arg;return active_timer;}
static gboolean g_source_remove(guint id){assert(id==active_timer&&id);active_timer=0;return 1;}
static void connman_inet_remove_from_bridge(int idx,const char *bridge){assert(idx==3&&!strcmp(bridge,"tether"));removes++;}
static int connman_technology_tethering_notify(struct connman_technology *t,bool on){assert(t==&tech&&!on);notifications++;return 0;}
static const char *g_getenv(const char *key){assert(!strcmp(key,"E900_WIFI_TETHER_RECOVERY"));return flag;}
static int g_strcmp0(const char *a,const char *b){return a?strcmp(a,b):-1;}
static int enable_wifi_tethering(struct connman_technology *t,const char *b,bool available){(void)t;(void)b;(void)available;enable_calls++;return 0;}
static int connman_device_get_scanning(struct connman_device *d,int type){(void)d;(void)type;return 0;}
static void connman_device_set_scanning(struct connman_device *d,int type,bool on){(void)d;(void)type;(void)on;}
static int g_supplicant_interface_scan(GSupplicantInterface *f,void *params,GSupplicantInterfaceCallback cb,void *d){(void)f;(void)params;(void)cb;(void)d;scan_calls++;return -EAGAIN;}
'''
 for name in ['e900_tether_stopped','e900_cancel_tether_stop','e900_tether_stop_timeout','e900_stop_tether','tech_set_tethering','throw_wifi_scan']:
  code+=function(new,name)
 code+=function(old,'tech_set_tethering').replace('tech_set_tethering','baseline_tethering',1)
 code+=r'''
static void reset(void){memset(&wifi,0,sizeof(wifi));dev.data=&wifi;dev.refs=1;wifi.device=&dev;wifi.interface=&face;wifi.tethering=wifi.bridged=wifi.connected=true;wifi.index=3;node.data=&wifi;node.next=0;iface_list=&node;flag="1";pending=0;active_timer=0;requests=removes=autoscans=errors=cancels=enable_calls=send_error=oom_timer=scan_calls=notifications=0;}
static void finish(int result,GSupplicantInterface *f){GSupplicantInterfaceCallback cb=pending;void *arg=pending_arg;assert(cb);pending=0;cb(result,f,arg);}
int main(void){int i;const char *modes[]={0,"0","yes","2"};
 reset();assert(!baseline_tethering(&tech,"tether",false));assert(!wifi.tethering&&!requests);
 assert(throw_wifi_scan(&dev,0)==-EAGAIN&&scan_calls==1); /* Old code allows scans without closing AP. */
 for(i=0;i<4;i++){reset();flag=modes[i];assert(!tech_set_tethering(&tech,"tether",false));assert(!wifi.tethering&&!requests&&dev.refs==1);}
 reset();assert(!tech_set_tethering(&tech,"tether",false));assert(requests==1&&removes==1&&!wifi.bridged&&wifi.tethering&&wifi.e900_tether_stopping&&dev.refs==2);
 assert(throw_wifi_scan(&dev,0)==-EBUSY&&!scan_calls);
 assert(tech_set_tethering(&tech,"tether",true)==-EBUSY&&!enable_calls);
 assert(!tech_set_tethering(&tech,"tether",false)&&requests==1&&dev.refs==2);
 finish(0,&face);assert(!wifi.tethering&&!wifi.connected&&!wifi.e900_tether_stopping&&!active_timer&&autoscans==1&&dev.refs==1);
 assert(throw_wifi_scan(&dev,0)==-EAGAIN&&scan_calls==1&&dev.refs==1);
 reset();send_error=-EIO;assert(tech_set_tethering(&tech,"tether",false)==-EIO);assert(wifi.tethering&&wifi.bridged&&!wifi.e900_tether_stopping&&!removes&&dev.refs==1&&!active_timer&&!pending);
 reset();assert(!tech_set_tethering(&tech,"tether",false));finish(-EIO,&face);assert(errors==1&&wifi.tethering&&!autoscans&&dev.refs==1&&!active_timer);
 assert(!tech_set_tethering(&tech,"tether",false));finish(0,&face);assert(!wifi.tethering&&autoscans==1&&dev.refs==1);
 reset();assert(!tech_set_tethering(&tech,"tether",false));finish(0,&other);assert(errors==1&&wifi.tethering&&!autoscans&&dev.refs==1);
 e900_cancel_tether_stop(&wifi);assert(!wifi.tethering&&dev.refs==1); /* Explicit power-off after failed stop. */
 reset();assert(!tech_set_tethering(&tech,"tether",false));active_timer=0;assert(!timer_cb(timer_arg));assert(errors==1&&cancels==1&&!pending&&wifi.tethering&&!wifi.e900_tether_stopping&&dev.refs==1);assert(throw_wifi_scan(&dev,0)==-EBUSY);
 reset();assert(!tech_set_tethering(&tech,"tether",false));e900_cancel_tether_stop(&wifi);assert(!pending&&!active_timer&&!wifi.e900_tether_stopping&&dev.refs==1&&!autoscans);e900_cancel_tether_stop(&wifi);assert(dev.refs==1);dev.data=0;
 reset();wifi.tethering_param=&node;assert(tech_set_tethering(&tech,"tether",false)==-EBUSY&&!requests&&dev.refs==1);
 reset();wifi.interface=0;assert(tech_set_tethering(&tech,"tether",false)==-ENODEV&&dev.refs==1&&!requests);
 reset();oom_timer=1;assert(tech_set_tethering(&tech,"tether",false)==-ENOMEM);assert(!pending&&!wifi.e900_tether_stopping&&wifi.tethering&&!removes&&dev.refs==1);
 reset();dev.data=0;assert(throw_wifi_scan(&dev,0)==-ENODEV);
 return 0;
}
'''
 c=root/'test.c';c.write_text(code)
 for standard in ['gnu89','gnu99']:
  subprocess.run([shutil.which('clang') or 'cc','-std='+standard,'-Wall','-Wextra','-Werror',str(c),'-o',str(root/'test')],check=True)
  subprocess.run([str(root/'test')],check=True)
 spec=importlib.util.spec_from_file_location('tether_installer',P/'scripts/install-patches.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 assert patch in m.selected_patches('decoder')
 state={'pins':m.PINS,'profile':'decoder','patches':[{'source':patch,'sha256':'old'}]};updated=dict(state,patches=[{'source':patch,'sha256':'new'}])
 assert m.invalidated_packages(state,updated)==['connman']
 drop='projects/Amlogic-ce/devices/Amlogic-ng/filesystem/usr/lib/systemd/system/connman.service.d/30-e900-tether-recovery.conf'
 assert m.image_overlay_files('decoder')[drop]==b'[Service]\nEnvironment=E900_WIFI_TETHER_RECOVERY=1\n'
 assert not m.image_overlay_files('baseline')
print('PASS: actual old path omits AP stop; opt-in disconnect precedes scan, completion/retry/cancel/timeout/refcounts, rapid toggle, failure/OOM and disabled modes; GNU89/99; connman-only cache invalidation')
print('PENDING: ARM ConnMan build, real supplicant/driver AP-to-STA transition and repeated radio/BT hardware validation')
