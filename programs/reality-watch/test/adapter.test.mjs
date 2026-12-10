import test from 'node:test';import assert from 'node:assert/strict';
import {createSwarmChatAdapter,RealityHold} from '../index.mjs';
import {ROOM,workMessages,workRoom} from './helpers.mjs';
const make=({optedIn=true,kind='work'}={})=>createSwarmChatAdapter({
 principalId:'trusted-owner',botMemberId:'reality-watch-bot',
 authorize:async()=>({granted:false}),consent:async()=>({optedIn}),
 readRoom:async()=>({room:workRoom({kind}),members:[{memberId:'reality-watch-bot'}],messages:workMessages()})
});
test('adapter translates member objects and Work occurrences',async()=>{let x=await make().readWorkRoom({roomId:ROOM,maxMessages:10});assert(x.room.members.includes('reality-watch-bot'));assert(x.messages.every(m=>m.mode==='WORK'))});
test('adapter stops before reading nonconsenting room',async()=>{let x=await make({optedIn:false}).readWorkRoom({roomId:ROOM});assert.equal(x.messages.length,0);assert.equal(x.room.optedIn,false)});
test('adapter refuses non-Work source',async()=>await assert.rejects(make({kind:'social'}).readWorkRoom({roomId:ROOM}),RealityHold));
test('adapter cannot publish without host write binding',async()=>await assert.rejects(make().postWorkReply({}),RealityHold));
