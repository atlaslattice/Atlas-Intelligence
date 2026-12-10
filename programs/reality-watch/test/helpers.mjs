import {seal} from '../index.mjs';
export const ROOM='atlas-krypton-work-demo';
export const NOW='2026-12-10T20:00:00Z';
export function workRoom(overrides={}){return {roomId:ROOM,kind:'work',optedIn:true,status:'open',maxMessages:1000,messageCount:120,members:['reality-watch-bot'],...overrides}}
export function workMessages(roomId=ROOM){return [
  {roomId,mode:'WORK',seq:38,memberId:'engineer-1',text:'MONDO compiler needs a reversible Shredder; inspect the source.'},
  {roomId,mode:'WORK',seq:40,memberId:'engineer-2',text:'Byte12 and ML2 storage checkpoints need lossless reconstruction.'},
  {roomId,mode:'WORK',seq:41,memberId:'engineer-3',text:'Graph Fabric and Ariadne source identities remain unchanged.'},
]}
export function watch(){return [{repo:'example-project/compiler',tags:['compiler','storage']},{repo:'example-project/spatial',tags:['spatial']}];}
export function release({repo='example-project/compiler',tag='v2.0.0',publishedAt='2026-12-10T12:00:00Z',license=true,id=777}={}){
  return {provider:'github',repository:repo,releaseId:id,tag,title:'Fixture - release',url:`https://github.com/${repo}/releases/tag/${tag}`,publishedAt,createdAt:'2026-12-10T10:00:00Z',prerelease:false,licenseSpdx:license?'Apache-2.0':null,licenseStatus:license?'REPO_LICENSE_DECLARED_DEPENDENCIES_UNREVIEWED':'LICENSE_UNKNOWN_HOLD',releaseSourceSha256:'a'.repeat(64),repoSourceSha256:'b'.repeat(64),releaseKey:seal('ATLAS/REALITY/WATCH/RELEASE/1',{repository:repo,releaseId:id,tag,publishedAt})}
}
export function hostFactory({messages=workMessages(),room=workRoom(),epochs=[9,9,9],onPost=()=>null,authorizeOverride=null,readbackOverride=null}={}){
  const posts=[],authCalls=[];let reads=0,auth=0;
  return {posts,authCalls,productionBrokerBound:true,publisherArmed:true,durableJournalBound:true,
    async authorize(args){authCalls.push(args);const n=auth++;const fallback={granted:true,scope:'WORK',roomId:args.roomId,principalId:args.principalId,action:args.action,issuerEpoch:epochs[Math.min(n,epochs.length-1)]};return authorizeOverride?authorizeOverride(args,n,fallback):fallback},
    async readWorkRoom(){reads++;return {room:{...room},messages}},
    async postWorkReply(args){onPost(args);const rec={...args,seq:room.messageCount+posts.length+1};posts.push(rec);return {posted:true,seq:rec.seq}},
    async readPostByRequestId({requestId}){const v=posts.find(x=>x.requestId===requestId);return readbackOverride?readbackOverride(v):v},
    get readCalls(){return reads}
  }
}
export function providerFixture(releases=[release()]){return {calls:[],async discover(repo){this.calls.push(repo);return releases.filter(r=>r.repository===repo)}}}
