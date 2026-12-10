import {assert,isRoom,isKey,RealityHold} from './protocol.mjs';

// The connected broker returns members as objects and messages as exact Work
// occurrences. This adapter does not create a broker, join a room, bypass a hop
// limit, install a bot member, or infer account authentication from a byline.
export function createSwarmChatAdapter({readRoom,postReply,readByRequest,authorize,consent,principalId,botMemberId,durableJournalBound=false,publisherArmed=false}={}){
  assert(typeof readRoom==='function'&&typeof authorize==='function'&&typeof consent==='function','BROKER_ADAPTER_REQUIRED');
  assert(isKey(principalId)&&isKey(botMemberId),'BOT_IDENTITY_REQUIRED');
  const productionBrokerBound=typeof postReply==='function'&&typeof readByRequest==='function';
  return Object.freeze({productionBrokerBound,durableJournalBound,publisherArmed,
    authorize:async({roomId,principalId:principal,action})=>authorize({roomId,principalId:principal,action}),
    async readWorkRoom({roomId,maxMessages=50}){
      assert(isRoom(roomId)&&Number.isInteger(maxMessages)&&maxMessages>=1&&maxMessages<=60,'ROOM_READ_BOUND');
      const roomPolicy=await consent({roomId,principalId});
      if(!roomPolicy?.optedIn)return {room:{roomId,kind:'unknown',optedIn:false},messages:[]};
      // The host-provided readRoom is required to consult the authenticated
      // room catalog before fetching bodies for any non-Work room.
      const s=await readRoom({roomId,maxMessages,scope:'WORK'});
      if(s.room?.kind!=='work')throw new RealityHold('NONWORK_ROOM_REFUSED');
      const members=(s.members||[]).map(x=>x?.memberId).filter(x=>typeof x==='string');
      const messages=(s.messages||[]).slice(-maxMessages).map(m=>({
        roomId,mode:'WORK',seq:m.seq,memberId:m.memberId,text:m.text
      }));
      return {room:{roomId,kind:'work',optedIn:true,status:s.room.status,messageCount:s.room.messageCount,maxMessages:s.room.maxMessages,members},messages};
    },
    async postWorkReply(args){assert(productionBrokerBound&&publisherArmed,'BROKER_PUBLISH_NOT_ARMED');return postReply(args)},
    async readPostByRequestId(args){assert(typeof readByRequest==='function','BROKER_READBACK_UNBOUND');return readByRequest(args)}
  });
}
