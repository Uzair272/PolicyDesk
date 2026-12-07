"use strict";
const $=s=>document.querySelector(s);
const create=(tag,text,klass)=>{const e=document.createElement(tag);if(text)e.textContent=text;if(klass)e.className=klass;return e;};
const sheet=$("#message");
let sending=null;
async function api(url, data, signal){
 const r=await fetch(url,data===undefined?{signal}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),signal});
 if(!r.ok){const err=await r.json().catch(()=>({}));throw Error(err.error||"The server could not complete this request.");}
 return r;
}
const post=async(path,data)=>(await api(path,data)).json();
function alert(message){$("#alert").textContent=message;}
function scroll(){const x=$("#chat");x.scrollTop=x.scrollHeight;}
function busy(status){
 for(const el of [$("#reset"),$("#doc-file")])el.disabled=status;
 $("#send").hidden=status;$("#stop").hidden=!status;$("#chat").setAttribute("aria-busy",String(status));
}
async function provider(){
 $("#refresh").disabled=true;
 try{
  const v=await (await api("/api/status")).json();
  $("#provider-state").textContent=v.state==="ready"?"Model ready": "Model unverified";
  $("#provider-state").className=v.state;
  const details=$("#model-info");details.hidden=v.state==="ready";details.textContent=v.model+": "+v.detail;
 }catch(e){$("#model-info").hidden=false;$("#model-info").textContent=e.message;$("#provider-state").textContent="Status unavailable";}
 finally{$("#refresh").disabled=false;}
}
function content(e,text,citations=[]){
 const map=new Map(citations.map(x=>[x.id,x]));
 e.replaceChildren();
 let end=0;
 for(const match of text.matchAll(/\[(S\d+)\]/g)){
  e.append(document.createTextNode(text.slice(end,match.index)));
  const source=map.get(match[1]);
  if(source){
   const b=create("button",match[1],"pill");b.type="button";
   b.setAttribute("aria-label","Inspect source "+match[1]);
   b.addEventListener("click",()=>{
    const detail=e.parentElement.querySelector('[data-source="'+source.id+'"]');
    if(detail){detail.open=true;detail.querySelector("summary").focus();}
   });
   e.append(b);
  }else e.append(document.createTextNode(match[0]));
  end=match.index+match[0].length;
 }
 e.append(document.createTextNode(text.slice(end)));
}
function turn(role,text,citations=[],retrieved=[]){
 $("#welcome").hidden=true;
 const block=create("article",null,"turn "+role);
 const name=create("p",role==="user"?"You":"PolicyDesk","speaker");
 const body=create("div","","message");
 const sources=create("div","","sources");
 block.append(name,body,sources);$("#entries").append(block);
 function render(value,list=[],extra=[]){
  content(body,value,list);sources.replaceChildren();
  function group(label,items){
   if(!items.length)return;
   sources.append(create("p",label,"source-kind source-label"));
   for(const s of items){
    const d=create("details");d.dataset.source=s.id;
    const summary=create("summary",s.id+" · "+s.title);
    const item=create("p",s.document+(s.kind==="imported"?" · Imported":" · Shop policy"),"source-kind");
    d.append(summary,item,create("blockquote",s.excerpt));sources.append(d);
   }
  }
  group("CITED BY THE MODEL",list);
  group("RETRIEVED SOURCES · NOT CITED BY THE MODEL",extra);
  scroll();
 }
 render(text,citations,retrieved);
 return {render,block,body};
}
async function state(){
 const data=await (await api("/api/state")).json();
 $("#entries").replaceChildren();$("#welcome").hidden=data.history.length>0;
 for(const t of data.history)turn(t.role,t.text,t.citations,t.retrieved);
 $("#sample").replaceChildren(...data.sample.map(x=>create("li",x.title)));
 const items=$("#docs");items.replaceChildren();
 for(const x of data.documents){
  const li=create("li"),name=create("span",x.name+" · "+x.passages);
  const remove=create("button","Remove","doc-remove");
  remove.type="button";remove.addEventListener("click",async()=>{
   if(sending)return;
   try{await post("/api/remove",{id:x.id});await state();$("#doc-status").textContent="Removed. Earlier chat messages retain prior citations.";}
   catch(e){$("#doc-status").textContent=e.message;}
  });
  li.append(name,remove);items.append(li);
 }
}
async function send(q){
 if(sending||!q.trim())return;
 alert("");
 const user=turn("user",q);
 const bot=turn("assistant","Connecting to model…");
 bot.block.classList.add("draft");
 sending=new AbortController();busy(true);
 const signal=sending.signal;
 sheet.value="";
 try{
  const r=await api("/api/chat",{message:q},signal);
  if(!r.body)throw Error("Streaming is unavailable in this browser.");
  const read=r.body.getReader(), decoder=new TextDecoder();
  let buffer="",draft="",complete=false;
  function consume(line){
   if(!line.trim())return;
   const event=JSON.parse(line);
   if(event.type==="delta"){draft+=event.text;bot.body.textContent=draft;scroll();}
   if(event.type==="done"){bot.block.classList.remove("draft");bot.render(event.text,event.citations,event.retrieved);complete=true;}
   if(event.type==="error")throw Error(event.error);
  }
  try{
   while(true){
    const packet=await read.read();
    buffer+=packet.done?decoder.decode():decoder.decode(packet.value,{stream:true});
    const lines=buffer.split("\n");buffer=lines.pop();
    for(const line of lines)consume(line);
    if(packet.done)break;
   }
   if(buffer.trim())consume(buffer);
   if(!complete)throw Error("The stream ended before the answer was saved.");
  }finally{read.releaseLock();}
 }catch(e){
  bot.block.remove();user.block.remove();
  $("#welcome").hidden=$("#entries").children.length>0;
  sheet.value=q;
  alert(e.name==="AbortError"?"Response stopped. Your question is ready to retry.":e.message+" Your question is ready to retry.");
 }finally{sending=null;busy(false);sheet.focus();}
}
$("#form").addEventListener("submit",e=>{e.preventDefault();send(sheet.value.trim());});
sheet.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("#form").requestSubmit();}});
$("#stop").addEventListener("click",()=>sending?.abort());
$("#refresh").addEventListener("click",provider);
$("#welcome").querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{sheet.value=b.textContent;sheet.focus();}));
$("#reset").addEventListener("click",async()=>{
 if(!window.confirm("Clear the messages in this browser? Imported documents will remain."))return;
 try{await post("/api/reset",{});await state();alert("");sheet.focus();}catch(e){alert(e.message);}
});
$("#doc-file").addEventListener("change",async e=>{
 const file=e.target.files?.[0];if(!file)return;
 try{
  if(file.size>50000)throw Error("Choose a text or Markdown file under 50 KB.");
  if(!/\.txt$|\.md$/i.test(file.name))throw Error("Choose a .txt or .md file.");
  const res=await post("/api/document",{name:file.name,text:await file.text()});
  await state();$("#doc-status").textContent="Imported "+res.name+" with "+res.passages+" passage(s).";
 }catch(err){$("#doc-status").textContent=err.message;}finally{e.target.value="";}
});
state().catch(e=>alert(e.message));provider();
