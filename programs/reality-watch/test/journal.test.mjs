import test from 'node:test';import assert from 'node:assert/strict';import {mkdtemp,rm} from 'node:fs/promises';import path from 'node:path';import os from 'node:os';
import {MemoryJournal,FileJournal,eventJournalKey,RealityHold} from '../index.mjs';
const room='atlas-work-room',key='a'.repeat(64);
test('event journal keys domain-separated by room',()=>assert.notEqual(eventJournalKey(room,key),eventJournalKey('second-room',key)));
test('memory journal prepares exactly once',async()=>{let j=new MemoryJournal();assert.equal(await j.reserve(key,{requestId:'a'}),true);assert.equal(await j.reserve(key,{requestId:'a'}),false);assert.equal((await j.read(key)).state,'PREPARED')});
test('memory journal cannot update nonexistent entry',async()=>{let j=new MemoryJournal();await assert.rejects(j.update(key,{state:'ACKED'}),RealityHold)});
test('file journal survives cold instance',async()=>{let dir=await mkdtemp(path.join(os.tmpdir(),'rw-journal-'));try{let a=new FileJournal(dir);assert.equal(await a.reserve(key,{requestId:'a'}),true);let b=new FileJournal(dir);assert.equal(await b.reserve(key,{requestId:'a'}),false);assert.equal((await b.read(key)).state,'PREPARED');await b.update(key,{state:'ACKED',seq:15});assert.equal((await a.read(key)).seq,15)}finally{await rm(dir,{recursive:true,force:true})}});
