import json
import pathlib
import sys
import threading
import unittest
from urllib.request import urlopen,Request
from urllib.error import HTTPError

sys.path.insert(0,str(pathlib.Path(__file__).parents[1]/'preview'))
from server import make_server, inspect

class TestPreview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=make_server(0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.thread.join(timeout=3);cls.server.server_close()
    def request(self,data):
        body=json.dumps(data).encode()
        with urlopen(Request(self.base+'/inspect',data=body,headers={'Content-Type':'application/json'}),timeout=2) as r:
            return json.loads(r.read())
    def test_local_page(self):
        with urlopen(self.base,timeout=2) as r:
            self.assertIn(b'No lexical fallback',r.read())
            self.assertEqual(r.headers['Cache-Control'],'no-store')
    def test_no_lib_privileges(self):
        with urlopen(self.base+'/status',timeout=2) as r:
            x=json.loads(r.read());self.assertFalse(x['m119_authenticated']);self.assertFalse(x['live_dispatch'])
    def test_default_host_hold(self):
        x=self.request(dict(mode='WORK',coordinate='H06.S01.N01',profile='HOST'))
        self.assertEqual(x['reason'],'HOST_M119_UNBOUND')
    def test_synthetic_metadata_only(self):
        x=self.request(dict(mode='WORK',coordinate='H06.S01.N01',profile='SYNTHETIC'))
        self.assertEqual(x['status'],'LOCAL_SOURCE_QUALIFIED_ONLY')
        self.assertEqual(x['effect'],'NONE')
        self.assertFalse(x['original_registry_data_loaded'])
    def test_protected_scope_hold(self):
        for s in ['PLAY','PALACE','DREAM']:
            x=self.request(dict(mode=s,coordinate='H06.S01.N01',profile='SYNTHETIC'))
            self.assertEqual(x['reason'],'PROTECTED_SCOPE')
    def test_wrong_coord_hold(self):
        self.assertEqual(self.request(dict(mode='WORK',coordinate='H06.S01.N02',profile='SYNTHETIC'))['reason'],'ORIGINAL_COORDINATE_NOT_BOUND')
    def test_malformed_request_hold(self):
        self.assertEqual(self.request({'coordinate':'H06.S01.N01'})['reason'],'INVALID_REQUEST')
    def test_no_unknown_routes(self):
        with self.assertRaises(HTTPError) as c:urlopen(self.base+'/private-dream',timeout=2)
        self.assertEqual(c.exception.code,404)

if __name__=='__main__':unittest.main()
