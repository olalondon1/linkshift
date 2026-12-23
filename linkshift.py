#!/usr/bin/env python3
"""LinkShift • controlled single-flow path measurement, Python 3.9+."""
import argparse
import datetime
import http.client
import ipaddress
import json
import math
import os
import re
import statistics
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MIB = 1024 * 1024
BLOCK = os.urandom(64 * 1024)
SIZES = (1, 4, 16)
HERE = Path(__file__).resolve().parent


def private_ip(value):
    ip = ipaddress.IPv4Address(value)
    if not any(ip in ipaddress.ip_network(net) for net in
               ('127.0.0.0/8','10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError("Use a loopback or private IPv4 address")
    return str(ip)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 8

    def __init__(self, addr, limit):
        self.remaining = limit * MIB
        self.lock = threading.Lock()
        self.slots = threading.BoundedSemaphore(6)
        super().__init__(addr, Endpoint)

    def process_request(self, request, addr):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        super().process_request(request, addr)

    def process_request_thread(self, request, addr):
        try:
            super().process_request_thread(request, addr)
        finally:
            self.slots.release()


class Endpoint(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def log_message(self, *args):
        pass

    def reply(self, length=0):
        self.send_response(200)
        self.send_header('Content-Length', str(length))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-LinkShift','1')
        self.end_headers()

    def handle_expect_100(self):
        self.send_error(417)
        return False

    def handle_one(self, upload):
        if self.headers.get('Transfer-Encoding') or self.headers.get('X-LinkShift') != '1':
            return self.send_error(400)
        if not upload and self.path == '/ping' and 'Content-Length' not in self.headers:
            return self.reply()
        match = re.fullmatch(r'/block/(1|4|16)', self.path)
        if not match:
            return self.send_error(404)
        n = int(match.group(1)) * MIB
        if self.headers.get_all('Content-Length',[]) != ([str(n)] if upload else []):
            return self.send_error(400)
        with self.server.lock:
            if self.server.remaining < n:
                return self.send_error(429,'Session payload cap reached')
            self.server.remaining -= n
        if not upload:
            self.reply(n)
        for _ in range(n // len(BLOCK)):
            if upload:
                if len(self.rfile.read(len(BLOCK))) != len(BLOCK):
                    self.close_connection = True
                    return
            else:
                self.wfile.write(BLOCK)
        if upload:
            self.reply()

    def do_GET(self):
        self.handle_one(False)

    def do_POST(self):
        self.handle_one(True)


def exchange(conn, path='/ping', body=None, expected=0):
    start = time.perf_counter()
    conn.request('GET' if body is None else 'POST', path, body, {'X-LinkShift':'1'})
    resp = conn.getresponse()
    if resp.status != 200 or resp.getheader('X-LinkShift') != '1':
        raise RuntimeError('Endpoint refused test: HTTP %s %s' % (resp.status,resp.reason))
    if resp.getheader('Content-Length') != str(expected):
        raise RuntimeError('Unexpected payload size')
    data = resp.read()
    if len(data) != expected:
        raise RuntimeError('Incomplete transfer')
    return time.perf_counter() - start


def p95(samples):
    return sorted(samples)[math.ceil(len(samples)*.95)-1] if samples else None


def measure(host, port, size, rounds, site, period, link):
    bulk, probe = [http.client.HTTPConnection(host,port,timeout=20) for _ in range(2)]
    n = size*MIB
    body = BLOCK * (n//len(BLOCK))
    data = dict(version=1,site=site,period=period,link=link,
                time=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
                loopback=ipaddress.ip_address(host).is_loopback,
                sizeMiB=size,rounds=rounds,raw={})
    try:
        exchange(bulk)
        exchange(probe)
        idle = []
        for _ in range(20):
            idle.append(exchange(probe)*1000)
            time.sleep(.05)
        data['idle'] = statistics.median(idle)
        data['raw']['idleMs'] = idle
        for direction in ('down','up'):
            rates, probes, failures = [], [], []
            stop = threading.Event()

            def monitor():
                while not stop.wait(.05):
                    started = time.perf_counter()
                    try:
                        delay = exchange(probe)*1000
                        probes.append((started,time.perf_counter(),delay))
                    except (OSError,http.client.HTTPException,RuntimeError) as err:
                        failures.append(type(err).__name__)
                        probe.close()

            worker = threading.Thread(target=monitor,daemon=True)
            worker.start()
            start = time.perf_counter()
            try:
                for _ in range(rounds):
                    duration = exchange(bulk,'/block/'+str(size),
                                        body if direction=='up' else None,
                                        n if direction=='down' else 0)
                    rates.append(n*8/duration/1e6)
            finally:
                end = time.perf_counter()
                stop.set()
                worker.join()
            # Include trailing responses if the probe started under load.
            delays = [d for a,b,d in probes if start<=a<end]
            data[direction] = statistics.median(rates)
            data[direction+'P95'] = p95(delays) if len(delays)>=20 and not failures else None
            data['raw'][direction] = dict(mbps=rates,loadedMs=delays,probeErrors=failures,
                                           elapsedSeconds=end-start)
            print('%s %.2f Mbps, %d loaded probes, %d errors' %
                  (direction,data[direction],len(delays),len(failures)))
            time.sleep(.25)
        return data
    finally:
        bulk.close()
        probe.close()


def report(data, folder):
    folder.mkdir(parents=True, exist_ok=True)
    base = folder / datetime.datetime.now().strftime('linkshift-%Y%m%d-%H%M%S-%f')
    payload = json.dumps(data,allow_nan=False,ensure_ascii=True).replace('<',r'\u003c')
    template = (HERE/'index.html').read_text(encoding='utf8')
    base.with_suffix('.json').write_text(payload,encoding='utf8')
    path = base.with_suffix('.html')
    path.write_text(template.replace('null/*MEASUREMENT*/',payload),encoding='utf8')
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode',required=True)
    serve = modes.add_parser('serve')
    serve.add_argument('--bind',type=private_ip,default='127.0.0.1')
    serve.add_argument('--cap',type=int,choices=(32,128,512),default=128,help='Total session MiB')
    run = modes.add_parser('test')
    run.add_argument('target',type=private_ip)
    run.add_argument('--site',default='Local check')
    run.add_argument('--link',choices=['wired','wifi','vpn'],default='wired')
    run.add_argument('--period',choices=['quiet','busy'],default='quiet')
    run.add_argument('--size',type=int,choices=SIZES,default=4)
    run.add_argument('--rounds',type=int,choices=[3,5,7],default=3)
    run.add_argument('--out',type=Path,default=Path('reports'))
    for sub in (serve,run):
        sub.add_argument('--port',type=int,default=8765)
    args = parser.parse_args()
    if args.mode=='serve':
        with Server((args.bind,args.port),args.cap) as server:
            print('Listening on %s:%s, payload cap %s MiB. Ctrl+C to stop.' %
                  (args.bind,args.port,args.cap),flush=True)
            server.serve_forever()
    else:
        print('Payload %d MiB plus overhead. Ctrl+C to stop.' % (2*args.size*args.rounds),flush=True)
        result = measure(args.target,args.port,args.size,args.rounds,args.site,args.period,args.link)
        print('Report:',report(result,args.out).resolve())


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Stopped.')
    except (OSError,RuntimeError,http.client.HTTPException,ValueError) as err:
        raise SystemExit('Test stopped. '+str(err))
