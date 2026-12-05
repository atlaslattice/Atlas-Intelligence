import test from 'node:test';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {mkdtempSync, writeFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
const target=process.env.R37_TEST_TARGET||join(dirname(fileURLToPath(import.meta.url)),'source-map.test.mjs');
const R='ATLAS_R37_ORIGINAL_REGISTRY', E='ATLAS_R37_ORIGINAL_EXPLORER';
function run(config){
 const env={...process.env}; delete env[R]; delete env[E]; delete env.NODE_OPTIONS; delete env.NODE_TEST_CONTEXT;
 Object.assign(env,config);
 const args=[...(process.execArgv.includes('--jitless')?['--jitless']:[]),'--test',target];
 const p=spawnSync(process.execPath,args,{env,encoding:'utf8',timeout:10000});
 assert.ifError(p.error);assert.equal(p.signal,null);
 return p;
}
const dir=mkdtempSync(join(tmpdir(),'r37-config-'));
const valid=join(dir,'synthetic.json'),missing=join(dir,'missing');
writeFileSync(valid,'{}');
test.after(()=>rmSync(dir,{recursive:true,force:true}));
test('no configured paths allows public-only tests',()=>{
 const p=run({}); assert.equal(p.status,0,p.stdout);assert.match(p.stdout,/# skipped [45]\b/);
});
for(const [name,config] of [
 ['registry only',{[R]:valid}],['explorer only',{[E]:valid}],['both empty',{[R]:'',[E]:''}],
 ['both absent files',{[R]:missing,[E]:missing}],['registry readable, explorer missing',{[R]:valid,[E]:missing}],
 ['registry missing, explorer readable',{[R]:missing,[E]:valid}]
])test(name+' must fail explicitly',()=>{
 const p=run(config);assert.equal(p.status,1,p.stdout);
 assert.match(p.stdout,/not ok \d+ - explicit owner source configuration must be readable/);
 assert.ok(!p.stdout.includes(dir),'private path must not appear in receipt');
});
test('two readable synthetic files fail exact source qualification',()=>{
 const p=run({[R]:valid,[E]:valid});assert.equal(p.status,1,p.stdout);
 assert.match(p.stdout,/not ok \d+ - owner source pin and all 1728 original Work jobs/);
});
