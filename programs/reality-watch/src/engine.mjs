import {assert, iso, isRepoName, isRoom, isSHA, seal, safeText, RealityHold, failClosed} from './protocol.mjs';

function sameRepo(a,b){return a.toLowerCase()===b.toLowerCase()}
export function matchRelease({profile,release,watchEntry,now,days=45}){
  assert(profile?.scope==='WORK' && profile.optedIn===true && isRoom(profile.roomId),'ROOM_PROFILE_UNBOUND');
  assert(isRepoName(watchEntry?.repo) && Array.isArray(watchEntry.tags),'WATCH_PROFILE_UNBOUND');
  assert(release?.provider==='github' && sameRepo(release.repository,watchEntry.repo),'RELEASE_SOURCE_UNBOUND');
  iso(release.publishedAt);iso(now);
  const ageMs=Date.parse(now)-Date.parse(release.publishedAt);
  assert(ageMs>=-5*60*1000,'FUTURE_RELEASE_HOLD');
  if(ageMs>days*86400000)return failClosed('OUTSIDE_SELECTED_PUBLICATION_WINDOW');
  const actual=profile.topics.filter(t=>watchEntry.tags.includes(t.tag));
  if(!actual.length)return failClosed('NO_EXACT_TOPIC_OVERLAP');
  const selectedSignals=actual.flatMap(t=>t.seqs.map(seq=>({seq,tag:t.tag}))).slice(0,32);
  const candidateKey=seal('ATLAS/REALITY/WATCH/CANDIDATE/1',{
    roomId:profile.roomId,releaseKey:release.releaseKey,sourceCut:profile.sourceCut,matchedTags:actual.map(t=>t.tag)
  });
  // Stable delivery identity intentionally excludes evolving room source cuts.
  // A room may discuss more topics without re-announcing the same release.
  const deliveryKey=seal('ATLAS/REALITY/WATCH/DELIVERY/1',{roomId:profile.roomId,repository:release.repository.toLowerCase(),releaseId:release.releaseId});
  const humanDescription=`${safeText(release.repository)} ${safeText(release.tag)} may be relevant to ${actual.map(t=>safeText(t.tag)).join(', ')}.`;
  const licenseVerified=release.licenseStatus==='REPO_LICENSE_DECLARED_DEPENDENCIES_UNREVIEWED';
  return Object.freeze({
    status:licenseVerified?'DISCOVERY_CANDIDATE':'LICENSE_UNKNOWN_HOLD',ready:false,
    type:'atlas.reality-watch.candidate/v1',roomId:profile.roomId,
    releaseKey:release.releaseKey,candidateKey,deliveryKey,sourceCut:profile.sourceCut,
    release:{repository:release.repository,tag:release.tag,url:release.url,publishedAt:release.publishedAt,licenseSpdx:release.licenseSpdx,licenseStatus:release.licenseStatus,repoSourceSha256:release.repoSourceSha256,releaseSourceSha256:release.releaseSourceSha256},
    signals:selectedSignals,tags:actual.map(t=>t.tag),
    headline:humanDescription,
    relevanceGrade:'EXACT_VERSIONED_LABEL_OVERLAP_NOT_SEMANTIC_PROOF',
    publisherAuthority:'NONE',shredderAdmission:'HOLD_WHOLE_REPO_LICENSE_DEPENDENCIES_AND_TESTS',
    deployment:'NOT_ATTEMPTED',autoMerge:false,
    sourceSha256:seal('ATLAS/REALITY/WATCH/SOURCEBIND/1',{repo:release.repository,releaseKey:release.releaseKey,room:profile.roomId,sourceCut:profile.sourceCut})
  });
}
export function buildDigest({profile,releaseRecords,watchlist,now,maxCandidates=3}){
  assert(Array.isArray(releaseRecords)&&Array.isArray(watchlist)&&maxCandidates<=10&&maxCandidates>0,'BAD_FEED_INPUT');
  const byRepo=new Map(watchlist.map(x=>[x.repo.toLowerCase(),x]));const out=[];
  for(const release of releaseRecords){
    const watchEntry=byRepo.get(release.repository?.toLowerCase());if(!watchEntry)continue;
    const c=matchRelease({profile,release,watchEntry,now});if(c.status==='DISCOVERY_CANDIDATE'||c.status==='LICENSE_UNKNOWN_HOLD')out.push(c);
  }
  out.sort((a,b)=> b.release.publishedAt.localeCompare(a.release.publishedAt) || a.candidateKey.localeCompare(b.candidateKey));
  const unique=new Map();for(const x of out){const key=x.releaseKey;if(!unique.has(key))unique.set(key,x)}
  return [...unique.values()].slice(0,maxCandidates);
}
export function renderChatMessage(candidate,{roomId,asOf}){
  assert(candidate?.type==='atlas.reality-watch.candidate/v1'&&candidate.roomId===roomId,'WRONG_SELECTED_ROOM');iso(asOf);
  const r=candidate.release;
  // Only structural templates + bounded audited fields; no release notes or Work bodies.
  const text=[
    'Reality Watch | Open-source release discovery (candidate; not deployed)',
    `Release: ${safeText(r.repository,90)} ${safeText(r.tag,65)}`,
    `Published: ${r.publishedAt}`,
    `Primary release: ${r.url}`,
    `Work topic labels: ${candidate.tags.map(safeTextTag).join(', ')}`,
    `Room sources: ${[...new Set(candidate.signals.map(s=>s.seq))].sort((a,b)=>a-b).map(x=>'#'+x).join(' ') || 'ROOM_DECLARED_ONLY'}`,
    `License: ${r.licenseSpdx||'UNKNOWN'} (dependency and rights review pending)`,
    'Krypton Shredder: HOLD until whole repository, pinned commit/tree, license/dependencies, and sandbox checks pass.',
    'State: source-linked suggestion only; no imports, execution, merge, training or host authorization.',
    `Candidate ID: ${candidate.candidateKey}`
  ].join('\n');
  assert(Buffer.byteLength(text,'utf8')<=2500,'OUTPUT_TOO_LARGE');return text;
}
function safeTextTag(s){return safeText(s,40)}
export function createKryptonPlan(candidate,{selectedGapId,sourceManifest=null}={}){
  assert(candidate?.type==='atlas.reality-watch.candidate/v1','CANDIDATE_REQUIRED');
  assert(typeof selectedGapId==='string'&&/^[A-Za-z0-9_.:#/-]{1,120}$/.test(selectedGapId),'GAP_ID_REQUIRED');
  const hasSource=sourceManifest && isSHA(sourceManifest.treeSha256) && /^[a-f0-9]{40}$/.test(sourceManifest.commitSha||'') && Number.isInteger(sourceManifest.fileCount) && sourceManifest.fileCount>0;
  const plan={schema:'atlas.krypton.shredder.plan/v1',candidateKey:candidate.candidateKey,archifyGap:selectedGapId,
    A:{type:'existing_archify_gap',ref:selectedGapId,status:'SOURCE_SELECTED_PENDING_OWNER'},
    B:{type:'whole_open_source_donor',repo:candidate.release.repository,tag:candidate.release.tag,commitSha:hasSource?sourceManifest.commitSha:null,treeSha256:hasSource?sourceManifest.treeSha256:null,license:candidate.release.licenseSpdx},
    C:{type:'novel_typed_bridge',proposal:`Compare ${candidate.tags.join(', ')} source interfaces against exact gap; preserve originals, tests and rollback`,status:'PROPOSED_UNTESTED'},
    D:{type:'integrated_candidate',state:'NOT_BUILT',tests:0,hosted:false},
    originalSourcePreserved:true,automaticCodeIngestion:false,automaticMerge:false,automaticDeployment:false,
    status:hasSource?'HOLD_LICENSE_DEPENDENCY_SANDBOX_AND_OWNER_REVIEW':'HOLD_WHOLE_REPOSITORY_COMMIT_AND_TREE_UNBOUND',
    goldenTrace:'CANDIDATE_ONLY',ariadne:'UNASSIGNED',graph:'PROPOSED',qdrant:'UNBOUND',sourceCodeDownloaded:false};
  return Object.freeze({...plan,planKey:seal('ATLAS/REALITY/WATCH/KRYPTONPLAN/1',plan)});
}
