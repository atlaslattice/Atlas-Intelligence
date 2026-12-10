import {open,readFile,mkdir,rename} from 'node:fs/promises';
import path from 'node:path';
import {assert,isSHA,isRoom,isKey,failClosed,seal} from './protocol.mjs';

export class MemoryJournal {
  constructor(){this.map=new Map()}
  async read(key){return this.map.get(key)||null}
  async reserve(key,record){assert(isSHA(key),'JOURNAL_KEY_INVALID');if(this.map.has(key))return false;this.map.set(key,{...record,state:'PREPARED'});return true}
  async update(key,record){assert(this.map.has(key),'JOURNAL_NOT_PREPARED');this.map.set(key,{...this.map.get(key),...record})}
}
// Filesystem-backed local reference. Opening a unique file with wx gives a
// collision-resistant reservation; outcome uncertain is sticky until reconciled.
// Production requires an existing broker-owned durable atomic journal instead.
export class FileJournal {
  constructor(root){assert(typeof root==='string'&&path.isAbsolute(root),'JOURNAL_ROOT_REQUIRED');this.root=root}
  location(key){assert(isSHA(key),'JOURNAL_KEY_INVALID');return path.join(this.root,key.slice(0,2),`${key}.json`)}
  async read(key){try{return JSON.parse(await readFile(this.location(key),'utf8'))}catch(e){if(e?.code==='ENOENT')return null;throw e}}
  async reserve(key,record){const file=this.location(key);await mkdir(path.dirname(file),{recursive:true,mode:0o700});let handle;try{handle=await open(file,'wx',0o600)}catch(e){if(e?.code==='EEXIST')return false;throw e}try{await handle.writeFile(JSON.stringify({...record,state:'PREPARED'}));await handle.sync()}finally{await handle.close()}return true}
  async update(key,record){const previous=await this.read(key);assert(previous!==null,'JOURNAL_NOT_PREPARED');const file=this.location(key),tmp=file+'.tmp-'+process.pid;const h=await open(tmp,'wx',0o600);try{await h.writeFile(JSON.stringify({...previous,...record}));await h.sync()}finally{await h.close()}await rename(tmp,file)}
}
export function eventJournalKey(roomId,candidateKey){assert(isRoom(roomId)&&isSHA(candidateKey),'JOURNAL_CONTEXT_INVALID');return seal('ATLAS/REALITY/WATCH/POSTINTENT/1',{roomId,candidateKey})}
