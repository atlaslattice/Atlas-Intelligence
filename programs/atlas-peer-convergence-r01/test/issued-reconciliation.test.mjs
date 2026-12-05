import test from 'node:test';
import assert from 'node:assert/strict';
import {makeDualIssuedGeometry} from '../src/dual-issued-geometry.mjs';
import {makeIssuedPageFromExistingFrame} from '../src/issued-page-r34.mjs';
import {snapshotIssuedScores} from '../src/strict-issued-capture.mjs';
import {ARIADNE_SHA256} from '../../atlas-geometry-one-r38/src/addresses.mjs';
const frame=()=>({issuer:'fixture',modelSha256:'a'.repeat(64),querySha256:'b'.repeat(64),sourceId:'source:1',sourceSha256:'c'.repeat(64),sourceEdition:'v1',registrySha256:ARIADNE_SHA256,scores:new Float64Array(1728)});
const dual=()=>({...frame(),requestId:'request/1',tenant:'tenant@site',logicalTarget:'atlas/one',contractVersion:'v1',scope:'WORK',purpose:'INFERENCE'});
test('preserve historical R35 scoped identifiers without widening R34 source grammar',()=>{
 const f=dual(),r=makeDualIssuedGeometry(f);
 assert.equal(r.status,'PREPARED_NOT_HOSTED');
 assert.equal(r.pr67.requestId,f.requestId);
 assert.equal(r.pr66.scores,r.pr67.scores);
 assert.equal(makeDualIssuedGeometry({...f,sourceEdition:'edition/v1'}).status,'HOLD');
});
test('explicit undefined binding fails closed, null and omitted remain unbound',()=>{
 const f=dual();
 assert.equal(makeDualIssuedGeometry(f,{expectedBinding:undefined}).status,'HOLD');
 for(const opts of [{},{expectedBinding:null}]) {
   const r=makeDualIssuedGeometry(f,opts);assert.equal(r.status,'PREPARED_NOT_HOSTED');assert.equal(r.expectedBindingMatched,false);
 }
});
test('R34 rejects coercible metadata without calling it',()=>{
 let calls=0;const r=makeIssuedPageFromExistingFrame({...frame(),issuer:{toString(){calls++;return 'fixture'}}});
 assert.equal(r.status,'HOLD');assert.equal(calls,0);
});
test('strict capture returns independent score and byte copies',()=>{
 const f=frame();f.scores[0]=-0;const c=snapshotIssuedScores(f.scores);
 const digest=c.rawDigest;const a=c.scores,b=c.beBytes;a[0]=33;b[0]=0;
 assert.ok(Object.is(c.scores[0],-0));assert.equal(c.beBytes[0],128);assert.equal(c.rawDigest,digest);
});
