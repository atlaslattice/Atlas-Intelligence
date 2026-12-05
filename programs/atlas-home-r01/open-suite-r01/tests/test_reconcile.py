"""Synthetic source-only crosswalk controls; no owner ZIP or real install."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import tools_peer_reconcile as target

class ReconcileControls(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'data').mkdir()
        self.catalog={'schema':'atlas.os.open-suite.catalog/v1','items':[
            {'id':f'exact-{i}','name':f'Exact {i}','slot':'CORE_CANDIDATE'} for i in range(27)
        ]+[
            {'id':f'artcraft-alias-{i}','name':f'Alias {i}','slot':'PREVIEW_ONLY'} for i in range(17)
        ]}
        self.peer={'applications':[
            {'id':f'exact-{i}','name':f'Exact {i}','sources':[]} for i in range(19)
        ]+[
            {'id':f'alias-{i}','name':f'Alias {i}','sources':[]} for i in range(17)
        ]+[
            {'id':f'new-{i}','name':f'New {i}','sources':[]} for i in range(19)
        ]}
    def run_fixture(self, *, pin=True, strict=True):
        (self.root/'data/catalog.json').write_text(json.dumps(self.catalog))
        archive=self.root/'peer.zip'
        with ZipFile(archive,'w') as z:z.writestr('CATALOG.json',json.dumps(self.peer))
        digest=hashlib.sha256(archive.read_bytes()).hexdigest() if pin else '0'*64
        with patch.object(target,'R',self.root), patch.object(target,'REFERENCE_SHA',digest):
            return target.reconcile(archive,strict_digest=strict)
    def test_expected_roster(self):
        r=self.run_fixture()
        self.assertEqual(r['semantic_unique_projects'],63)
        self.assertTrue(r['peer_provenance']['peer_readback_verified'])
        self.assertTrue(all(x['can_install'] is False for x in r['records']))
    def test_wrong_local_schema(self):
        self.catalog['schema']='wrong'
        with self.assertRaises(ValueError):self.run_fixture()
    def test_missing_peer(self):
        self.peer['applications'].pop()
        with self.assertRaises(ValueError):self.run_fixture()
    def test_count_permutation(self):
        # Preserve the sorted count multiset, but swap the named exact/alias totals.
        for i in range(2):
            self.catalog['items'][25+i]={'id':f'artcraft-extra-{i}','name':f'Extra {i}','slot':'PREVIEW_ONLY'}
            self.peer['applications'][i]={'id':f'extra-{i}','name':f'Extra {i}','sources':[]}
        with self.assertRaises(ValueError):self.run_fixture()
    def test_wrong_base_count(self):
        self.catalog['items'].pop(26)
        with self.assertRaises(ValueError):self.run_fixture()
    def test_non_strict_unpinned_not_verified(self):
        r=self.run_fixture(pin=False,strict=False)
        self.assertFalse(r['peer_provenance']['peer_readback_verified'])
    def test_strict_mismatch(self):
        with self.assertRaises(ValueError):self.run_fixture(pin=False)

if __name__=='__main__':unittest.main()
