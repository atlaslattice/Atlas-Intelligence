import {assert, isRepoName, iso, isSHA, seal, safeText, hashBytes, RealityHold} from './protocol.mjs';

export class GitHubReleaseClient {
  constructor({fetchImpl=globalThis.fetch,cache=new Map(),apiToken=null,maxBodyBytes=2_000_000}={}){
    assert(typeof fetchImpl==='function','FETCH_ADAPTER_REQUIRED');
    this.fetchImpl=fetchImpl;this.cache=cache;this.apiToken=apiToken;this.maxBodyBytes=maxBodyBytes;
  }
  async query(repo,kind){
    assert(isRepoName(repo),'REPO_NOT_ALLOWLISTED_FORMAT');
    assert(kind==='repo'||kind==='releases','BAD_GITHUB_OPERATION');
    const path=`https://api.github.com/repos/${repo}${kind==='releases'?'/releases?per_page=3':''}`;
    const headers={accept:'application/vnd.github+json','x-github-api-version':'2022-11-28','user-agent':'atlas-reality-watch-source-check/0.1'};
    const prior=this.cache.get(path);if(prior?.etag)headers['if-none-match']=prior.etag;
    if(this.apiToken)headers.authorization=`Bearer ${this.apiToken}`;
    let response;
    try{response=await this.fetchImpl(path,{headers,redirect:'error',method:'GET'})}catch{throw new RealityHold('GITHUB_FETCH_UNAVAILABLE')}
    if(response.status===304){assert(prior&&prior.value,'UNEXPECTED_NOT_MODIFIED');return {...prior.value,notModified:true}}
    if(response.status===403||response.status===429)throw new RealityHold('GITHUB_RATE_LIMIT_HOLD');
    assert(response.status===200,'GITHUB_HTTP_HOLD');
    const contentLength=Number(response.headers?.get?.('content-length')||0);
    assert(!contentLength||contentLength<=this.maxBodyBytes,'GITHUB_RESPONSE_TOO_LARGE');
    const raw=await response.text();assert(Buffer.byteLength(raw)<=this.maxBodyBytes,'GITHUB_RESPONSE_TOO_LARGE');
    let decoded;try{decoded=JSON.parse(raw)}catch{throw new RealityHold('GITHUB_JSON_INVALID')}
    const value={payload:decoded,rawSha256:hashBytes(Buffer.from(raw)),etag:response.headers?.get?.('etag')||null,notModified:false};
    this.cache.set(path,{etag:value.etag,value});return value;
  }
  async discover(repo){
    const metadata=await this.query(repo,'repo');
    const releases=await this.query(repo,'releases');
    assert(metadata.payload.full_name?.toLowerCase()===repo.toLowerCase(),'GITHUB_REPO_SUBSTITUTION');
    assert(metadata.payload.archived!==true&&metadata.payload.disabled!==true,'GITHUB_REPO_ARCHIVED_HOLD');
    assert(Array.isArray(releases.payload),'GITHUB_RELEASE_SCHEMA');
    const license=metadata.payload.license?.spdx_id;
    const licenseSpdx=typeof license==='string'&&license!=='NOASSERTION'&&/^[A-Za-z0-9.+-]{2,70}$/.test(license)?license:null;
    const status=licenseSpdx?'REPO_LICENSE_DECLARED_DEPENDENCIES_UNREVIEWED':'LICENSE_UNKNOWN_HOLD';
    return releases.payload.filter(r=>!r.draft).slice(0,3).map(r=>{
      assert(typeof r.tag_name==='string'&&r.tag_name.length<=120,'RELEASE_TAG_INVALID');
      assert(typeof r.published_at==='string','RELEASE_WITHOUT_PUBLISHED_DATE');iso(r.published_at);
      const canonical=`https://github.com/${metadata.payload.full_name}/releases/tag/${encodeURIComponent(r.tag_name)}`;
      assert(r.html_url===canonical||r.html_url===`https://github.com/${metadata.payload.full_name}/releases/tag/${r.tag_name}`,'GITHUB_RELEASE_URL_SUBSTITUTION');
      assert(Number.isSafeInteger(r.id)&&r.id>0,'RELEASE_ID_INVALID');
      const release={provider:'github',repository:metadata.payload.full_name,releaseId:r.id,tag:r.tag_name,title:safeText(r.name||r.tag_name,100),url:r.html_url,publishedAt:r.published_at,createdAt:typeof r.created_at==='string'?r.created_at:null,prerelease:r.prerelease===true,licenseSpdx,licenseStatus:status,releaseSourceSha256:releases.rawSha256,repoSourceSha256:metadata.rawSha256,archiveDisposition:'NO_SOURCE_DOWNLOADED'};
      return {...release,releaseKey:seal('ATLAS/REALITY/WATCH/RELEASE/1',{repository:release.repository,releaseId:release.releaseId,tag:release.tag,publishedAt:release.publishedAt})};
    });
  }
}
