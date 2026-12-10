import {createHash} from 'node:crypto';

export const ED = 'atlas.reality-watch/v0.1';
export const MODES = Object.freeze({preview:'PREVIEW_ONLY', publish:'OPT_IN_PUBLISH', handoff:'KRYPTON_REVIEW_HOLD'});
export class RealityHold extends Error {
  constructor(code, details = '') {super(code); this.name='RealityHold'; this.code=code; this.details=String(details).slice(0,240);}
}
export function assert(ok, code) {if (!ok) throw new RealityHold(code);}
export const strictUInt = (x, max=Number.MAX_SAFE_INTEGER) => typeof x==='number' && Number.isSafeInteger(x) && x>=0 && x<=max;
export const isSHA = x=>typeof x==='string' && /^[a-f0-9]{64}$/.test(x);
export const isKey = x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,100}$/.test(x);
export const isRepoName = x=>typeof x==='string'&&/^[A-Za-z0-9_.-]{1,60}\/[A-Za-z0-9_.-]{1,100}$/.test(x)&&!x.includes('..');
export const isRoom = x=>typeof x==='string'&&/^[a-z0-9][a-z0-9-]{0,79}$/.test(x);
export function hashBytes(b){assert(Buffer.isBuffer(b)||b instanceof Uint8Array||typeof b==='string','BAD_HASH_INPUT');return createHash('sha256').update(b).digest('hex')}
export function canonical(x){
  if (x===null) return 'null';
  if (typeof x==='string' || typeof x==='boolean') return JSON.stringify(x);
  if (typeof x==='number'){assert(Number.isSafeInteger(x),'UNSAFE_NUMBER');return JSON.stringify(x)}
  if (Array.isArray(x))return '['+x.map(canonical).join(',')+']';
  assert(x && typeof x==='object' && Object.getPrototypeOf(x)===Object.prototype, 'BAD_RECORD');
  const keys=Object.keys(x).sort();
  assert(!keys.some(k=>['__proto__','constructor','prototype'].includes(k)),'POISON_KEY');
  return '{'+keys.map(k=>`${JSON.stringify(k)}:${canonical(x[k])}`).join(',')+'}';
}
export function seal(domain, object){assert(typeof domain==='string'&&/^[A-Z0-9/.-]{3,100}$/.test(domain),'BAD_SEAL_DOMAIN');const b=Buffer.from(canonical(object),'utf8'),size=Buffer.alloc(8);size.writeBigUInt64BE(BigInt(b.length));return hashBytes(Buffer.concat([Buffer.from(domain+'\0'),size,b]));}
export function safeText(s,max=120){assert(typeof s==='string','NOT_TEXT');return s.normalize('NFKC').replace(/[\x00-\x1F\x7F<>`]/g,' ').replace(/\s+/g,' ').slice(0,max).trim()}
export function iso(s){assert(typeof s==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(s),'BAD_TIMESTAMP');const n=Date.parse(s);assert(Number.isFinite(n)&&new Date(n).toISOString().slice(0,19)===s.slice(0,19),'BAD_TIMESTAMP');return s}
export function requireRecord(x, keys){assert(x && typeof x==='object' && !Array.isArray(x) && Object.getPrototypeOf(x)===Object.prototype,'BAD_RECORD');for(const k of keys) assert(Object.hasOwn(x,k),`MISSING_${k}`);return x}
export function strictJson(raw,max=1024*1024){
  assert(typeof raw==='string'||Buffer.isBuffer(raw),'BAD_JSON_BYTES');const b=Buffer.from(raw);assert(b.length<=max,'JSON_TOO_LARGE');
  // For external GitHub JSON the provider's REST client handles decoding. Untrusted
  // provenance is hashed from *raw* response bytes before JSON.parse is called.
  let parsed;try{parsed=JSON.parse(b.toString('utf8'))}catch{throw new RealityHold('JSON_INVALID')}
  return parsed;
}
export function failClosed(reason, extras={}){return Object.freeze({status:'HOLD',reason,...extras,ready:false,dispatched:false,published:false})}
