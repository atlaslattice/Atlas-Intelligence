import test from 'node:test';import assert from 'node:assert/strict';
import {GitHubReleaseClient,RealityHold} from '../index.mjs';
const repo='example-project/compiler',releaseId=98;
function mockFetch({badRepo=false,license='Apache-2.0',tag='v1.2.3',status=200,rate=false,replaceUrl=null,publishedAt='2026-12-10T11:00:00Z',headerEtag='"etag"'}={}){
 const calls=[];const f=async(url,{headers,redirect,method})=>{
  calls.push({url,headers,redirect,method});
  if(rate)return {status:429,headers:{get:()=>null},text:async()=>''};
  const isReleases=url.includes('/releases?');const body=isReleases?[{id:releaseId,tag_name:tag,name:'Release 1.2.3',draft:false,prerelease:false,published_at:publishedAt,created_at:'2026-12-10T10:00:00Z',html_url:replaceUrl||`https://github.com/${repo}/releases/tag/${tag}`}]:{full_name:badRepo?'attacker/evil':repo,license:license?{spdx_id:license}:null};
  if(headers['if-none-match'])return {status:304,headers:{get:()=>null},text:async()=>''};
  return {status,headers:{get:k=>k==='etag'?headerEtag:null},text:async()=>JSON.stringify(body)};
 };return {f,calls};
}
test('fetch only fixed GitHub host, no redirects',async()=>{const {f,calls}=mockFetch();const c=new GitHubReleaseClient({fetchImpl:f});const r=await c.discover(repo);assert.equal(r.length,1);assert(calls.every(x=>x.url.startsWith('https://api.github.com/repos/')));assert(calls.every(x=>x.redirect==='error'&&x.method==='GET'))});
test('one release has distinct created and published dates',async()=>{const {f}=mockFetch();const c=new GitHubReleaseClient({fetchImpl:f});const [r]=await c.discover(repo);assert.equal(r.publishedAt,'2026-12-10T11:00:00Z');assert.equal(r.createdAt,'2026-12-10T10:00:00Z')});
test('conditional GET accepted and reused without new claim',async()=>{const {f,calls}=mockFetch();const c=new GitHubReleaseClient({fetchImpl:f});const first=await c.discover(repo),second=await c.discover(repo);assert.equal(first[0].releaseKey,second[0].releaseKey);assert(calls.slice(2).every(x=>x.headers['if-none-match']==='"etag"'))});
test('source repo substitution blocked',async()=>{const {f}=mockFetch({badRepo:true});const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover(repo),RealityHold)});
test('release URL substitution blocked',async()=>{const {f}=mockFetch({replaceUrl:'https://evil.example/release'});const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover(repo),RealityHold)});
test('unknown license explicit hold',async()=>{const {f}=mockFetch({license:null});const c=new GitHubReleaseClient({fetchImpl:f});const [r]=await c.discover(repo);assert.equal(r.licenseStatus,'LICENSE_UNKNOWN_HOLD')});
test('NOASSERTION does not qualify reuse',async()=>{const {f}=mockFetch({license:'NOASSERTION'});const c=new GitHubReleaseClient({fetchImpl:f});const [r]=await c.discover(repo);assert.equal(r.licenseSpdx,null)});
test('rate-limit result is hold, not emptiness',async()=>{const {f}=mockFetch({rate:true});const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover(repo),e=>e.code==='GITHUB_RATE_LIMIT_HOLD')});
test('invalid release date held',async()=>{const {f}=mockFetch({publishedAt:'yesterday'});const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover(repo),RealityHold)});
test('no arbitrary API URL from repo field',async()=>{const {f}=mockFetch();const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover('https://169.254.169.254'),RealityHold)});

test('archived repository cannot qualify a current recommendation',async()=>{const x=mockFetch();const f=async(url,args)=>{const r=await x.f(url,args);if(!url.includes('/releases?')){r.text=async()=>JSON.stringify({full_name:repo,license:{spdx_id:'MIT'},archived:true})}return r};const c=new GitHubReleaseClient({fetchImpl:f});await assert.rejects(c.discover(repo),e=>e.code==='GITHUB_REPO_ARCHIVED_HOLD')});
