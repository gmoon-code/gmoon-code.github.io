/**
 * Moon portfolio proposal publisher, designed for Cloudflare Workers.
 *
 * Required runtime secrets:
 * GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET, SESSION_KEY_B64 (32-byte AES key)
 *
 * Non-secret runtime settings:
 * ALLOWED_ORIGIN=https://gmoon-code.github.io
 * OAUTH_REDIRECT_URI=https://gmoon-code.github.io/editor.html
 * ALLOWED_GITHUB_LOGIN=gmoon-code
 *
 * Uses GitHub App user-to-server OAuth. The GitHub token is encrypted inside
 * a short-lived opaque session, never sent to browser JavaScript as plaintext.
 * All content changes become review-only pull requests on a new branch.
 */
const REPO="gmoon-code/gmoon-code.github.io";
const OWNER="gmoon-code";
const BASE_BRANCH="main";
const ALLOWED_PAGES=new Set([
  "index.html","research.html","projects.html","teaching.html","interests.html",
  "contact.html","cv.html","pungmul.html","research-action.html",
  "research-scoping.html","writing-biological-classification.html",
  "research-methods-studio.html","story-method.html","teaching-ap-biology.html",
  "teaching-ap-chemistry.html","teaching-ap-evolution.html","teaching-osmosis-practice.html",
  "updates.html",
  "update-u01.html",
  "update-u02.html",
  "update-u03.html",
  "update-u04.html",
  "update-u05.html",
  "update-u06.html",
  "update-u07.html",
  "update-u08.html",
  "update-u09.html",
  "update-u10.html",
  "update-u11.html",
  "update-u12.html",
  "update-u13.html",
  "update-u14.html",
  "update-u15.html",
  "update-u16.html",
  "update-u17.html",
  "update-u18.html"
]);
const MAX_CONTENT=900000; // Keep in step with Editor V2's GitHub page byte bound.
const MAX_MEDIA_BYTES=1572864;
const MAX_REQUEST_BYTES=4000000; // HTML plus one permitted base64 media proposal.
const API="https://api.github.com";
const enc=new TextEncoder();
const dec=new TextDecoder();
const SESSION_TTL_SECONDS=15*60;

function responseJson(object,status=200,extraHeaders={}) {
  return new Response(JSON.stringify(object),{
    status,headers:{"Content-Type":"application/json; charset=utf-8",
      "Cache-Control":"no-store","X-Content-Type-Options":"nosniff",...extraHeaders}
  });
}
function errorJson(message,status=400) {
  return responseJson({ok:false,error:message},status);
}
function base64url(bytes) {
  let s="";for(const b of bytes)s+=String.fromCharCode(b);
  return btoa(s).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
}
function fromBase64url(s) {
  const b64=s.replace(/-/g,"+").replace(/_/g,"/");
  const raw=atob(b64+"=".repeat((4-b64.length%4)%4));
  return Uint8Array.from(raw,c=>c.charCodeAt(0));
}
async function aesKey(env) {
  const secret=fromBase64url(env.SESSION_KEY_B64||"");
  if(secret.length!==32)throw new Error("Publisher session key must be 32 bytes");
  return crypto.subtle.importKey("raw",secret,"AES-GCM",false,["encrypt","decrypt"]);
}
async function issueSession(env,login,githubToken) {
  const issued=Math.floor(Date.now()/1000);
  const body=enc.encode(JSON.stringify({
    version:1,login,githubToken,issued,exp:issued+SESSION_TTL_SECONDS
  }));
  const iv=crypto.getRandomValues(new Uint8Array(12));
  const ciphertext=await crypto.subtle.encrypt(
    {name:"AES-GCM",iv,additionalData:enc.encode("moon-publisher-session-v1")},
    await aesKey(env),body
  );
  return base64url(iv)+"."+base64url(new Uint8Array(ciphertext));
}
async function verifySession(env,token) {
  if (!token||token.length>4096||!token.includes("."))return null;
  try{
    const [ivText,dataText,...rest]=token.split(".");
    if(rest.length)return null;
    const iv=fromBase64url(ivText);
    if(iv.length!==12)return null;
    const data=fromBase64url(dataText);
    const raw=await crypto.subtle.decrypt(
      {name:"AES-GCM",iv,additionalData:enc.encode("moon-publisher-session-v1")},
      await aesKey(env),data
    );
    const claim=JSON.parse(dec.decode(raw));
    const now=Math.floor(Date.now()/1000);
    if(claim.version!==1||typeof claim.githubToken!=="string"||
      !claim.githubToken||claim.login!==(env.ALLOWED_GITHUB_LOGIN||OWNER)||
      !Number.isSafeInteger(claim.exp)||claim.exp<=now||
      !Number.isSafeInteger(claim.issued)||claim.issued>now+30||
      claim.exp-claim.issued>SESSION_TTL_SECONDS)return null;
    return claim;
  }catch{return null;}
}
function headers(token) {
  return {"Accept":"application/vnd.github+json",
    "X-GitHub-Api-Version":"2026-03-10",
    "User-Agent":"moon-portfolio-editor-publisher",
    ...(token?{"Authorization":"Bearer "+token}:{})};
}
async function github(path,token,options={}) {
  const result=await fetch(API+path,{
    method:options.method||"GET",
    headers:{...headers(token),...(options.body?{"Content-Type":"application/json"}:{})},
    body:options.body?JSON.stringify(options.body):undefined
  });
  const payload=await result.json().catch(()=>({}));
  if(!result.ok) {
    const description=typeof payload.message==="string"?payload.message:"GitHub rejected the request";
    const error=new Error("GitHub "+result.status+": "+description.slice(0,160));
    error.status=result.status;throw error;
  }
  return payload;
}
function decodeGithubContent(content) {
  if(typeof content!=="string")throw new Error("Invalid GitHub content payload");
  const raw=atob(content.replace(/\s/g,""));
  return dec.decode(Uint8Array.from(raw,c=>c.charCodeAt(0)));
}
function encodeGithubContent(text) {
  return base64url(enc.encode(text)).replace(/-/g,"+").replace(/_/g,"/")+
    "=".repeat((4-base64url(enc.encode(text)).length%4)%4);
}
async function digest(text) {
  const hash=new Uint8Array(await crypto.subtle.digest("SHA-256",enc.encode(text)));
  return Array.from(hash,b=>b.toString(16).padStart(2,"0")).join("");
}
function protectedTokens(text) {
  return [
    [...text.matchAll(/<script\b[^>]*>[\s\S]*?<\/script>/gi)].map(m=>m[0]),
    [...text.matchAll(/<style\b[^>]*>[\s\S]*?<\/style>/gi)].map(m=>m[0]),
    [...text.matchAll(/<link\b[^>]*>/gi)].map(m=>m[0]),
    [...text.matchAll(/<meta\b[^>]*>/gi)].map(m=>m[0])
  ];
}
/* The editor may append exactly one generated responsive-grid stylesheet.
   This parser independently validates every permitted CSS rule before treating
   that new style tag as an approved editorial resource. All other stylesheets,
   metadata and scripts remain immutable. */
function validateResponsiveGridCss(css){
 if(typeof css!=="string"||css.length>15000)return false;
 const wrapper=css.trim().match(/^\/\* Reviewed responsive group\. Existing page markup remains unchanged\. \*\/\n@media\(min-width:701px\)\{\n([\s\S]*?)\n\}\n@media\(max-width:700px\)\{\n([\s\S]*?)\n\}$/);
 if(!wrapper)return false;
 const selector=/^(?:#[A-Za-z][A-Za-z0-9_-]*|[a-z][a-z0-9-]*:nth-of-type\([1-9][0-9]*\))(?: > [a-z][a-z0-9-]*:nth-of-type\([1-9][0-9]*\))*$/;
 const parentRule=/^main (.+)\{display:grid;grid-template-columns:repeat\(12,minmax\(0,1fr\)\);grid-auto-rows:minmax\(0,auto\);column-gap:12px;row-gap:8px;align-items:start;\}$/;
 const childRule=/^main (.+)\{grid-column:(\d{1,2}) \/ span (\d{1,2});grid-row:(\d{1,3}) \/ span (\d{1,2});min-width:0;\}$/;
 const parse=content=>{
  const lines=content.split("\n");
  if(lines.length<3||lines.length>13)return null;
  const parent=lines[0].match(parentRule)?.[1];
  if(!parent||parent.length>500||!selector.test(parent))return null;
  const children=[],seen=new Set();
  for(const line of lines.slice(1)){
   const match=line.match(childRule);
   if(!match)return null;
   const [,target,xText,wText,yText,hText]=match;
   const x=Number(xText),w=Number(wText),y=Number(yText),h=Number(hText);
   if(target.length>500||!selector.test(target)||seen.has(target)||
      x<1||x>12||w<1||w>12||x+w>13||y<1||y>100||h<1||h>30)
      return null;
   seen.add(target);
   children.push({target,x,y,w,h});
  }
  for(let i=0;i<children.length;i++){
   const current=children[i];
   if(i){
    const prior=children[i-1];
    if(current.y<prior.y||(current.y===prior.y&&current.x<prior.x))return null;
   }
   for(let j=i+1;j<children.length;j++){
    const other=children[j];
    if(current.x<other.x+other.w&&current.x+current.w>other.x&&
       current.y<other.y+other.h&&current.y+current.h>other.y)return null;
   }
  }
  return {parent,children};
 };
 const desktop=parse(wrapper[1]),mobile=parse(wrapper[2]);
 return !!desktop&&!!mobile&&desktop.parent===mobile.parent&&
   desktop.children.length===mobile.children.length&&
   desktop.children.every((item,i)=>item.target===mobile.children[i].target);
}
function validateResponsiveStylesheet(css){
 if(typeof css!=="string"||css.length>50000)return false;
 const blocks=css.trim().split(/\n(?=\/\* Reviewed responsive group\. Existing page markup remains unchanged\. \*\/)/);
 if(!blocks.length||blocks.length>6)return false;
 const parents=new Set(),allChildren=new Set();
 for(const block of blocks){
  if(!validateResponsiveGridCss(block))return false;
  const parent=block.match(/@media\(min-width:701px\)\{\nmain ([^\n{]+)\{/)[1];
  if(parents.has(parent))return false;
  for(const existing of parents){
   if(parent.startsWith(existing+" > ")||existing.startsWith(parent+" > "))return false;
  }
  parents.add(parent);
  const lines=block.split("@media(max-width:700px)")[0].split("\n").filter(line=>line.startsWith("main "));
  for(const rule of lines){
   const child=rule.match(/^main (.+)\{grid-column:/)?.[1];
   if(child){
    if(allChildren.has(child))return false;
    allChildren.add(child);
   }
  }
 }
 return true;
}
function stripApprovedGridStyle(previous,edited){
 const marker='<style id="moon-responsive-group-layout">';
 if(!edited.includes("moon-responsive-group-layout"))return edited;
 if(previous.includes("moon-responsive-group-layout"))
  throw Error("Existing responsive styles must remain unchanged");
 const start=edited.indexOf(marker);
 if(start<0||edited.indexOf(marker,start+marker.length)!==-1)
  throw Error("Invalid responsive layout stylesheet");
 const end=edited.indexOf("</style>",start+marker.length);
 if(end<0||!validateResponsiveStylesheet(edited.slice(start+marker.length,end)))
  throw Error("Responsive layout CSS failed the publisher safety checks");
 return edited.slice(0,start)+edited.slice(end+"</style>".length);
}
/* Inspect actual opening-tag attribute names, outside quoted attribute values.
   URL query terms such as ?one=1 must not be mistaken for event handlers. */
function eventHandlerAttributes(html){
  const found=[];
  let cursor=0;
  while(cursor<html.length){
    const start=html.indexOf("<",cursor);
    if(start<0)break;
    if(!/[a-z]/i.test(html[start+1]||"")){cursor=start+1;continue}
    let end=start+1,quote="";
    for(;end<html.length;end++){
      const char=html[end];
      if(quote){if(char===quote)quote="";}
      else if(char==='"'||char==="'")quote=char;
      else if(char===">")break;
    }
    if(end>=html.length)break;
    const tag=html.slice(start+1,end);
    let pos=0;
    while(pos<tag.length&&!/[\s/>]/.test(tag[pos]))pos++;
    while(pos<tag.length){
      while(pos<tag.length&&/[\s/]/.test(tag[pos]))pos++;
      const begin=pos;
      while(pos<tag.length&&!/[\s=/>]/.test(tag[pos]))pos++;
      if(pos===begin){pos++;continue}
      const name=tag.slice(begin,pos).toLowerCase();
      while(pos<tag.length&&/\s/.test(tag[pos]))pos++;
      let value="";
      if(tag[pos]==="="){
        pos++;
        while(pos<tag.length&&/\s/.test(tag[pos]))pos++;
        const quoteMark=tag[pos];
        if(quoteMark==='"'||quoteMark==="'"){
          pos++;const valueStart=pos;
          while(pos<tag.length&&tag[pos]!==quoteMark)pos++;
          value=tag.slice(valueStart,pos);
          if(pos<tag.length)pos++;
        }else{
          const valueStart=pos;
          while(pos<tag.length&&!/\s/.test(tag[pos]))pos++;
          value=tag.slice(valueStart,pos);
        }
      }
      if(/^on[a-z][a-z0-9_-]*$/i.test(name))found.push(name+"="+value);
    }
    cursor=end+1;
  }
  return found;
}
function validateEdit(path,previous,edited) {
  if(!ALLOWED_PAGES.has(path))throw new Error("This page is not an approved editorial target");
  if(typeof edited!=="string"||edited.length<100||enc.encode(edited).length>MAX_CONTENT)
    throw new Error("The edited page exceeds the size limits");
  if(previous===edited)throw new Error("The submitted page has no changes");
  if(!/^<!doctype html>/i.test(edited.trimStart())||
    !/<main\b/i.test(edited)||!/<\/main>/i.test(edited))
    throw new Error("The edited HTML must preserve the page structure");
  const oldTokens=protectedTokens(previous),newTokens=protectedTokens(stripApprovedGridStyle(previous,edited));
  if(JSON.stringify(oldTokens)!==JSON.stringify(newTokens))
    throw new Error("Scripts, stylesheets, and document metadata must stay unchanged");
  /* Compare real executable HTML attribute names and values; never parse
     strings inside href or src attributes as event handlers. */
  if(JSON.stringify(eventHandlerAttributes(previous))!==JSON.stringify(eventHandlerAttributes(edited)))
    throw new Error("New executable HTML or active embeds are not permitted");
  /* Compare other risky constructs, including unquoted active URLs. */
  const riskyPatterns=[
    /\b(?:href|src|srcset|action|formaction|xlink:href)\s*=\s*["']?\s*(?:javascript|data|vbscript)\s*:/gi,
    /\bsrcdoc\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi,
    /<\s*(?:iframe|object|embed|form|svg|math|template|base)\b[^>]*>/gi,
    /(?:expression\s*\(|url\s*\(\s*["']?\s*javascript\s*:)/gi
  ];
  for(const pattern of riskyPatterns){
    const oldMatches=previous.match(pattern)||[];
    const newMatches=edited.match(pattern)||[];
    if(JSON.stringify(oldMatches)!==JSON.stringify(newMatches))
      throw new Error("New executable HTML or active embeds are not permitted");
  }
}
function originAllowed(origin,env) {
  return origin===(env.ALLOWED_ORIGIN||"https://gmoon-code.github.io");
}
function corsHeaders(origin) {
  return {"Access-Control-Allow-Origin":origin,
    "Access-Control-Allow-Methods":"POST,GET,OPTIONS",
    "Access-Control-Allow-Headers":"Authorization, Content-Type",
    "Access-Control-Max-Age":"600",
    "Vary":"Origin",
    "Referrer-Policy":"no-referrer"};
}
async function parseJson(request) {
  const length=Number(request.headers.get("Content-Length")||"0");
  if(length>MAX_REQUEST_BYTES)throw new Error("Request too large");
  const text=await request.text();
  if(enc.encode(text).length>MAX_REQUEST_BYTES)throw new Error("Request too large");
  try{return JSON.parse(text);}catch{throw new Error("Invalid request JSON");}
}
async function exchangeOAuth(body,env) {
  if(!body||typeof body.code!=="string"||
    !/^[\w-]{4,256}$/.test(body.code))throw new Error("Invalid authorization code");
  if(!env.GITHUB_CLIENT_ID||!env.GITHUB_CLIENT_SECRET)
    throw new Error("GitHub authorization is not configured");
  const redirect=env.OAUTH_REDIRECT_URI||"https://gmoon-code.github.io/editor.html";
  const result=await fetch("https://github.com/login/oauth/access_token",{
    method:"POST",
    headers:{"Accept":"application/json","Content-Type":"application/json"},
    body:JSON.stringify({client_id:env.GITHUB_CLIENT_ID,
      client_secret:env.GITHUB_CLIENT_SECRET,code:body.code,redirect_uri:redirect})
  });
  const auth=await result.json().catch(()=>({}));
  if(!result.ok||!auth.access_token)throw new Error("GitHub authorization failed");
  const user=await github("/user",auth.access_token);
  if(user.login!==(env.ALLOWED_GITHUB_LOGIN||OWNER))
    throw new Error("This GitHub account is not authorized to publish");
  const token=await issueSession(env,user.login,auth.access_token);
  return {ok:true,login:user.login,session:token,expiresIn:SESSION_TTL_SECONDS};
}
async function validateMedia(candidate,editedHtml){
  if(candidate===undefined||candidate===null)return null;
  if(!candidate||typeof candidate!=="object"||Array.isArray(candidate))
    throw new Error("Invalid image submission");
  const {path,mime,base64,sha256}=candidate;
  if(typeof path!=="string"||!/^assets\/editor-[a-z0-9-]{8,64}\.(?:png|jpg|webp)$/.test(path))
    throw new Error("Invalid new image path");
  const types={"image/png":".png","image/jpeg":".jpg","image/webp":".webp"};
  if(typeof mime!=="string"||!types[mime]||!path.endsWith(types[mime]))
    throw new Error("Image type and filename do not match");
  if(typeof base64!=="string"||base64.length>2100000||base64.length<8||
     !/^[A-Za-z0-9+/]+={0,2}$/.test(base64))
    throw new Error("Invalid image encoding or size");
  if(typeof sha256!=="string"||!/^[a-f0-9]{64}$/.test(sha256))
    throw new Error("Image checksum is missing");
  let bytes;
  try{
    const value=base64.replace(/-/g,"+").replace(/_/g,"/");
    const raw=atob(value);
    bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
  }catch{throw new Error("Unable to decode the image");}
  if(bytes.length<24||bytes.length>MAX_MEDIA_BYTES)
    throw new Error("Image exceeds the 1.5 MB limit");
  const png=[137,80,78,71,13,10,26,10].every((x,i)=>bytes[i]===x)&&
    String.fromCharCode(...bytes.slice(12,16))==="IHDR";
  const jpeg=bytes[0]===255&&bytes[1]===216&&bytes[2]===255;
  const webp=String.fromCharCode(...bytes.slice(0,4))==="RIFF"&&
    String.fromCharCode(...bytes.slice(8,12))==="WEBP";
  if((mime==="image/png"&&!png)||(mime==="image/jpeg"&&!jpeg)||
     (mime==="image/webp"&&!webp))
    throw new Error("Image signature does not match its declared type");
  if(png){
    const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
    const width=view.getUint32(16),height=view.getUint32(20);
    if(!width||!height||width>8000||height>8000)
      throw new Error("Image dimensions are outside the permitted range");
  }
  const checksum=Array.from(new Uint8Array(
    await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");
  if(checksum!==sha256)throw new Error("Image checksum mismatch");
  if(typeof editedHtml!=="string"||!editedHtml.includes(path))
    throw new Error("Edited page does not reference the uploaded image");
  return {path,mime,base64,bytes:bytes.length};
}

async function propose(body,session) {
  const path=body?.path;
  if(typeof path!=="string"||!ALLOWED_PAGES.has(path))
    throw new Error("Unsupported page");
  if(!/^[a-f0-9]{64}$/i.test(body?.sourceHash||""))
    throw new Error("Missing source version checksum");
  const content=body?.content;
  const media=await validateMedia(body?.media,content);
  const summary=typeof body?.summary==="string"?body.summary.trim():"";
  if(!summary||summary.length>140||/[\u0000-\u001f]/.test(summary))
    throw new Error("Provide a short change summary");
  const token=session.githubToken;
  const base=await github("/repos/"+REPO+"/git/ref/heads/"+BASE_BRANCH,token);
  const baseSha=base.object?.sha;
  if(!/^[a-f0-9]{40}$/.test(baseSha||""))
    throw new Error("Could not identify the current release");
  const current=await github("/repos/"+REPO+"/contents/"+encodeURIComponent(path)+
    "?ref="+encodeURIComponent(BASE_BRANCH),token);
  if(!current.sha||current.type!=="file")throw new Error("Cannot read the current page");
  const oldContent=decodeGithubContent(current.content);
  if(await digest(oldContent)!==body.sourceHash.toLowerCase())
    throw new Error("The live page has changed since this draft was created. Reload and review the differences.");
  validateEdit(path,oldContent,content);
  if(media){
    if(oldContent.includes(media.path))
      throw new Error("Image path is already used by the live page");
    const references=content.split('src="'+media.path+'"').length-1+
      content.split("src='"+media.path+"'").length-1;
    if(references!==1)
      throw new Error("Uploaded image must be referenced once in the edited page");
    try{
      await github("/repos/"+REPO+"/contents/"+media.path+"?ref="+BASE_BRANCH,token);
      throw new Error("Image filename already exists on the live website");
    }catch(error){if(error.status!==404)throw error;}
  }
  const findEditorImages=html=>new Set(
    [...html.matchAll(/\bsrc\s*=\s*["'](assets\/editor-[a-z0-9-]+\.(?:png|jpg|webp))["']/gi)]
      .map(match=>match[1])
  );
  const oldImages=findEditorImages(oldContent);
  const newImages=[...findEditorImages(content)].filter(image=>!oldImages.has(image));
  if(newImages.length>(media?1:0)||
     (media&&(newImages.length!==1||newImages[0]!==media.path)))
    throw new Error("All new editor images must include their matching binary files");
  const branchName="editor/review-"+Date.now().toString(36)+"-"+
    base64url(crypto.getRandomValues(new Uint8Array(5))).toLowerCase();
  await github("/repos/"+REPO+"/git/refs",token,{
    method:"POST",body:{ref:"refs/heads/"+branchName,sha:baseSha}
  });
  if(media){
    await github("/repos/"+REPO+"/contents/"+media.path,token,{
      method:"PUT",body:{message:"Stage review image: "+media.path,
        content:media.base64,branch:branchName}
    });
  }
  await github("/repos/"+REPO+"/contents/"+encodeURIComponent(path),token,{
    method:"PUT",body:{message:"Propose website edit: "+path,
      content:encodeGithubContent(content),sha:current.sha,branch:branchName}
  });
  const pr=await github("/repos/"+REPO+"/pulls",token,{
    method:"POST",body:{
      title:"Website edit: "+path+" · "+summary,
      head:branchName,base:BASE_BRANCH,draft:true,
      body:"## Visual editor proposal\n\n"+summary+
        "\n\nEdited page: \`"+path+"\`\n\nCreated by the owner through the visual editor. "+
        "Review the GitHub diff and test the page before merging.\n\n"+
        (media?"New image: "+media.path+" ("+media.bytes+" bytes)\n\n":"")+ 
        "This pull request does not publish changes automatically."
    }
  });
  if(typeof pr.html_url!=="string"||!/^https:\/\/github\.com\/gmoon-code\/gmoon-code\.github\.io\/pull\/\d+$/.test(pr.html_url))
    throw new Error("GitHub did not return a valid review link");
  return {ok:true,url:pr.html_url,number:pr.number,branch:branchName};
}
function configured(env) {
  return !!(env.GITHUB_CLIENT_ID&&env.GITHUB_CLIENT_SECRET&&env.SESSION_KEY_B64);
}
export default {
  async fetch(request,env) {
    const origin=request.headers.get("Origin")||"";
    if(!originAllowed(origin,env))return errorJson("Origin not allowed",403);
    const cors=corsHeaders(origin);
    const method=request.method.toUpperCase();
    if(method==="OPTIONS")return new Response(null,{status:204,headers:cors});
    const url=new URL(request.url);
    const finish=(result)=>{
      const headersNew=new Headers(result.headers);
      for(const [name,value] of Object.entries(cors))headersNew.set(name,value);
      return new Response(result.body,{status:result.status,headers:headersNew});
    };
    if(method==="GET"&&url.pathname==="/status"){
      return finish(responseJson({ok:true,configured:configured(env)}));
    }
    if(!configured(env))return finish(errorJson("Publisher has not been configured",503));
    if(method!=="POST"||!["/oauth/exchange","/proposals"].includes(url.pathname))
      return finish(errorJson("Unknown endpoint",404));
    if(!/application\/json/i.test(request.headers.get("Content-Type")||""))
      return finish(errorJson("Expected JSON",415));
    try {
      const body=await parseJson(request);
      if(url.pathname==="/oauth/exchange"){
        const data=await exchangeOAuth(body,env);
        return finish(responseJson(data));
      }
      const bearer=request.headers.get("Authorization")||"";
      if(!bearer.startsWith("Bearer "))return finish(errorJson("Authentication required",401));
      const session=await verifySession(env,bearer.slice(7));
      if(!session)return finish(errorJson("Session expired. Connect GitHub again.",401));
      const result=await propose(body,session);
      return finish(responseJson(result,201));
    } catch(error) {
      const message=error?.message||"Unable to process request";
      const status=message.includes("GitHub 403")?403:
        message.includes("GitHub 401")?401:
        message.includes("not authorized")?403:
        message.includes("live page has changed")?409:
        message.includes("Request too large")?413:
        /GitHub [45]\d\d/.test(message)?502:400;
      return finish(errorJson(message,status));
    }
  }
};
export const __testing={digest,validateEdit,validateMedia,issueSession,verifySession,encodeGithubContent,decodeGithubContent,ALLOWED_PAGES,MAX_CONTENT,MAX_REQUEST_BYTES};
