// Synthetic example: no network, host app, credentials, Work posting or shredder execution.
import {runRealityWatchCycle,MemoryJournal} from '../index.mjs';
const roomId='atlas-krypton-work-demo',principalId='fixture-owner',botMemberId='reality-watch-bot';
const room={roomId,kind:'work',optedIn:true,status:'open',maxMessages:1000,messageCount:3,members:[botMemberId]};
const messages=[
  {roomId,mode:'WORK',seq:1,memberId:'fixture-peer',text:'MONDO compiler source review requested.'},
  {roomId,mode:'WORK',seq:2,memberId:'fixture-peer',text:'Byte12 and ML2 source storage are being discussed.'}
];
const h={publisherArmed:false,productionBrokerBound:false,durableJournalBound:false,
 async authorize({roomId:rid,principalId:p,action}){return {granted:true,scope:'WORK',roomId:rid,principalId:p,action,issuerEpoch:1}},
 async readWorkRoom(){return {room,messages}}
};
const dummy={async discover(repo){if(repo!=='example/compiler')return [];return [{provider:'github',repository:repo,releaseId:7,tag:'v0.0.0-fixture',title:'Synthetic compiler test release',url:'https://github.com/example/compiler/releases/tag/v0.0.0-fixture',publishedAt:'2026-12-10T08:00:00Z',createdAt:'2026-12-10T07:00:00Z',licenseSpdx:'MIT',licenseStatus:'REPO_LICENSE_DECLARED_DEPENDENCIES_UNREVIEWED',releaseSourceSha256:'a'.repeat(64),repoSourceSha256:'b'.repeat(64),releaseKey:'c'.repeat(64)}]}};
const result=await runRealityWatchCycle({host:h,github:dummy,roomId,principalId,botMemberId,now:'2026-12-10T20:00:00Z',watchlist:[{repo:'example/compiler',tags:['compiler']}],journal:new MemoryJournal()});
console.log(JSON.stringify({status:result.status,sourceCut:result.profile.sourceCut,candidates:result.previews.map(x=>({source:x.candidate.release.url,license:x.candidate.release.licenseSpdx,tag:x.candidate.release.tag,krypton:x.kryptonPlan.status,chatText:x.chatText})),posted:result.published.length,externalEffects:result.effects},null,2));
