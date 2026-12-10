import {assert,isSHA,isRoom,safeText,failClosed} from './protocol.mjs';
import {createKryptonPlan} from './engine.mjs';

// Parsing a conversational command never changes room subscriptions or performs
// provider calls. Only the current verified Work host can activate a response.
export function parseRealityCommand(raw){
  assert(typeof raw==='string'&&Buffer.byteLength(raw,'utf8')<=512,'COMMAND_TOO_LARGE');
  const input=raw.trim();
  if(/^@realitywatch\s+latest\s*$/i.test(input)) return {action:'LATEST'};
  const why=input.match(/^@realitywatch\s+why\s+([a-f0-9]{64})\s*$/i);
  if(why)return {action:'WHY',candidateKey:why[1].toLowerCase()};
  const alloy=input.match(/^@realitywatch\s+alloy\s+([a-f0-9]{64})\s*$/i);
  if(alloy)return {action:'ALLOY_PLAN',candidateKey:alloy[1].toLowerCase()};
  if(/^@realitywatch\s+help\s*$/i.test(input))return {action:'HELP'};
  return {action:'UNRECOGNIZED',status:'HOLD_NOT_A_SUPPORTED_COMMAND'};
}
export function answerRealityCommand({command,roomId,availableCandidates,selectedGapId='R17#37'}={}){
  assert(isRoom(roomId)&&Array.isArray(availableCandidates),'WORK_COMMAND_CONTEXT_REQUIRED');
  const c=command;
  if(c?.action==='HELP')return {status:'LOCAL_PREVIEW',answer:'@RealityWatch latest | why <64-hex candidate> | alloy <64-hex candidate>. All commands are read-only.'};
  if(c?.action==='LATEST')return {status:'LOCAL_PREVIEW',answer:availableCandidates.length?availableCandidates.map(x=>`${x.release.repository} ${x.release.tag}: ${x.candidateKey}`).join('\n'):'No qualified discovery candidates in this selected Work cut.'};
  if(c?.action!=='WHY'&&c?.action!=='ALLOY_PLAN')return failClosed('UNSUPPORTED_COMMAND');
  assert(isSHA(c.candidateKey),'CANDIDATE_KEY_INVALID');
  const candidate=availableCandidates.find(x=>x.candidateKey===c.candidateKey&&x.roomId===roomId);
  if(!candidate)return failClosed('CANDIDATE_NOT_SELECTED');
  if(c.action==='WHY')return {status:'LOCAL_PREVIEW',answer:`Matched exact declared topic labels: ${candidate.tags.map(x=>safeText(x,40)).join(', ')}. Work references: ${candidate.signals.map(x=>'#'+x.seq).join(' ')}. This is not neural semantic proof.`};
  const plan=createKryptonPlan(candidate,{selectedGapId});
  return {status:'KRYPTON_REVIEW_HOLD',plan,answer:`A+B+C=D candidate ${plan.planKey}; ${plan.status}; original donor tree, license dependencies, sandbox tests, and owner acceptance remain required.`};
}
