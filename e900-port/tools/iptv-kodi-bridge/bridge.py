#!/usr/bin/env python3
"""Offline Beijing Unicom capture -> Kodi M3U/XMLTV. No authentication replay."""
from __future__ import annotations
import argparse
import collections
import datetime as dt
import gzip
import hashlib
import html
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import xml.etree.ElementTree as ET
import zlib
import dpkt

MAX_FLOW = 32 * 1024 * 1024
MAX_BODY = 16 * 1024 * 1024
CST = dt.timezone(dt.timedelta(hours=8))

def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.fchmod(fd, 0o600)
    with os.fdopen(fd, 'wb') as f:
        f.write(data.encode('utf-8') if isinstance(data, str) else data)
    os.replace(temp, path)

def json_write(path, value):
    private_write(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def capture_streams(path):
    """dpkt owns PCAPNG/PCAP, Ethernet/VLAN, IPv4 and TCP parsing.

    We reassemble directional TCP ranges, deduplicate overlaps, and split at
    holes: never join bytes across missing packets. Limit memory per flow.
    SYN sequence is included in the key to avoid merging reused connections.
    """
    stats = collections.Counter()
    flows, generations, sizes = {}, {}, collections.Counter()
    starts, ends = [], []
    with path.open('rb') as f:
        magic = f.read(4); f.seek(0)
        reader = dpkt.pcapng.Reader(f) if magic == b'\x0a\x0d\x0d\x0a' else dpkt.pcap.Reader(f)
        if reader.datalink() != dpkt.pcap.DLT_EN10MB:
            raise ValueError('Only Ethernet captures supported; use the wired mirror interface')
        for stamp, buf in reader:
            stats['packets'] += 1
            if not starts: starts.append(float(stamp))
            ends[:] = [float(stamp)]
            try:
                eth = dpkt.ethernet.Ethernet(buf)
                if getattr(eth, 'vlan_tags', None): stats['tagged_packets'] += 1
                ip = eth.data
                if not isinstance(ip, dpkt.ip.IP) or not isinstance(ip.data, dpkt.tcp.TCP): continue
                if ip.offset: stats['fragmented_tcp_skipped'] += 1; continue
                tcp = ip.data
                key = (socket.inet_ntoa(ip.src), tcp.sport, socket.inet_ntoa(ip.dst), tcp.dport)
                if tcp.flags & dpkt.tcp.TH_SYN:
                    # SYN retransmission uses same seq; SYN/ACK belongs to its direction.
                    generations[key] = tcp.seq
                gen = generations.get(key, -1)
                fk = (*key, gen)
                payload = bytes(tcp.data)
                if not payload: continue
                if sizes[fk] + len(payload) > MAX_FLOW:
                    stats['over_limit_segments'] += 1; continue
                seq = (tcp.seq + bool(tcp.flags & dpkt.tcp.TH_SYN)) & 0xffffffff
                ranges = flows.setdefault(fk, {})
                if seq in ranges:
                    stats['duplicate_segments'] += 1
                    if ranges[seq] == payload or len(ranges[seq]) >= len(payload): continue
                    sizes[fk] -= len(ranges[seq])
                ranges[seq] = payload; sizes[fk] += len(payload)
            except (dpkt.UnpackError, ValueError, IndexError): stats['malformed_packets'] += 1
    stats['duration_seconds'] = round(ends[0] - starts[0], 3) if starts else 0
    streams = []
    for fk, ranges in flows.items():
        chunks, end = [], None
        # Unwrap modulo sequence numbers around the first observed packet.
        anchor = next(iter(ranges))
        ordered = sorted((((seq-anchor+2**31) % 2**32)-2**31, data) for seq, data in ranges.items())
        for seq, data in ordered:
            if end is None or seq > end:
                if end is not None: stats['tcp_holes'] += 1
                chunks.append(bytearray(data)); end = seq + len(data)
            elif seq + len(data) > end:
                chunks[-1].extend(data[end-seq:]); end = seq + len(data)
        streams.extend((fk[:4], bytes(chunk)) for chunk in chunks)
    return streams, dict(stats)

START = re.compile(rb'(?:HTTP/1\.[01] \d{3}[^\r\n]*|(?:GET|POST|HEAD|OPTIONS|DESCRIBE|SETUP|PLAY|PAUSE|TEARDOWN) [^\r\n ]+ (?:HTTP/1\.[01]|RTSP/1\.0)|RTSP/1\.0 \d{3}[^\r\n]*)\r\n')

def messages(data):
    """dpkt HTTP parser decodes Content-Length/chunked; RTSP headers retained.

    Only complete messages are used. Response bodies without framing are
    refused rather than concatenated with a later response or binary RTP.
    """
    pos = 0
    while pos < len(data):
        m = START.search(data, pos)
        if not m: break
        start = m.start(); stop = data.find(b'\r\n\r\n', start)
        if stop < 0: break
        first = data[start:data.find(b'\r\n', start)]
        is_response = first.startswith((b'HTTP/', b'RTSP/'))
        is_rtsp = b'RTSP/1.0' in first
        head = data[start:stop+4]
        if is_rtsp:
            headers = {}
            for line in head.split(b'\r\n')[1:]:
                if b':' in line:
                    k,v = line.split(b':',1); headers[k.decode(errors='replace').lower()] = v.decode(errors='replace').strip()
            n = int(headers.get('content-length', '0'))
            if n > MAX_BODY or len(data) < stop+4+n: pos=stop+4; continue
            yield dict(first=first.decode(errors='replace'), headers=headers, body=data[stop+4:stop+4+n], response=is_response, rtsp=True)
            pos=stop+4+n; continue
        try:
            # Refuse HTTP/1.x close-delimited bodies; can't establish completion here.
            if is_response and not re.search(rb'(?im)^(content-length|transfer-encoding):',head):
                pos=stop+4; continue
            headers = {}
            for line in head.split(b'\r\n')[1:]:
                if b':' in line:
                    k,v=line.split(b':',1);headers[k.strip().lower()]=v.strip().lower()
            end=stop+4
            if headers.get(b'transfer-encoding')==b'chunked':
                while True:
                    line_end=data.find(b'\r\n',end)
                    if line_end<0:raise ValueError('incomplete chunk size')
                    n=int(data[end:line_end].split(b';')[0],16);end=line_end+2
                    if n==0:
                        # trailer fields terminate at the next blank line
                        while True:
                            trail=data.find(b'\r\n',end)
                            if trail<0:raise ValueError('incomplete trailers')
                            blank=trail==end;end=trail+2
                            if blank:break
                        break
                    if n>MAX_BODY or end+n+2>len(data) or data[end+n:end+n+2]!=b'\r\n':raise ValueError('incomplete chunk')
                    end+=n+2
            else:
                n=int(headers.get(b'content-length',b'0'))
                if n>MAX_BODY or end+n>len(data):raise ValueError('incomplete body')
                end+=n
            obj = dpkt.http.Response(data[start:end]) if is_response else dpkt.http.Request(data[start:end])
            body = bytes(obj.body)
            if len(body)>MAX_BODY: pos=stop+4; continue
            encoding = obj.headers.get('content-encoding','').lower()
            if encoding == 'gzip': body = gzip.decompress(body)
            elif encoding == 'deflate': body = zlib.decompress(body)
            if len(body)>MAX_BODY: pos=stop+4; continue
            yield dict(first=first.decode(errors='replace'), headers=obj.headers, body=body, response=is_response, rtsp=False)
            # Search the next start after the current headers. Binary/body text
            # can contain false starts; schema validation still required below.
            pos=end
        except (dpkt.UnpackError, ValueError, zlib.error, OSError): pos=stop+4

def decode_text(data):
    for enc in ('utf-8-sig','gb18030'):
        try:return data.decode(enc)
        except UnicodeDecodeError:pass
    return data.decode('utf-8',errors='replace')

def walk(value):
    yield value
    if isinstance(value,dict):
        for v in value.values():yield from walk(v)
    elif isinstance(value,list):
        for v in value:yield from walk(v)

def multicast_url(raw):
    """Use captured multicast destinations only; never rewrite 239.2 into 239.3."""
    url = html.unescape(str(raw)).strip()
    # Huawei ServiceAuth embeds igmp://239.x.x.x:port or an igmp URL in ChannelURL.
    match = re.search(r'(?:rtp|udp|igmp)://(@?)(\d+\.\d+\.\d+\.\d+):(\d+)',url,re.I)
    if not match: return None
    ip=ipaddress.ip_address(match[2]); port=int(match[3])
    if not ip.is_multicast or not 0<port<65536:return None
    return ('udp' if url.lower().startswith('udp:') else 'rtp')+'://'+str(ip)+':'+str(port)

def channels_from(value):
    result=[]
    for item in walk(value):
        if not isinstance(item,dict):continue
        row={str(k).lower():v for k,v in item.items()}
        if not all(k in row for k in ('channelid','channelname','channelurl')):continue
        raw=str(row['channelurl'])
        result.append(dict(id=str(row['channelid']),name=str(row['channelname']),number=row.get('userchannelid'),live=multicast_url(raw),raw_url=raw,purchased=row.get('channelpurchased'),timeshift_advertised=row.get('timeshift'),timeshift_url=row.get('timeshifturl')))
    return result

def text_value(value):
    return str(value).replace('\r',' ').replace('\n',' ').replace('"',"'").strip()

def make_m3u(channels, epg='epg.xml'):
    lines=['#EXTM3U x-tvg-url="'+text_value(epg)+'"']
    for c in channels:
        if not c.get('live') or c.get('purchased') is False:continue
        name=text_value(c['name']);cid=text_value(c['id'])
        group='少儿' if any(k in name for k in ['少儿','卡酷','动画','金鹰卡通','优漫','嘉佳','哈哈炫动']) else '央视' if 'CCTV' in name.upper() else '北京' if any(k in name for k in ['北京','BTV','BRTV']) else '卫视' if '卫视' in name else '其他'
        attrs=f'tvg-id="{cid}" tvg-name="{name}" group-title="{group}"'
        if str(c.get('number','')).isdigit():attrs+=f' tvg-chno="{c["number"]}"'
        lines.extend([f'#EXTINF:-1 {attrs},{name}',c['live']])
    return '\n'.join(lines)+'\n'

def timestamp(value, date=None):
    if value is None:return None
    if isinstance(value,(float,int)) or re.fullmatch(r'\d{10}|\d{13}',str(value)):
        x=float(value);x=x/1000 if x>1e11 else x
        return dt.datetime.fromtimestamp(x,CST)
    s=str(value).strip()
    for fmt in ['%Y%m%d%H%M%S','%Y-%m-%d %H:%M:%S','%Y/%m/%d %H:%M:%S','%Y-%m-%dT%H:%M:%S','%H:%M:%S','%H:%M']:
        try:
            x=dt.datetime.strptime(s,fmt)
            if fmt.startswith('%H'):
                if not date:return None
                x=dt.datetime.combine(date,x.time())
            return x.replace(tzinfo=CST)
        except ValueError:pass
    return None

def programme_rows(value, channels, day=None):
    """Normalize provider schedule records. Unknown schema -> no fabricated EPG."""
    result=[]
    aliases={'start':['starttime','begintime','start','start_time','programstarttime'], 'end':['endtime','stoptime','end','end_time','programendtime'], 'title':['programname','programmename','name','title'], 'channel':['channelid','channel_id']}
    ids={c['id'] for c in channels}
    def pick(row,keys):return next((row[k] for k in keys if row.get(k) not in (None,'')),None)
    parent_id = ''
    if isinstance(value,dict) and isinstance(value.get('channel'),dict):
        parent_id=str(value['channel'].get('code',''))
    for obj in walk(value):
        if not isinstance(obj,dict):continue
        row={str(k).lower():v for k,v in obj.items()}
        cid=str(pick(row,aliases['channel']) or parent_id)
        a=timestamp(pick(row,aliases['start']),day);b=timestamp(pick(row,aliases['end']),day);title=pick(row,aliases['title'])
        if cid not in ids or not a or not b or not isinstance(title,str) or not title:continue
        if b<=a:continue
        result.append(dict(channel=cid,start=a.strftime('%Y%m%d%H%M%S %z'),stop=b.strftime('%Y%m%d%H%M%S %z'),title=title))
    return result

def make_xmltv(channels,programmes):
    root=ET.Element('tv',{'generator-info-name':'e900-iptv-kodi-bridge'})
    for c in channels:
        node=ET.SubElement(root,'channel',{'id':c['id']});ET.SubElement(node,'display-name',{'lang':'zh'}).text=c['name']
    for p in programmes:
        node=ET.SubElement(root,'programme',{k:p[k] for k in ['channel','start','stop']});ET.SubElement(node,'title',{'lang':'zh'}).text=p['title']
    ET.indent(root)
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)

def sanitized_endpoint(first):
    parts=first.split(' ')
    if len(parts)<2:return ''
    url=urlsplit(parts[1]);path=re.sub(r';[^/]*',';<session>',url.path)
    return parts[0]+' '+path+' query_keys='+','.join(sorted(parse_qs(url.query)))

def export_capture(capture,output):
    output.mkdir(parents=True,exist_ok=True);os.chmod(output,0o700)
    streams,stats=capture_streams(capture);channels={};records=[];requests=[];private_requests=[];auth=[];schedules=[]
    for flow,data in streams:
        for msg in messages(data):
            first=msg['first']
            if not msg['response']:
                requests.append(sanitized_endpoint(first))
                if any(x in first.lower() for x in ['serviceauth','auth.jsp','get_playurl','channelacquire','/schedules/']):
                    private_requests.append(dict(flow=flow,**{k:msg[k] for k in ['first','headers']},body=decode_text(msg['body'])))
            if msg['rtsp']:continue
            try:value=json.loads(decode_text(msg['body']))
            except (ValueError,TypeError):continue
            if msg['response']:
                records.append((flow,value))
                for c in channels_from(value):
                    # Prefer actual multicast record over unusable later metadata.
                    if c['id'] not in channels or c['live']:channels[c['id']]=c
                for obj in walk(value):
                    if isinstance(obj,dict) and any(str(k).lower()=='usertoken' for k in obj):auth.append(obj)
    ordered=sorted(channels.values(),key=lambda c:(int(c['number']) if str(c.get('number','')).isdigit() else 99999,c['id']))
    if not ordered:raise ValueError('No complete channel response found; capture boot authentication in both directions')
    for flow,value in records:schedules.extend(programme_rows(value,ordered))
    schedules=list({(p['channel'],p['start'],p['stop'],p['title']):p for p in schedules}.values())
    private=output/'private';private.mkdir(exist_ok=True);os.chmod(private,0o700)
    json_write(private/'channels.json',ordered)
    json_write(private/'session.json',dict(auth=auth,requests=private_requests,warning='Captured credentials expire; no automatic refresh or purchases performed'))
    # Preserve schemas for offline adapter development without recapturing.
    json_write(private/'responses.json',[dict(flow=flow,data=value) for flow,value in records])
    json_write(private/'epg-template.json',epg_template(private_requests))
    private_write(output/'channels.m3u',make_m3u(ordered))
    private_write(output/'epg.xml',make_xmltv(ordered,schedules))
    playable=[c for c in ordered if c['live'] and c['purchased'] is not False]
    report=dict(source_sha256=hashlib.sha256(capture.read_bytes()).hexdigest(),capture=stats,channels=len(ordered),exported_live=len(playable),subscription_denied=sum(c.get('purchased') is False for c in ordered),without_multicast=sum(not c['live'] for c in ordered),captured_epg_programmes=len(schedules),catchup_enabled=False,catchup_reason='Signed get_playurl.jsp requires an adapter and current authenticated session; never export captured temporary URLs as durable catchup',endpoints=dict(collections.Counter(requests)),validation='Offline structural validation only; Kodi playback and current entitlement not checked')
    json_write(output/'report.json',report)
    print(json.dumps({k:report[k] for k in ['channels','exported_live','subscription_denied','without_multicast','captured_epg_programmes','catchup_enabled']},ensure_ascii=False))
    return report

def epg_template(requests):
    for req in requests:
        fields=req['first'].split(' ')
        if len(fields)<2:continue
        path=urlsplit(fields[1]).path
        m=re.fullmatch(r'/schedules/([A-Za-z0-9_-]+)_(\d{8})\.json',path)
        if not m:continue
        host=req['headers'].get('host','')
        if not host or any(c in host for c in '/@\r\n'):continue
        origin='http://'+host
        return dict(origin=origin,path='/schedules/{channel}_{date}.json',captured=True)
    return dict(captured=False)

def refresh_epg(output,days,past_days):
    """Explicit opt-in read-only schedule GETs to the captured provider origin.

    No request forgery or login replay. Refuse redirects and ambient proxies;
    operator URLs must be available on the invoking machine's IPTV route.
    """
    cfg=json.loads((output/'private/epg-template.json').read_text())
    if not cfg.get('captured'):raise ValueError('No captured EPG template')
    origin=cfg['origin'];u=urlsplit(origin)
    if u.scheme!='http' or not u.hostname or u.username or u.password or u.path or u.query:raise ValueError('Invalid captured EPG origin')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    channels=json.loads((output/'private/channels.json').read_text())
    programs=[];failed=0;successful=0
    today=dt.datetime.now(CST).date()
    for c in channels:
        if c.get('purchased') is False or not c.get('live'):continue
        if not re.fullmatch(r'[A-Za-z0-9_-]+',c['id']):continue
        for offset in range(-past_days,days):
            day=today+dt.timedelta(days=offset)
            path=cfg['path'].format(channel=c['id'],date=day.strftime('%Y%m%d'))
            # No arbitrary URL expansion or token reproduction.
            if not re.fullmatch(r'/schedules/[A-Za-z0-9_-]+_\d{8}\.json',path):raise ValueError('Invalid EPG path template')
            try:
                req=urllib.request.Request(origin+path,headers={'Accept':'application/json'})
                with opener.open(req,timeout=5) as response:
                    data=response.read(MAX_BODY+1)
                if len(data)>MAX_BODY:raise ValueError('oversized EPG')
                value=json.loads(decode_text(data));parsed=programme_rows(value,channels,day)
                if not parsed:raise ValueError('unknown EPG schema')
                programs.extend(parsed);successful+=1
            except (OSError,ValueError):failed+=1
    if not programs:raise ValueError('No validated EPG fetched; previous epg.xml retained')
    # Retain older captured guide rows even if some network requests fail.
    previous=ET.fromstring((output/'epg.xml').read_bytes())
    for node in previous.findall('programme'):
        programs.append(dict(channel=node.attrib['channel'],start=node.attrib['start'],stop=node.attrib['stop'],title=node.findtext('title','')))
    # New successful data wins for same channel/time (current metadata first).
    unique={}
    for row in programs:unique.setdefault((row['channel'],row['start']),row)
    private_write(output/'epg.xml',make_xmltv(channels,list(unique.values())))
    result=dict(successful_requests=successful,failed_requests=failed,programmes=len(unique),status='partial' if failed else 'complete')
    json_write(output/'epg-refresh-report.json',result);print(json.dumps(result))

def serve(output,host,port):
    # Only public Kodi artifacts. Never serve the private credentials directory,
    # arbitrary files, symbolic links, directory listings or request query values.
    allowed={'/channels.m3u':('channels.m3u','audio/x-mpegurl'),'/epg.xml':('epg.xml','application/xml')}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in allowed:self.send_error(404);return
            filename,mime=allowed[self.path];p=output/filename
            if p.is_symlink():self.send_error(404);return
            try:data=p.read_bytes()
            except OSError:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-cache');self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    print(f'Kodi artifacts only; listening on {host}:{port}',flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    exp=sub.add_parser('export');exp.add_argument('capture',type=Path);exp.add_argument('--output',type=Path,required=True)
    epg=sub.add_parser('refresh-epg');epg.add_argument('--output',type=Path,required=True);epg.add_argument('--days',type=int,default=1);epg.add_argument('--past-days',type=int,default=0)
    web=sub.add_parser('serve');web.add_argument('--output',type=Path,required=True);web.add_argument('--bind',default='127.0.0.1');web.add_argument('--port',type=int,default=8788)
    args=ap.parse_args()
    if args.command=='export':export_capture(args.capture,args.output)
    elif args.command=='refresh-epg':
        if not 1<=args.days<=3 or not 0<=args.past_days<=7:ap.error('days must be1..3; past-days0..7')
        refresh_epg(args.output,args.days,args.past_days)
    elif args.command=='serve':serve(args.output,args.bind,args.port)
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,dpkt.UnpackError):
        print('Export failed: capture/format/dependency error; no credential-bearing URLs printed. Check capture completeness.',file=sys.stderr);sys.exit(1)
