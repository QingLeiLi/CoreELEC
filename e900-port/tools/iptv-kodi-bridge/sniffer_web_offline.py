#!/usr/bin/env python3
"""Use pinned IPTV-Sniffer-Web services to prepare a fresh offline instance.

No forked capture parser/backend. All state is newly staged; upstream network
and subprocess calls are blocked. Existing instances are never overwritten.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent

def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n');path.chmod(0o600)

def verify_source(source):
    pin=json.loads((HERE/'sniffer-web-pin.json').read_text())
    for name,digest in pin['files'].items():
        p=source/name
        if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError('Pinned upstream source mismatch: '+name)
    return pin

def run(source,capture,destination,stb_ip,epg_file=None,comparison=None):
    source=source.resolve();capture=capture.resolve();destination=destination.resolve()
    pin=verify_source(source)
    if destination.exists():raise ValueError('Destination already exists; use a fresh directory')
    destination.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(destination.parent).free < capture.stat().st_size+128*1024*1024:
        raise ValueError('Insufficient space for native capture archive')
    # config.py derives global paths at import time. Use an isolated stage.
    stage=Path(tempfile.mkdtemp(prefix='.sniffer-offline-',dir=destination.parent));stage.chmod(0o700)
    os.umask(0o077)
    data=stage/'data';output=stage/'output';data.mkdir();output.mkdir()
    os.environ.update(DATA_DIR=str(data),OUTPUT_DIR=str(output),LOG_FILE=str(data/'app.log'))
    sys.path.insert(0,str(source))
    from services.log_service import AppLogger
    from services.stb_discovery_service import StbDiscoveryService
    from services.storage_service import ChannelStore,OperatorChannelStore,SettingsStore
    from services.export_service import ExportService
    def network_forbidden(*args,**kwargs):raise RuntimeError('Network/subprocess forbidden during offline migration')
    try:
        with patch('socket.socket',side_effect=network_forbidden),patch('subprocess.Popen',side_effect=network_forbidden):
            # Native preflight/import/archive/reanalysis, not our earlier parser.
            service=StbDiscoveryService(AppLogger(data/'app.log'),token_store=None,archive_dir=data/'stb-captures')
            with capture.open('rb') as f:preflight=service.import_capture(f,capture.name)
            state=service.analyze_archive(preflight['archive_name'],stb_ip)
            discovered=state.get('channels') or []
            if not discovered:raise ValueError('Upstream could not discover channels')
            operator=OperatorChannelStore(data/'operator_channels.json');operator.import_channels(discovered)
            rows=[]
            for ch in discovered:
                rows.append(dict(key=f"{ch['ip']}:{ch['port']}",host=ch['ip'],port=ch['port'],name=ch['name'],
                    category=ch['category'],operator_group=ch.get('operator_group',''),packets=0,
                    channel_id=ch.get('channel_id',''),tvg_id=ch.get('channel_id',''),tvg_name=ch['name'],
                    stable_id='c-'+ch['channel_id'] if ch.get('channel_id') else '',source_origin='operator',
                    probe_status='not_probed',probe_message='Offline import only; playback not validated',
                    fcc_ip=ch.get('fcc_ip',''),fcc_port=ch.get('fcc_port'),fec_port=ch.get('fec_port')))
            channels=ChannelStore(data/'channels.json');channels.save_rows(rows)
            settings=SettingsStore(data/'settings.json')
            settings.save(dict(catchup_enabled=False,catchup_auto_refresh_enabled=False,
                use_epg=False,use_logo=False,epg_url='',logo_url=''))
            m3u,count=ExportService(output).source_subscription_m3u(channels.list(),settings.load(),best_only=False)
            (output/'channels.m3u').write_text(m3u)
            # Do not pretend these private auth crumbs are a working HWCU/UIOS profile.
            write_json(data/'e900-discovery-private.json',state)
            if epg_file:
                import xml.etree.ElementTree as ET
                guide=ET.fromstring(epg_file.read_bytes())
                if guide.tag!='tv':raise ValueError('Invalid XMLTV')
                ids={str(ch.get('channel_id','')) for ch in discovered}
                if any(p.attrib.get('channel') not in ids for p in guide.findall('programme')):
                    raise ValueError('XMLTV channel mismatch')
                shutil.copyfile(epg_file,output/'epg.xml')
            matches=None
            if comparison:
                from urllib.parse import urlsplit
                reference=json.loads(comparison.read_text())
                actual={(ch['channel_id'],ch['ip'],int(ch['port'])) for ch in discovered}
                expected={(ch['id'],urlsplit(ch['live']).hostname,urlsplit(ch['live']).port) for ch in reference if ch.get('live')}
                matches=actual==expected
                if not matches:raise ValueError('Native channel identity/address set differs from reference')
            report=dict(upstream=pin['revision'],native_channels=len(discovered),exported_live=count,
                native_timeshift_flags=sum(bool(c.get('time_shift')) for c in discovered),
                native_backtv_urls=sum(bool(c.get('backtv_url')) for c in discovered),
                reference_channel_set_equal=matches,
                epg_credential_field_names=sorted((state.get('epg_creds') or {}).keys()),
                uios_session_saved=False,catchup_enabled=False,network_actions=0,subprocess_actions=0,
                capture_packets=preflight['packet_count'],preflight_warnings=preflight['warnings'],
                current_interface='ServiceAuth + /iptvepg/function/MediaService/get_playurl.jsp',
                catchup_gap='No upstream get_playurl.jsp playback/session resolver. UIOS uses a different endpoint; do not enable captured backtv URLs as verified catchup.',
                source_search_support='No provider VOD keyword search adapter identified in this pinned source',
                backend_running=False,validation='Native service-layer import/export only; no Flask UI/HTTP subscription or device playback validation')
            write_json(stage/'migration-report.json',report)
        for p in stage.rglob('*'):
            if p.is_file():p.chmod(0o600)
            elif p.is_dir():p.chmod(0o700)
        stage.rename(destination)
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True)
        raise

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,required=True);ap.add_argument('--capture',type=Path,required=True)
    ap.add_argument('--destination',type=Path,required=True);ap.add_argument('--stb-ip',default='auto')
    ap.add_argument('--epg-file',type=Path);ap.add_argument('--compare-channels',type=Path)
    a=ap.parse_args();run(a.source,a.capture,a.destination,a.stb_ip,a.epg_file,a.compare_channels)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,RuntimeError):
        print('Offline migration failed; source pin, capture or destination invalid. No credential-bearing exception is printed.',file=sys.stderr);sys.exit(1)
