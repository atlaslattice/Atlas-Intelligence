import {assert, strictUInt, isRoom, isKey, seal, RealityHold, failClosed} from './protocol.mjs';
import {createRoomProfile,CURATED_REPOS} from './profile.mjs';
import {buildDigest,renderChatMessage,createKryptonPlan} from './engine.mjs';
import {MemoryJournal,eventJournalKey} from './journal.mjs';

function validGrant(g,{roomId,principalId,action,selectedEpoch=null}){
  return !!g && g.granted===true && g.scope==='WORK' && g.roomId===roomId && g.principalId===principalId && g.action===action && strictUInt(g.issuerEpoch) && (selectedEpoch===null || g.issuerEpoch===selectedEpoch);
}
export async function runRealityWatchCycle({host,github,roomId,principalId,botMemberId,now,watchlist=CURATED_REPOS,journal=new MemoryJournal(),mode='PREVIEW_ONLY',maxCandidates=3,selectedGapId='R17#37'}={}){
  assert(host&&typeof host.readWorkRoom==='function'&&typeof host.authorize==='function','HOST_PORT_UNBOUND');
  assert(github&&typeof github.discover==='function','RELEASE_FEED_UNBOUND');
  assert(isRoom(roomId)&&isKey(principalId)&&isKey(botMemberId),'HOST_CONTEXT_INVALID');
  assert(mode==='PREVIEW_ONLY'||mode==='OPT_IN_PUBLISH','MODE_UNSUPPORTED');
  assert(Array.isArray(watchlist)&&watchlist.length>0&&watchlist.length<=12,'WATCHLIST_BOUND');
  const readGrant=await host.authorize({roomId,principalId,action:'READ'});
  if(!validGrant(readGrant,{roomId,principalId,action:'READ'}))return failClosed('CURRENT_WORK_READ_DENIED');
  const data=await host.readWorkRoom({roomId,maxMessages:50});
  const room=data?.room; if(!room||room.roomId!==roomId||room.kind!=='work'||!room.optedIn)return failClosed('ROOM_NOT_OPTED_IN_WORK');
  assert(Array.isArray(data.messages),'ROOM_SOURCE_UNAVAILABLE');
  const peerWorkMessages=data.messages.filter(m=>m.memberId!==botMemberId);
  const profile=createRoomProfile({room,messages:peerWorkMessages});
  const releases=[];const sourceFailures=[];
  const activeTags=new Set(profile.topics.map(x=>x.tag));
  const relevantRepos=watchlist.filter(item=>item.tags.some(tag=>activeTags.has(tag)));
  for(const item of relevantRepos){
    try{const found=await github.discover(item.repo);assert(Array.isArray(found)&&found.length<=3,'RELEASE_LIST_BOUND');releases.push(...found)}
    catch(e){sourceFailures.push({repo:item.repo,reason:e instanceof RealityHold?e.code:'FEED_UNAVAILABLE'})}
  }
  const candidates=buildDigest({profile,releaseRecords:releases,watchlist,now,maxCandidates});
  const previews=candidates.map(c=>({candidate:c,chatText:renderChatMessage(c,{roomId,asOf:now}),kryptonPlan:createKryptonPlan(c,{selectedGapId})}));
  const publishable=candidates.filter(c=>c.status==='DISCOVERY_CANDIDATE');
  if(mode==='PREVIEW_ONLY')return {status:'PREVIEW_ONLY',roomId,profile,previews,sourceFailures,published:[],effects:0};
  if(host.productionBrokerBound!==true || typeof host.postWorkReply!=='function'||typeof host.readPostByRequestId!=='function'||host.publisherArmed!==true || host.durableJournalBound!==true) return {status:'PUBLISHER_NOT_BOUND_HOLD',roomId,profile,previews,sourceFailures,published:[],effects:0};
  assert(room.status==='open'&&strictUInt(room.maxMessages)&&strictUInt(room.messageCount)&&room.messageCount<room.maxMessages,'ROOM_BUDGET_EXHAUSTED');
  assert(Array.isArray(room.members) && room.members.includes(botMemberId),'BOT_MEMBER_NOT_ENROLLED');
  const published=[];
  for(const candidate of publishable.slice(0,1)){
    const parentSeq=profile.sourceSeqs.at(-1);
    if(!strictUInt(parentSeq)||parentSeq===0){published.push({status:'HOLD_NO_REAL_PEER_PARENT'});continue}
    const requestId='reality-watch-'+candidate.deliveryKey.slice(0,48);
    const body=renderChatMessage(candidate,{roomId,asOf:now});
    const intentKey=eventJournalKey(roomId,candidate.deliveryKey);
    const existing=await journal.read(intentKey);
    if(existing){
      if(existing.state==='ACKED'){published.push({status:'ALREADY_PUBLISHED',requestId});continue}
      // Recover *original* bytes and request, never reinterpret a newer room cut.
      let recovered=null;try{recovered=await host.readPostByRequestId({roomId,requestId:existing.requestId})}catch{}
      if(recovered && recovered.text===existing.body && recovered.requestId===existing.requestId && recovered.parentSeq===existing.parentSeq && recovered.memberId===botMemberId && strictUInt(recovered.seq)){
        await journal.update(intentKey,{state:'ACKED',seq:recovered.seq});
        published.push({status:'RECOVERED_ACCEPTED_READBACK',requestId,seq:recovered.seq});
      }else published.push({status:'UNKNOWN_OUTCOME_RECONCILE_NO_RETRY',requestId});
      continue
    }
    const grant=await host.authorize({roomId,principalId,action:'PUBLISH'});
    if(!validGrant(grant,{roomId,principalId,action:'PUBLISH',selectedEpoch:readGrant.issuerEpoch})){published.push({status:'CURRENT_WORK_PUBLISH_DENIED'});continue}
    const fresh=await host.readWorkRoom({roomId,maxMessages:1});
    if(fresh.room?.status!=='open'||fresh.room?.messageCount>=fresh.room?.maxMessages||!fresh.room?.members?.includes(botMemberId)){published.push({status:'ROOM_LIMIT_CHANGED_HOLD'});continue}
    const recheck=await host.authorize({roomId,principalId,action:'PUBLISH'});
    if(!validGrant(recheck,{roomId,principalId,action:'PUBLISH',selectedEpoch:grant.issuerEpoch})){published.push({status:'CURRENT_WORK_PUBLISH_DENIED'});continue}
    if(!await journal.reserve(intentKey,{candidateKey:candidate.candidateKey,roomId,requestId,parentSeq,bodySha256:seal('ATLAS/REALITY/WATCH/BODY/1',{body}),body,issuerEpoch:grant.issuerEpoch})){published.push({status:'PREPARE_COLLISION'});continue}
    try{
      const result=await host.postWorkReply({roomId,memberId:botMemberId,requestId,parentSeq,text:body,kind:'context',topic:'Reality Watch release discovery'});
      if(!result?.posted||!strictUInt(result.seq)||result.seq===0)throw new RealityHold('UNCONFIRMED_POST');
      const ack=await host.readPostByRequestId({roomId,requestId});
      if(!ack || ack.text!==body || ack.parentSeq!==parentSeq || ack.memberId!==botMemberId || ack.seq!==result.seq)throw new RealityHold('POST_READBACK_MISMATCH');
      await journal.update(intentKey,{state:'ACKED',seq:ack.seq});
      published.push({status:'ACCEPTED_READBACK_VERIFIED',seq:ack.seq,requestId});
    }catch{
      await journal.update(intentKey,{state:'UNKNOWN'});
      published.push({status:'UNKNOWN_OUTCOME_RECONCILE_NO_RETRY',requestId});
    }
  }
  return {status:'CYCLE_FINISHED',roomId,profile,previews,sourceFailures,published,effects:published.filter(x=>x.status==='ACCEPTED_READBACK_VERIFIED').length};
}
