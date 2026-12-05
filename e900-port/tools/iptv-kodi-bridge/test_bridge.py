#!/usr/bin/env python3
"""Synthetic captures exercise parsing/reassembly/export without private material."""
import gzip
import importlib.util
import io
import json
import socket
import tempfile
import unittest
from unittest import mock
from pathlib import Path
import xml.etree.ElementTree as ET
import dpkt
import bridge as b

CID='00000001000000050000000000000152'
SECRET='synthetic-secret-token'

def http(payload,chunked=False,compressed=False):
    data=json.dumps(payload,ensure_ascii=False).encode()
    enc=b''
    if compressed:data=gzip.compress(data);enc=b'Content-Encoding: gzip\r\n'
    if chunked:
        return b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n'+enc+b'\r\n'+f'{len(data):x}\r\n'.encode()+data+b'\r\n0\r\n\r\n'
    return b'HTTP/1.1 200 OK\r\nContent-Length: '+str(len(data)).encode()+b'\r\n'+enc+b'\r\n'+data

def frame(seq,payload,reverse=False,syn=False):
    tcp=dpkt.tcp.TCP(sport=8080 if reverse else 50000,dport=50000 if reverse else 8080,seq=seq,flags=dpkt.tcp.TH_SYN if syn else dpkt.tcp.TH_ACK,data=payload);tcp.off=5
    ip=dpkt.ip.IP(src=socket.inet_aton('10.0.0.1' if reverse else '10.0.0.2'),dst=socket.inet_aton('10.0.0.2' if reverse else '10.0.0.1'),p=6,data=tcp);ip.len=len(ip)
    return bytes(dpkt.ethernet.Ethernet(src=b'\x02\0\0\0\0\1',dst=b'\x02\0\0\0\0\2',type=0x800,data=ip))

def channel(cid=CID,name='测试少儿',url='igmp://239.3.1.65:8132',purchased=True):
    return dict(channelID=cid,channelName=name,channelURL=url,channelPurchased=purchased,userChannelID=14,timeShift=True)

class BridgeTests(unittest.TestCase):
    def test_http_framing_gzip_chunked_and_incomplete(self):
        data=http({'userToken':SECRET},True,True)+http({'Result':0})
        got=list(b.messages(data));self.assertEqual(len(got),2)
        self.assertEqual(json.loads(got[0]['body'])['userToken'],SECRET)
        self.assertEqual(json.loads(got[1]['body']),{'Result':0})
        self.assertEqual(list(b.messages(http({'x':'y'},True)[:-5])),[])
        # A binary/body string resembling a new response must not be parsed twice.
        weird=http({'text':'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}'},True)
        self.assertEqual(len(list(b.messages(weird))),1)

    def test_epg_parent_channel_and_dst(self):
        data={'channel':{'code':CID},'schedules':[{'programname':'','title':'儿童 & 故事','starttime':'2026-12-05 23:30:00','endtime':'2026-12-06 00:20:00'}]}
        rows=b.programme_rows(data,[{'id':CID}]);self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]['start'].endswith('+0800'))
        xml=b.make_xmltv([{'id':CID,'name':'台 & 一'}],rows)
        self.assertEqual(ET.fromstring(xml).find('programme/title').text,'儿童 & 故事')
        data['schedules'][0]['endtime']='2026-12-05 00:20:00'
        self.assertEqual(b.programme_rows(data,[{'id':CID}]),[])

    def test_channel_export_filters_and_no_guessed_range(self):
        records=b.channels_from({'channleInfoStruct':[channel(url='igmp://239.2.1.65:8132'),channel('denied',purchased=False),channel('signed',url='rtsp://example/live?token='+SECRET)]})
        m3u=b.make_m3u(records)
        self.assertIn('rtp://239.2.1.65:8132',m3u)
        self.assertNotIn('239.3.1.65',m3u)
        self.assertNotIn('denied',m3u);self.assertNotIn(SECRET,m3u);self.assertNotIn('catchup=',m3u)
        self.assertIsNone(b.multicast_url('igmp://192.168.1.1:9000'))
        self.assertIsNone(b.multicast_url('igmp://239.1.1.1:99999'))

    def test_out_of_order_duplicate_export_and_credentials(self):
        response=http({'channleInfoStruct':[channel()]},True)+http({'userToken':SECRET})
        schedule=http({'channel':{'code':CID},'schedules':[{'programname':'故事','starttime':'2026-12-05 00:00:00','endtime':'2026-12-05 00:30:00'}]})
        req=b'GET /schedules/'+CID.encode()+b'_20261205.json HTTP/1.1\r\nHost: 10.0.0.1\r\n\r\n'
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);capture=p/'test.pcapng'
            with capture.open('wb') as f:
                w=dpkt.pcapng.Writer(f)
                for i,(seq,data,reverse) in enumerate([(100,req,False),(1000+30,response[30:],True),(1000,response[:50],True),(1000,response[:50],True),(1000+len(response),schedule,True)]):
                    w.writepkt(frame(seq,data,reverse),ts=i+1)
            report=b.export_capture(capture,p/'output')
            self.assertEqual(report['exported_live'],1);self.assertEqual(report['captured_epg_programmes'],1)
            for name in ['channels.m3u','epg.xml','report.json']:
                self.assertNotIn(SECRET,(p/'output'/name).read_text())
                self.assertEqual((p/'output'/name).stat().st_mode&0o777,0o600)
            self.assertIn(SECRET,(p/'output/private/session.json').read_text())
            cfg=json.loads((p/'output/private/epg-template.json').read_text());self.assertEqual(cfg['origin'],'http://10.0.0.1')
            self.assertFalse(report['catchup_enabled'])

    def test_tcp_holes_not_joined_and_tuple_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.pcap'
            with p.open('wb') as f:
                w=dpkt.pcap.Writer(f)
                w.writepkt(frame(100,b'abc'));w.writepkt(frame(110,b'def'))
                w.writepkt(frame(1000,b'',syn=True));w.writepkt(frame(1001,b'new'))
            streams,stats=b.capture_streams(p)
            self.assertEqual([s[1] for s in streams],[b'abc',b'def',b'new'])
            self.assertEqual(stats['tcp_holes'],1)

    def test_epg_refresh_retains_previous_on_failure_and_merges_partial(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'private').mkdir()
            b.json_write(p/'private/channels.json',[dict(id=CID,name='少儿',live='rtp://239.1.1.1:9000')])
            b.json_write(p/'private/epg-template.json',dict(captured=True,origin='http://10.0.0.1',path='/schedules/{channel}_{date}.json'))
            prior=b.make_xmltv([dict(id=CID,name='少儿')],[dict(channel=CID,start='20261204000000 +0800',stop='20261204003000 +0800',title='旧节目')])
            b.private_write(p/'epg.xml',prior)
            opener=mock.Mock();opener.open.side_effect=OSError('upstream down')
            with mock.patch.object(b.urllib.request,'build_opener',return_value=opener):
                with self.assertRaises(ValueError):b.refresh_epg(p,1,0)
            self.assertEqual((p/'epg.xml').read_bytes(),prior)
            payload={'channel':{'code':CID},'schedules':[{'programname':'新节目','starttime':'2026-12-05 00:00:00','endtime':'2026-12-05 00:30:00'}]}
            response=mock.MagicMock();response.__enter__.return_value.read.return_value=json.dumps(payload).encode()
            opener.open.side_effect=[response,OSError('second day down')]
            with mock.patch.object(b.urllib.request,'build_opener',return_value=opener):b.refresh_epg(p,2,0)
            report=json.loads((p/'epg-refresh-report.json').read_text());self.assertEqual(report['status'],'partial');self.assertEqual(report['programmes'],2)
            req=opener.open.call_args.args[0];self.assertTrue(req.full_url.startswith('http://10.0.0.1/schedules/'))
            self.assertFalse(req.has_header('Cookie'));self.assertFalse(req.has_header('Authorization'))

    def test_endpoint_redaction_and_template_validation(self):
        endpoint=b.sanitized_endpoint('GET /get_playurl.jsp;jsessionid='+SECRET+'?UserToken='+SECRET+' HTTP/1.1')
        self.assertNotIn(SECRET,endpoint)
        self.assertEqual(b.epg_template([{'first':'GET /schedules/'+CID+'_20261205.json HTTP/1.1','headers':{'host':'bad@example'}}]),{'captured':False})

if __name__=='__main__':unittest.main()
