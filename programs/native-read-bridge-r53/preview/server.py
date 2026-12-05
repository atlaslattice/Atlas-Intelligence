"""Local-only, synthetic Atlas R53 preview. NO hosted dispatch or persistence."""
from __future__ import annotations
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'src'))
from atlas_bridge import (Selection, GrantObservation, ARIADNE_SHA,
                           WORK, qualify_read, held, strict_source)

CATALOG_PIN = sha256(b'atlas-r53-local-synthetic-catalog').hexdigest()
SOURCE_ID = 'atlas.r53.synthetic-public-node'
ORIGINAL = {'schema': 'atlas.r53.synthetic-node/v1',
            'coordinate': 'H06.S01.N01', 'source_id': SOURCE_ID,
            'description': 'Synthetic local public-only source; not original Ariadne contents'}
RAW = json.dumps(ORIGINAL, sort_keys=True, separators=(',', ':')).encode()
PIN = sha256(RAW).hexdigest()


def inspect(mode: str, coordinate: str, profile: str) -> dict:
    if mode != WORK:
        return held('PROTECTED_SCOPE')
    if coordinate != ORIGINAL['coordinate']:
        return held('ORIGINAL_COORDINATE_NOT_BOUND')
    intent = Selection('SYNTHETIC_ONLY', ARIADNE_SHA, SOURCE_ID, PIN,
            coordinate, 'ariadne.original.read', CATALOG_PIN, 'synthetic-viewer',
            '127.0.0.1-local', 'fixture-1', 'read-only-preview', 1, 'fixture-attempt')
    def grant(stage):
        return GrantObservation(intent, True, stage, 'synthetic-only', 1)
    result = qualify_read(mode=WORK,intent=intent,independently_expected=intent,
                          grant_observer=grant,source_reader=lambda:RAW,
                          require_host=profile != 'SYNTHETIC')
    result['profile'] = profile
    result['original_registry_data_loaded'] = False
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        # No request data in logs; this is a local-only fixture.
        return
    def _send(self, payload: bytes, kind: str, status: int=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; connect-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'")
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        if urlsplit(self.path).path == '/':
            self._send((HERE/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif urlsplit(self.path).path == '/app.js':
            self._send((HERE/'app.js').read_bytes(),'application/javascript; charset=utf-8')
        elif urlsplit(self.path).path == '/status':
            data={'schema':'atlas.r53.preview-status/v1','status':'LOCAL_SYNTHETIC_ONLY',
                  'ariadne_registry_sha256':ARIADNE_SHA,'node_count':1728,
                  'original_registry_loaded':False,'m119_authenticated':False,
                  'native_georust_installed':False,'qdrant_encoder_installed':False,
                  'project_writer_modified':False,'live_dispatch':False}
            self._send(json.dumps(data,sort_keys=True).encode(),'application/json')
        else:
            self._send(b'{"status":"NOT_FOUND"}','application/json',404)
    def do_POST(self):
        if urlsplit(self.path).path != '/inspect':
            self._send(b'{"status":"NOT_FOUND"}','application/json',404);return
        try:
            length=int(self.headers.get('Content-Length','-1'))
            if not 0 <= length <= 2048:raise ValueError('oversize')
            raw=self.rfile.read(length)
            req=json.loads(raw.decode('utf-8','strict'))
            if type(req) is not dict or set(req)!= {'mode','coordinate','profile'}:
                raise ValueError('schema')
            if any(type(req[x]) is not str or len(req[x])>80 for x in req):
                raise ValueError('type')
            result=inspect(req['mode'],req['coordinate'],req['profile'])
        except (ValueError,UnicodeError,TypeError,json.JSONDecodeError):
            result=held('INVALID_REQUEST')
        self._send(json.dumps(result,sort_keys=True).encode(),'application/json')


def make_server(port=0):
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description='LOCAL SYNTHETIC ONLY — Atlas R53')
    p.add_argument('--port',type=int,default=8765)
    a=p.parse_args()
    s=make_server(a.port)
    print(f'Atlas R53 LOCAL fixture only: http://127.0.0.1:{s.server_port}',flush=True)
    try:s.serve_forever()
    except KeyboardInterrupt:pass
    finally:s.server_close()
