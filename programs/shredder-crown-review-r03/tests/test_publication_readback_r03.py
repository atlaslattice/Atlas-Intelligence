import hashlib,json,os,sys,tempfile,unittest,zipfile
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'src'))
from publication_readback_r03 import verify_original_archive
from crown_primacy_r03 import PrimacyHold

def wire(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()+b'\n'
class ReadbackNegative(unittest.TestCase):
    def make(self,base):
        d=Path(base);d.mkdir(exist_ok=True)
        h=hashlib.sha256(b'FOO\n').hexdigest()
        digest=hashlib.sha256
        rows=[dict(id=1,path64='YS50eHQ=',mode='100644',kind='blob',
                   git_oid='f'*40,size=4,sha256=h,external=None),
              dict(id=1,path64='Yi50eHQ=',mode='100755',kind='blob',
                   git_oid='f'*40,size=4,sha256=h,external=None)]
        offer='a'*64;profile=dict(schema='atlas.shredder.reviewed-roster/v1',inputSha256=offer,
            scopes=[dict(id=1,commit='b'*40,tree='c'*40)],occurrenceCount='2',logicalBytes='8',rows=rows)
        pb=wire(profile);ppin=digest(pb).hexdigest()
        (d/'publication').mkdir()
        output=d/'publication'
        scopes=[{'id':1,'commit':'b'*40,'tree':'c'*40,'state':'TRACKED_SNAPSHOT_VERIFIED'}]
        def write_zip(archive_rows,body=b'FOO\n'):
            with zipfile.ZipFile(output/'source-objects.zip','w') as z:
                z.writestr('source-scopes.json',wire(scopes))
                z.writestr('source-occurrences.jsonl',b''.join(wire(x) for x in archive_rows))
                z.writestr('objects/'+h,body)
        write_zip(rows)
        def save(pub=None):
            asha=digest((output/'source-objects.zip').read_bytes()).hexdigest()
            original=dict(archive_sha256=asha,tracked_occurrences=2,logical_bytes=8,holds=[],verified_scopes=scopes)
            (output/'receipt.json').write_bytes(wire(original))
            rsha=digest((output/'receipt.json').read_bytes()).hexdigest()
            rec=dict(schema='atlas.local.source-cut-publication/v2',inputSha256=offer,
                     reviewedRosterSha256=ppin,archiveSha256=asha,receiptSha256=rsha)
            if pub:rec.update(pub)
            (output/'publication.json').write_bytes(wire(rec))
        save()
        return output,offer,pb,ppin,rows,write_zip,save
    def test_valid_aliases_share_one_object_but_two_occurrences(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,*_=self.make(Path(d))
            x=verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
            self.assertEqual((x['sourceOccurrences'],x['uniqueObjects'],x['uniqueObjectBytes']),(2,1,4))
    def test_removed_alias_is_not_a_deduplication(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,rows,write_zip,save=self.make(Path(d))
            write_zip(rows[:1]);save()
            with self.assertRaisesRegex(PrimacyHold,'ORDERED_ROW_MISMATCH|MISSING_'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
    def test_coordinated_replacement_archive_receipt_publication_still_holds(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,rows,write_zip,save=self.make(Path(d))
            altered=[dict(x) for x in rows]
            altered[-1]['path64']='Yy50eHQ='
            write_zip(altered);save()
            with self.assertRaisesRegex(PrimacyHold,'ORDERED_ROW_MISMATCH'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
    def test_rehash_another_object_still_caught_by_external_profile(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,rows,write_zip,save=self.make(Path(d))
            write_zip(rows,b'BAR\n');save()
            with self.assertRaisesRegex(PrimacyHold,'ORIGINAL_OBJECT_BYTES'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
    def test_wrong_scope_untouched(self):
        class Trap:
            def __fspath__(self):raise RuntimeError('should not touch source')
        with self.assertRaisesRegex(PrimacyHold,'SCOPE_BEFORE_INPUT'):
            verify_original_archive(Trap(),expected_offer_sha256='a'*64,
                                    expected_profile_sha256='b'*64,profile_bytes=b'{}',current_scope='PALACE')
    def test_changed_profile_pin_holds(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,*_=self.make(Path(d))
            with self.assertRaisesRegex(PrimacyHold,'EXTERNAL_PROFILE_PIN'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256='0'*64,profile_bytes=pb)
    def test_changed_publication_rollback_pin(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,*_=self.make(Path(d))
            info=json.loads((out/'publication.json').read_text())
            info['reviewedRosterSha256']='0'*64
            (out/'publication.json').write_bytes(wire(info))
            with self.assertRaisesRegex(PrimacyHold,'PUBLICATION_CONTEXT_CHANGED'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
    def test_unexpected_archive_member(self):
        with tempfile.TemporaryDirectory() as d:
            out,offer,pb,pin,rows,write_zip,save=self.make(Path(d))
            with zipfile.ZipFile(out/'source-objects.zip','a') as z:z.writestr('injected.sh',b'echo work')
            save()
            with self.assertRaisesRegex(PrimacyHold,'COMPLETE_ARCHIVE_ROSTER'):
                verify_original_archive(out,expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
if __name__=='__main__':unittest.main()
