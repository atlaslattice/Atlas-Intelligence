import copy,hashlib,json,tempfile,unittest,zipfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from publication_readback_r03 import verify_original_archive
from crown_primacy_r03 import PrimacyHold

def wire(x): return json.dumps(x,sort_keys=True,separators=(',',':')).encode()+b'\n'
def sha(b): return hashlib.sha256(b).hexdigest()
class TypedReadback(unittest.TestCase):
    def run_case(self,mutation=None,index=0,expected=None):
        body=b'FOO\n'; h=sha(body); offer='a'*64
        rows=[dict(id=1,path64='YS50eHQ=',mode='100644',kind='blob',git_oid='f'*40,size=4,sha256=h,external=None),dict(id=1,path64='Yi50eHQ=',mode='160000',kind='gitlink',git_oid='e'*40,size=None,sha256=None,external={'x':[1,index]})]
        roots=[dict(id=1,commit='b'*40,tree='c'*40)]
        profile=dict(schema='atlas.shredder.reviewed-roster/v1',inputSha256=offer,scopes=roots,occurrenceCount='2',logicalBytes='4',rows=rows)
        actual=copy.deepcopy(rows); scopes=[dict(roots[0],state='TRACKED_SNAPSHOT_VERIFIED')]
        receipt=dict(tracked_occurrences=2,logical_bytes=4,holds=[],verified_scopes=copy.deepcopy(scopes))
        if mutation: mutation(profile,actual,scopes,receipt)
        pb=wire(profile);pin=sha(pb)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            with zipfile.ZipFile(out/'source-objects.zip','w') as z:
                z.writestr('source-occurrences.jsonl',b''.join(wire(x) for x in actual))
                z.writestr('source-scopes.json',wire(scopes));z.writestr('objects/'+h,body)
            archive=sha((out/'source-objects.zip').read_bytes())
            receipt['archive_sha256']=archive
            rb=wire(receipt);(out/'receipt.json').write_bytes(rb)
            (out/'publication.json').write_bytes(wire(dict(schema='atlas.local.source-cut-publication/v2',inputSha256=offer,reviewedRosterSha256=pin,archiveSha256=archive,receiptSha256=sha(rb))))
            kwargs=dict(expected_offer_sha256=offer,expected_profile_sha256=pin,profile_bytes=pb)
            if expected:
                with self.assertRaisesRegex(PrimacyHold,expected):verify_original_archive(out,**kwargs)
            else:self.assertEqual(verify_original_archive(out,**kwargs)['sourceOccurrences'],2)
    def test_144_type_and_normalization_mutations(self):
        mutations=[(lambda p,a,s,r:a[0].update(id=True),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:a[0].update(size=4.0),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:a[1].update(size=0),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:a[1].update(sha256='f'*64),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:a[1]['external']['x'].__setitem__(0,True),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:a.__setitem__(0,[]),'ORDERED_ROW_MISMATCH'),(lambda p,a,s,r:r.update(tracked_occurrences=2.0),'OLD_RECEIPT_COUNTS'),(lambda p,a,s,r:r.update(logical_bytes=4.0),'OLD_RECEIPT_COUNTS'),(lambda p,a,s,r:s[0].update(id=True),'SCOPE_RECEIPT_MISMATCH'),(lambda p,a,s,r:(s[0].update(id=True),r['verified_scopes'][0].update(id=True)),'SCOPE_ORIGINAL_ROOT_MISMATCH'),(lambda p,a,s,r:p['rows'][0].update(size='4'),'EXPECTED_OBJECT_FIELD'),(lambda p,a,s,r:p['rows'][1].update(size=1),'EXPECTED_NONBODY_FIELD')]
        for i in range(12):
            for j,(mutation,code) in enumerate(mutations):
                with self.subTest(i=i,j=j):self.run_case(mutation,i,code)
    def test_valid_exact_and_omitted_nonbody_placeholders(self):
        self.run_case()
        self.run_case(lambda p,a,s,r:(a[1].pop('size'),a[1].pop('sha256')))
    def test_invalid_scope_and_receipt_shapes(self):
        self.run_case(lambda p,a,s,r:p.update(scopes=None),expected='SCOPE_NUMBER')
        self.run_case(lambda p,a,s,r:(s.__setitem__(0,{}),r['verified_scopes'].__setitem__(0,{})),expected='SCOPE_ORIGINAL_ROOT_MISMATCH')
if __name__=='__main__':unittest.main()
