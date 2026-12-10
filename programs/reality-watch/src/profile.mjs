import {assert, isRoom, isSHA, strictUInt, hashBytes, seal, safeText, iso, RealityHold} from './protocol.mjs';

// Exact named Work topics, not BM25, embedding similarity, node placement or authority.
// A future host can inject a validated geometric/encoder match, but it must not
// silently replace these source-linked candidate labels or grant native actions.
export const TOPICS = Object.freeze({
  byte12:['byte12','compact','storage'],
  mondo:['mondo','compiler','shredder'],
  'goldentrace':['goldentrace','tracing','observability'],
  'h06':['h06','security','policy'],
  'kintsugi':['kintsugi','recovery','storage'],
  'archify':['archify','integration'],
  'ariadne':['ariadne','geometry'],
  'one canvas':['one-canvas','interface'],
  'gamefabric':['gamefabric','spatial'],
  'qdrant':['qdrant','vector-index'],
  'ml2':['ml2','storage','checkpoint'],
  'bluetooth':['bluetooth','device'],
  'linux':['linux','kernel'],
  'npu':['npu','acceleration'],
  'rust':['rust','language'],
  'godot':['godot','spatial'],
  'tracing':['tracing','observability'],
  'security':['security','policy'],
  'calendar':['calendar','scheduling'],
});
export function createRoomProfile({room, messages, selectedTopics=[], maxMessages=60}){
  assert(room?.kind==='work'&&isRoom(room.roomId),'WORK_SCOPE_REQUIRED');
  assert(room.optedIn===true,'ROOM_OPT_IN_REQUIRED');
  assert(Array.isArray(messages)&&messages.length<=maxMessages,'BOUNDED_MESSAGES_REQUIRED');
  assert(Array.isArray(selectedTopics)&&selectedTopics.length<=16,'TOPICS_BOUND');
  const topicEvidence=new Map(),seenSeq=new Set(),occurrences=[];
  for(const m of messages){
    assert(m && m.mode==='WORK'&&m.roomId===room.roomId&&strictUInt(m.seq,1e9)&&m.seq>0,'INVALID_WORK_SOURCE');
    assert(!seenSeq.has(m.seq),'DUPLICATE_OCCURRENCE');seenSeq.add(m.seq);
    assert(typeof m.text==='string'&&Buffer.byteLength(m.text)<=32_768,'BODY_TOO_LARGE');
    const bodySha=hashBytes(Buffer.from(m.text,'utf8'));
    const lower=m.text.toLowerCase();
    for(const [term,tags] of Object.entries(TOPICS)){
      if(new RegExp('(^|[^a-z0-9])'+term.replace(/[-/\\^$*+?.()|[\]{}]/g,'\\$&')+'($|[^a-z0-9])').test(lower)){
        for(const tag of tags){const rows=topicEvidence.get(tag)||[];if(!rows.includes(m.seq)){rows.push(m.seq);topicEvidence.set(tag,rows)}}
      }
    }
    occurrences.push({seq:m.seq,source_sha256:bodySha,source_kind:'WORK'});
  }
  for(const tag of selectedTopics){assert(typeof tag==='string'&&/^[a-z0-9-]{1,40}$/.test(tag),'BAD_DECLARED_TAG');const rows=topicEvidence.get(tag)||[];topicEvidence.set(tag,rows)}
  const topics=[...topicEvidence].map(([tag,seqs])=>({tag,seqs:seqs.sort((a,b)=>a-b),basis:seqs.length?'EXACT_WORK_LABEL':'ROOM_DECLARED'})).sort((a,b)=>a.tag.localeCompare(b.tag));
  const sourceCut=seal('ATLAS/REALITY/WATCH/WORKCUT/1',{roomId:room.roomId,occurrences});
  return Object.freeze({schema:'reality.room-profile/v1',roomId:room.roomId,optedIn:true,topics,sourceCut,sourceCount:occurrences.length,sourceSeqs:occurrences.map(x=>x.seq),gradedAs:'EXACT_LABEL_CANDIDATE_ONLY',ariadne:'UNASSIGNED',graph:'PENDING',qdrant:'UNBOUND',scope:'WORK'});
}
export const CURATED_REPOS=Object.freeze([
  {repo:'lemonade-sdk/lemonade',tags:['npu','acceleration','compiler']},
  {repo:'mlflow/mlflow',tags:['tracing','observability','checkpoint']},
  {repo:'valkey-io/valkey',tags:['storage','checkpoint']},
  {repo:'qdrant/qdrant',tags:['vector-index','storage']},
  {repo:'godotengine/godot',tags:['godot','spatial','gamefabric']},
  {repo:'open-telemetry/opentelemetry-collector',tags:['tracing','observability']},
  {repo:'facebook/zstd',tags:['compact','storage']},
  {repo:'rust-lang/rust',tags:['rust','language','compiler']},
  {repo:'astral-sh/uv',tags:['language','compiler']},
]);
