"""Bounded synthetic/local tests. No real M119 or native execution."""
import hashlib
import json
import pathlib
import sys
import unittest
from dataclasses import replace

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / 'src'))
from atlas_bridge import (Selection, GrantObservation, ARIADNE_SHA, WORK, strict_source,
    qualify_read, original_return_review, held)

D=lambda s:hashlib.sha256(s).hexdigest()
RAW=json.dumps({'source_id':'fixture:one','coordinate':'H06.S01.N01','kind':'SYNTHETIC_RECORD'},sort_keys=True).encode()
SRC=D(RAW)
SEL=Selection('gen10:revision','07533cf7a6b6f567259962bf73efee9b22b47cbacb429499787800e07864e5a6',
              'fixture:one',SRC,'H06.S01.N01','ariadne.original.read',D(b'catalog'),
              'recipient-a','canvas-a','rev-7','read-only-intent',7,'attempt-1')

class Tests(unittest.TestCase):
    def setUp(self):
        self.events=[]
        self.permissions={'READ':True,'USE':True,'RETURN':True}
        self.expected=SEL
        self.intent=SEL
        self.raw=RAW
        self.mode=WORK
        self.host=False
    def grant(self, stage):
        self.events.append('grant:'+stage)
        return GrantObservation(self.expected,self.permissions[stage],stage,'synthetic-stub',7)
    def read(self):
        self.events.append('source')
        return self.raw
    def call(self, **kw):
        args=dict(mode=self.mode,intent=self.intent,independently_expected=self.expected,
            grant_observer=self.grant,source_reader=self.read,require_host=self.host)
        args.update(kw)
        return qualify_read(**args)
    def test_positive_synthetic_no_authority(self):
        x=self.call()
        self.assertEqual(x['status'],'LOCAL_SOURCE_QUALIFIED_ONLY')
        self.assertEqual(x['effect'],'NONE')
        self.assertFalse(x['host_authenticated'])
        self.assertFalse(x['neural_vector_queried'])
        self.assertEqual(self.events,['grant:READ','source','grant:USE','grant:RETURN'])
    def test_production_default_fails_before_callback(self):
        x=self.call(require_host=True)
        self.assertEqual(x['reason'],'HOST_M119_UNBOUND')
        self.assertEqual(self.events,[])
    def test_no_host_callback(self):
        self.assertEqual(self.call(grant_observer=None)['reason'],'HOST_M119_OR_SOURCE_UNBOUND')
        self.assertEqual(self.events,[])
    def test_no_source_callback(self):
        self.assertEqual(self.call(source_reader=None)['reason'],'HOST_M119_OR_SOURCE_UNBOUND')
        self.assertEqual(self.events,[])
    def test_protected_modes_no_touch(self):
        for scope in ['PLAY','IMAGINE','DREAM','QUIET','PALACE','BRAIN_PRIVATE','SOCIAL',None]:
            self.events=[]
            x=self.call(mode=scope)
            self.assertEqual(x['reason'],'PROTECTED_SCOPE')
            self.assertEqual(self.events,[])
    def test_wrong_recipient_no_touch(self):
        self.intent=replace(SEL,recipient='recipient-b')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_wrong_coordinate_no_touch(self):
        self.intent=replace(SEL,coordinate='H06.S01.N02')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_wrong_source_no_touch(self):
        self.intent=replace(SEL,source_id='fixture:other')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_wrong_item_rev_no_touch(self):
        self.intent=replace(SEL,item_revision='rev-8')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_wrong_rights_epoch_no_touch(self):
        self.intent=replace(SEL,rights_epoch=8)
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_noncanonical_coord_no_touch(self):
        self.intent=self.expected=replace(SEL,coordinate='H6.S1.N1')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_wrong_registry_pin_no_touch(self):
        self.intent=self.expected=replace(SEL,registry_sha256=D(b'not-ariadne'))
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_write_never_admitted(self):
        self.intent=self.expected=replace(SEL,effect_class='WRITE')
        self.assertEqual(self.call()['reason'],'INDEPENDENT_INTENT_MISMATCH')
        self.assertEqual(self.events,[])
    def test_read_grant_denied_before_source(self):
        self.permissions['READ']=False
        self.assertEqual(self.call()['reason'],'READ_UNAUTHORIZED')
        self.assertEqual(self.events,['grant:READ'])
    def test_use_revoked_during_read(self):
        self.permissions['USE']=False
        self.assertEqual(self.call()['reason'],'USE_REVOKED')
        self.assertEqual(self.events,['grant:READ','source','grant:USE'])
    def test_return_revoked_after_use(self):
        self.permissions['RETURN']=False
        self.assertEqual(self.call()['reason'],'RETURN_REVOKED')
        self.assertEqual(self.events,['grant:READ','source','grant:USE','grant:RETURN'])
    def test_source_changed(self):
        self.raw=RAW+b' '
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_source_id_substituted(self):
        self.raw=json.dumps({'source_id':'fixture:b','coordinate':'H06.S01.N01'}).encode()
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'SOURCE_RECORD_MISMATCH')
    def test_source_coordinate_substituted(self):
        self.raw=json.dumps({'source_id':'fixture:one','coordinate':'H06.S01.N02'}).encode()
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'SOURCE_RECORD_MISMATCH')
    def test_oversize_input(self):
        self.raw=b' '+b'x'*65536
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_duplicate_unicode_decoded_key(self):
        self.raw=b'{"source_id":"fixture:one","coordinate":"H06.S01.N01","s\\u0065q":7,"seq":8}'
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_malformed_utf8(self):
        self.raw=b'{"source_id":"fixture:one","coordinate":"H06.S01.N01","bad":"\xff"}'
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_nan_refused(self):
        self.raw=b'{"source_id":"fixture:one","coordinate":"H06.S01.N01","num":NaN}'
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_unpaired_surrogate_refused(self):
        self.raw=b'{"source_id":"fixture:one","coordinate":"H06.S01.N01","x":"\\ud800"}'
        self.intent=self.expected=replace(SEL,source_sha256=D(self.raw))
        self.assertEqual(self.call()['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_callback_throws_is_hold(self):
        def bad(_):raise RuntimeError('not in transcript')
        self.assertEqual(self.call(grant_observer=bad)['reason'],'INPUT_OR_CALLBACK_UNVERIFIED')
    def test_no_original_receipt(self):
        z=original_return_review(mode=WORK,expected=SEL,original=None,readback=None,
           final_grant=GrantObservation(SEL,True,'RETURN','fixture',7))
        self.assertEqual(z['reason'],'ORIGINAL_RECEIPT_MISSING')
    def originals(self):
        r=dict(operation_id=SEL.operation_id,attempt_id=SEL.attempt_id,
            project_revision=SEL.project_revision,source_id=SEL.source_id,
            item_revision=SEL.item_revision,recipient=SEL.recipient,
            destination=SEL.destination,rights_epoch=SEL.rights_epoch,
            original_bytes_sha256=D(b'original'),effect_status='READ_ONLY',writer_epoch='epoch-9')
        return r,{**r,'receipt_kind':'ORIGINAL_READBACK'}
    def return_check(self,original=None,readback=None,final_grant=None):
        a,b=self.originals()
        a['receipt_kind']='ORIGINAL_OPERATION'
        return original_return_review(mode=WORK,expected=SEL,original=a if original is None else original,
            readback=b if readback is None else readback,
            final_grant=final_grant or GrantObservation(SEL,True,'RETURN','fixture',7))
    def test_receipt_match_still_local(self):
        z=self.return_check()
        self.assertEqual(z['status'],'LOCAL_ORIGINAL_ASSOCIATION_ONLY')
        self.assertEqual(z['original_operation_count_claimed'],0)
        self.assertFalse(z['receipt_issuer_attested'])
    def test_receipt_wrong_context(self):
        a,b=self.originals(); a['receipt_kind']='ORIGINAL_OPERATION'
        a['recipient']=b['recipient']='recipient-b'
        self.assertEqual(self.return_check(original=a,readback=b)['reason'],'INDEPENDENT_RECEIPT_CONTEXT')
    def test_receipt_wrong_item_revision(self):
        a,b=self.originals(); a['receipt_kind']='ORIGINAL_OPERATION'
        a['item_revision']=b['item_revision']='rev-8'
        self.assertEqual(self.return_check(original=a,readback=b)['reason'],'INDEPENDENT_RECEIPT_CONTEXT')
    def test_receipt_changed_bytes(self):
        a,b=self.originals(); a['receipt_kind']='ORIGINAL_OPERATION'
        b['original_bytes_sha256']=D(b'other')
        self.assertEqual(self.return_check(original=a,readback=b)['reason'],'ORIGINAL_READBACK_MISMATCH')
    def test_receipt_unknown_no_retry(self):
        a,b=self.originals(); a['receipt_kind']='ORIGINAL_OPERATION'
        a['effect_status']=b['effect_status']='UNKNOWN'
        self.assertEqual(self.return_check(original=a,readback=b)['reason'],'ORIGINAL_EFFECT_UNKNOWN_NO_RETRY')
    def test_receipt_cut_substitution(self):
        a,b=self.originals();a['receipt_kind']='SHREDDER_CUT'
        self.assertEqual(self.return_check(original=a,readback=b)['reason'],'WRONG_RECEIPT_KIND')
    def test_receipt_revoke(self):
        self.assertEqual(self.return_check(final_grant=GrantObservation(SEL,False,'RETURN','fixture',7))['reason'],'RETURN_RIGHTS_UNBOUND')
    def test_receipt_wrong_stage(self):
        self.assertEqual(self.return_check(final_grant=GrantObservation(SEL,True,'PREPARE','fixture',7))['reason'],'RETURN_RIGHTS_UNBOUND')
    def test_receipt_protected(self):
        a,b=self.originals();a['receipt_kind']='ORIGINAL_OPERATION'
        self.assertEqual(original_return_review(mode='PALACE',expected=SEL,original=a,readback=b,
            final_grant=GrantObservation(SEL,True,'RETURN','fixture',7))['reason'],'PROTECTED_SCOPE')

if __name__=='__main__':unittest.main()
