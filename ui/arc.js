/* ORION 8.28+ — newer surfaces that sit on the shared tokens in arc.css.
   Shares globals with index.html ($, $$, esc, api, toast, sfx, go). */

/* ================= jots: quick capture ================= */
const Jots=(()=>{
  const PLACES=[["homework","Homework"],["event","Calendar"],["exam","Exam"],["habit","Habit"],["idea","Idea"],["note","Note"]];
  let data={inbox:[],filed:[]}, timer=0, asked=0, editing=null;
  const veil=$("#vJot"), box=$("#jotText"), hint=$("#jotHint");

  function count(n){ const c=$("#jcount"); c.textContent=n>9?"9+":n; c.classList.toggle("show",n>0);
    $("#bJot").setAttribute("aria-label",n?`Jot something down, ${n} waiting`:"Jot something down"); }

  function row(j,filed){
    const acts=filed
      ? `<small>${esc(j.where||"")}</small><button class="jotlink" data-act="undo" title="Take it back to the inbox">Undo</button>`
      : `<span class="jotto">${PLACES.map(([k,l])=>`<button data-act="file" data-kind="${k}" class="${k===j.guess?"guess":""}">${l}</button>`).join("")}</span>
         <button class="jotlink" data-act="edit">Edit</button><button class="jotlink" data-act="done">Done</button>`;
    return `<div class="jotrow" data-id="${esc(j.id)}"><p>${esc(j.text)}</p><div class="jotacts">${acts}</div></div>`; }

  function paint(){
    count(data.inbox.length);
    $("#jotWaitH").hidden=!data.inbox.length;
    $("#jotWait").innerHTML=data.inbox.map(j=>row(j)).join("");
    $("#jotDoneH").hidden=!data.filed.length;
    $("#jotDone").innerHTML=data.filed.slice(0,5).map(j=>row(j,true)).join("");
    document.dispatchEvent(new CustomEvent("jots",{detail:data})); }

  async function load(){ try{ data=await api.jots_get(); paint(); }catch(e){} }

  async function act(b){
    let r; try{ r=await api.jot_action(b); }catch(e){ toast("I couldn't save that jot. Try again.","warn"); return null; }
    if(r.inbox) data=r; paint();
    if(!r.ok) toast(r.error,"warn");
    return r; }

  async function add(text){
    const r=await act(editing?{action:"edit",id:editing,text}:{action:"add",text});
    if(r&&r.ok){ editing=null; sfx("ok"); toast(r.jot.say||"Jotted."); return true; }
    return false; }

  function preview(){ clearTimeout(timer); const t=box.value; if(t.trim().length<3){ hint.className="jothint"; hint.textContent=""; asked++; return; }
    timer=setTimeout(async()=>{ const n=++asked; let p; try{ p=await api.jot_preview(t); }catch(e){ return; }
      if(n!==asked) return;                                   /* a newer keystroke already asked */
      hint.className="jothint show"+(p.kind==="inbox"?" wait":"");
      hint.innerHTML=p.label?`<b>${esc(p.label)}</b>${p.detail?`<span>${esc(p.detail)}</span>`:""}`:""; },140); }

  async function go_(){ const t=box.value.trim(); if(!t) return; const b=$("#jotGo"); b.disabled=true;
    if(await add(t)){ box.value=""; preview(); $("#jotGo").textContent="JOT"; } b.disabled=false; box.focus(); }

  function open(text=""){ editing=null; $("#jotGo").textContent="JOT"; box.value=text; preview(); veil.classList.add("show"); load(); setTimeout(()=>box.focus(),30); sfx("open"); }

  $("#bJot").onclick=()=>open();
  $("#jotGo").onclick=go_;
  box.addEventListener("input",preview);
  box.addEventListener("keydown",e=>{ if(e.key==="Enter"){ e.preventDefault(); go_(); } });
  veil.addEventListener("mousedown",e=>{ if(e.target===veil) veil.classList.remove("show"); });
  /* one handler for every list of jots, wherever it's drawn */
  document.addEventListener("click",e=>{ const b=e.target.closest(".jotrow [data-act]"); if(!b) return;
    const id=b.closest(".jotrow").dataset.id, a=b.dataset.act;
    if(a==="edit"){ const j=data.inbox.find(x=>x.id===id); if(!j) return; open(j.text); editing=id; $("#jotGo").textContent="SAVE"; return; }
    act({action:a,id,kind:b.dataset.kind}).then(r=>{ if(r&&r.ok&&a==="file") toast(`Filed to ${r.jot.where||"its place"}, sir.`); }); });

  const booted=setInterval(()=>{ if(api&&$("#boot").classList.contains("gone")){ clearInterval(booted); load(); } },700);
  return {open,add,load,row,get data(){ return data; },changed(n){ count(n||0); if(veil.classList.contains("show")||on("today")) load(); }};
})();

/* ================= today: the day on the reactor dial ================= */
const Today=(()=>{
  const root=$("#tdy"), NS="http://www.w3.org/2000/svg", KIND={revision:"180,140,255",party:"255,111,181",deadline:"255,179,71",meeting:"var(--ar)",event:"var(--ar)"};
  let S=null, busyLoad=false;
  /* noon sits at the top and midnight at the bottom, so daylight is the upper half */
  const deg=m=>m/1440*360+180, pt=(r,m)=>{ const a=(deg(m)-90)*Math.PI/180; return [200+r*Math.cos(a),200+r*Math.sin(a)]; };
  const arc=(r,a,b)=>{ if(b-a>=1439) b=a+1439; const [x,y]=pt(r,a),[u,v]=pt(r,b); return `M${x.toFixed(2)} ${y.toFixed(2)}A${r} ${r} 0 ${b-a>720?1:0} 1 ${u.toFixed(2)} ${v.toFixed(2)}`; };
  const hhmm2=m=>`${String(Math.floor(m/60)%24).padStart(2,"0")}:${String(m%60).padStart(2,"0")}`;
  const gap=n=>n<60?`${n} min`:`${Math.floor(n/60)}h${n%60?` ${n%60}m`:""}`;
  const inDays=n=>n<0?"overdue":n===0?"today":n===1?"tomorrow":`in ${n} days`;

  const face=(()=>{ let t=""; for(let i=0;i<96;i++){ const m=i*15, big=i%24===0, hr=i%4===0; const [x,y]=pt(big?181:hr?185:188,m),[u,v]=pt(192,m); t+=`<path class="${big?"q":hr?"h":""}" d="M${x.toFixed(1)} ${y.toFixed(1)}L${u.toFixed(1)} ${v.toFixed(1)}"/>`; }
    return t+[[0,"00"],[360,"06"],[720,"12"],[1080,"18"]].map(([m,l])=>{ const [x,y]=pt(168,m); return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" dy=".35em">${l}</text>`; }).join(""); })();

  function dial(s){
    /* overlapping events step inwards so neither hides the other */
    const lanes=[]; const arcs=s.events.map(e=>{ let k=lanes.findIndex(end=>end<=e.from); if(k<0) k=Math.min(lanes.length,2); lanes[k]=e.to;
      const past=e.to<=s.minute, live=e.from<=s.minute&&s.minute<e.to;
      return `<path class="ev${past?" past":""}${live?" live":""}" style="--k:${KIND[e.kind]||KIND.event}" d="${arc(144-k*13,e.from,e.to)}"><title>${esc(e.start)} to ${esc(e.end)}: ${esc(e.title)}</title></path>`; }).join("");
    const up=s.events.find(e=>e.from>s.minute), live=s.events.find(e=>e.from<=s.minute&&s.minute<e.to);
    const sub=live?`until ${live.end}`:up?`${gap(up.from-s.minute)} to ${up.title}`:"clear from here";
    return `<svg class="dial" viewBox="0 0 400 400" role="img" aria-label="Your day as a 24-hour dial. ${esc(hhmm2(s.minute))}, ${esc(sub)}.">
      <g class="ticks">${face}</g>
      ${s.school?`<path class="school" d="${arc(157,s.school.from,s.school.to)}"><title>School, ${hhmm2(s.school.from)} to ${hhmm2(s.school.to)}</title></path>`:""}
      <circle class="track" cx="200" cy="200" r="144"/>${arcs}
      <path class="gone" d="${arc(192,0,Math.max(1,s.minute))}"/>
      <g class="hand" transform="rotate(${deg(s.minute).toFixed(2)} 200 200)"><path d="M200 86V16"/><circle cx="200" cy="8.5" r="5"/></g>
      <circle class="corering" cx="200" cy="200" r="92"/><circle class="coreglow" cx="200" cy="200" r="86"/>
      <text class="now" x="200" y="198">${hhmm2(s.minute)}</text><text class="till" x="200" y="224">${esc(sub.length>24?sub.slice(0,23)+"…":sub)}</text></svg>`; }

  function agenda(s){
    const left=s.events.filter(e=>e.to>s.minute), past=s.events.length-left.length;
    if(!left.length) return `<p class="tnone">${past?"That's everything for today.":"Nothing in the calendar today."}${s.tomorrow?` Tomorrow starts with ${esc(s.tomorrow.title)} at ${esc(s.tomorrow.start)}.`:""}</p>`;
    return `<ol class="tline">${left.map(e=>`<li class="${e.from<=s.minute?"live":""}" style="--k:${KIND[e.kind]||KIND.event}"><time>${esc(e.start)}</time><div><b>${esc(e.title)}</b><small>until ${esc(e.end)}${e.with?`, with ${esc(e.with)}`:""}${e.clash?` · <em>overlaps</em>`:""}</small></div></li>`).join("")}</ol>`; }

  const part=(title,page,body,cls="")=>`<section class="tpart ${cls}"><h3>${page?`<button data-go="${page}">${title}</button>`:title}</h3>${body}</section>`;

  function parts(s){ const out=[]; const st=s.study||{exams:[]};
    if(st.exams.length) out.push(part("Exams","study",`<ul class="texams">${st.exams.map(e=>`<li class="${e.days<=7?"near":""}"><b>${e.days}</b><span>${esc(e.subject)}<small>${e.days===1?"day to go":"days to go"}</small></span></li>`).join("")}</ul>`));
    if(s.homework.length) out.push(part("Homework","study",`<ul class="tticks">${s.homework.slice(0,4).map(h=>`<li><button class="tick" data-hw="${esc(h.id)}" aria-label="Tick off ${esc(h.subject)} homework"></button><span>${esc(h.task)}<small class="${h.days<=0?"hot":""}">${esc(h.subject)}, ${h.days<0?"overdue":"due "+inDays(h.days)}</small></span></li>`).join("")}</ul>`));
    if(s.habits.length) out.push(part("Habits","dash",`<ul class="tticks">${s.habits.slice(0,4).map(h=>`<li class="${h.today?"on":""}"><button class="tick" data-hab="${esc(h.name)}" ${h.today?"disabled":""} aria-label="${h.today?esc(h.name)+", done today":"Tick off "+esc(h.name)}"></button><span>${esc(h.name)}<small>${h.streak?`${h.streak}-day streak`:"start a streak today"}</small></span><i class="twk" aria-hidden="true">${h.week.map(w=>`<u class="${w?"on":""}"></u>`).join("")}</i></li>`).join("")}</ul>`));
    if(s.money){ const m=s.money, mx=Math.max(1,...m.bars); out.push(part("Money","ventures",`<p class="tnum">£${(+m.month).toFixed(0)}<small>this month</small></p><div class="tbars" aria-hidden="true">${m.bars.map((b,i)=>`<i class="${i===m.bars.length-1?"on":""}" style="height:${Math.max(4,b/mx*100)}%"></i>`).join("")}</div>${m.goal?`<p class="tsub">${esc(m.goal.name)}: £${(+m.goal.got).toFixed(0)} of £${(+m.goal.target).toFixed(0)}</p>`:`<p class="tsub">£${(+m.last7).toFixed(0)} in the last 7 days</p>`}`)); }
    if(s.channel){ const c=s.channel; out.push(part("Channel","streams",`<p class="tnum">${(+c.followers).toLocaleString("en-GB")}<small>followers</small></p><p class="tsub">${c.live?"You're live now.":c.week!=null?`${c.week>=0?"+":""}${c.week} this week`:"First week of tracking"}</p>`)); }
    return out.join(""); }

  function jots(){ const J=Jots.data; return `<div class="tjot"><span class="arcmark"><i></i><b></b></span><input id="tJot" maxlength="1000" placeholder="Jot anything. ORION files it." aria-label="Jot something down"></div>
    ${J.inbox.length?`<div class="tjots">${J.inbox.slice(0,3).map(j=>Jots.row(j)).join("")}${J.inbox.length>3?`<button class="jotlink" id="tJotAll">See all ${J.inbox.length}</button>`:""}</div>`:""}`; }

  function paint(){ if(!S) return; const s=S, n=s.next, d=new Date(s.date+"T12:00"), w=s.weather;
    const typed=$("#tJot")?$("#tJot").value:"", focus=document.activeElement&&document.activeElement.id==="tJot";
    const p=parts(s);
    root.innerHTML=`<div class="ttop"><div class="tdial">${dial(s)}</div>
      <div class="tmain"><p class="tdate">${d.toLocaleDateString("en-GB",{weekday:"long",day:"numeric",month:"long"})}${w?`<span>${w.temp}°, ${esc(w.sky)}${w.rain_at?`, rain from ${esc(w.rain_at)}`:""}</span>`:""}</p>
        <div class="tnext"><h2>${esc(n.title)}</h2><p>${esc(n.why)}</p><div class="tdo"><button class="btn" id="tDo">${esc(n.label)}</button>${s.plan?"":n.say==="plan my day"?"":`<button class="jotlink" id="tPlan">Plan my day</button>`}</div></div>
        ${s.plan&&s.plan.headline?`<p class="tplan">Today's plan: ${esc(s.plan.headline)}</p>`:""}${agenda(s)}</div>
      <div class="tside" id="tSide">${jots()}</div></div>
      ${p?`<div class="tparts">${p}</div>`:`<p class="tnone tstart">This page fills up as you use ORION. Try jotting “maths homework due Friday”, or tell me about an exam.</p>`}
      <label class="tog tstartpage"><input type="checkbox" id="tStart" ${UIP.start==="today"?"checked":""}> Open ORION on this page</label>`;
    if(typed) $("#tJot").value=typed; if(focus) $("#tJot").focus();
    $("#tDo").onclick=()=>{ if(n.jots) return Jots.open(); if(n.say){ go("comms"); send(n.say); } else go(n.page); };
    if($("#tPlan")) $("#tPlan").onclick=()=>{ go("comms"); send("plan my day"); };
    $("#tStart").onchange=e=>{ saveUi({start:e.target.checked?"today":"comms"}); toast(e.target.checked?"ORION will open here from now on.":"ORION will open on Comms."); };
    if($("#tJotAll")) $("#tJotAll").onclick=()=>Jots.open(); }

  function skeleton(){ root.innerHTML=`<div class="ttop twait" aria-busy="true"><div class="tdial"><svg class="dial" viewBox="0 0 400 400"><g class="ticks">${face}</g><circle class="track" cx="200" cy="200" r="144"/><circle class="corering" cx="200" cy="200" r="92"/><text class="till" x="200" y="205">reading your day</text></svg></div></div>`; }

  async function load(){ if(busyLoad) return; busyLoad=true; if(!S) skeleton();
    try{ S=await api.today_get(); paint(); }
    catch(e){ if(!S){ root.innerHTML=`<p class="tnone">I couldn't read your day just now, sir. <button class="jotlink" id="tRetry">Try again</button></p>`; $("#tRetry").onclick=load; } }
    busyLoad=false; }

  root.addEventListener("click",async e=>{ const b=e.target.closest(".tick"); if(!b||b.disabled) return; b.disabled=true; b.closest("li").classList.add("on"); sfx("ok");
    try{ if(b.dataset.hw) await api.life_action({action:"hw_done",id:b.dataset.hw,done:true}); else await api.pc_tool("habit",{action:"done",name:b.dataset.hab}); }
    catch(x){ toast("That didn't save. Try again.","warn"); }
    setTimeout(load,650); });
  root.addEventListener("keydown",async e=>{ if(e.target.id!=="tJot"||e.key!=="Enter") return; const v=e.target.value.trim(); if(v&&await Jots.add(v)){ const i=$("#tJot"); if(i) i.value=""; load(); } });
  document.addEventListener("jots",()=>{ if(S&&on("today")){ S.jots=Jots.data.inbox.length; const side=$("#tSide"), i=$("#tJot"), v=i?i.value:"", f=document.activeElement===i; if(side){ side.innerHTML=jots(); $("#tJot").value=v; if(f) $("#tJot").focus(); if($("#tJotAll")) $("#tJotAll").onclick=()=>Jots.open(); } } });
  /* once a minute, and only while it's on screen */
  setInterval(()=>{ if(on("today")&&!document.hidden&&!document.body.classList.contains("ghost")) load(); },60000);
  const _go=go; go=p=>{ _go(p); if(p==="today") load(); };
  const _ev=ui.event; ui.event=e=>{ _ev(e); if(on("today")&&["schedule_changed","mission","synced"].includes(e.kind)) load(); };
  return {load};
})();
/* ================= activity: what ORION told you, kept ================= */
const Activity=(()=>{
  let items=[], unread=0, filter="", timer=0; const drawer=$("#drawer"), list=$("#nlist");
  const bell=()=>{ const c=$("#ncount"); c.textContent=unread>9?"9+":unread; c.classList.toggle("show",unread>0); $("#bBell").setAttribute("aria-label",unread?`Activity, ${unread} new`:"Activity"); };
  const dayName=t=>{ const d=new Date(t*1000), n=new Date(); const k=Math.round((new Date(n.toDateString())-new Date(d.toDateString()))/864e5); return k<=0?"Today":k===1?"Yesterday":d.toLocaleDateString("en-GB",{weekday:"long",day:"numeric",month:"long"}); };
  function paint(){ bell(); const show=items.filter(x=>!filter||(filter==="needs"?x.kind==="alert"||x.kind==="warn":x.kind===filter));
    $("#nclear").hidden=!items.length;
    if(!show.length){ list.innerHTML=`<div class="actnone"><span class="arcmark"><i></i><b></b></span><p>${items.length?"Nothing of that kind lately.":"All quiet, sir. Reminders, alerts and cards will be kept here."}</p></div>`; return; }
    let day=""; list.innerHTML=show.map(x=>{ const d=dayName(x.t), h=d!==day?`<h3>${esc(d)}</h3>`:""; day=d; const tm=new Date(x.t*1000).toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"});
      return `${h}<div class="act is-${x.kind}${x.read?"":" new"}" data-id="${esc(x.id)}"><time>${tm}</time><div>${x.card?`<button class="actopen" title="Open this card again">${esc(x.text)}</button>`:`<p>${esc(x.text)}</p>`}${x.n>1?`<small>${x.n} times</small>`:""}</div><button class="actx" aria-label="Dismiss"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>`; }).join(""); }
  const take=r=>{ if(r&&r.items){ items=r.items; unread=r.unread; } paint(); };
  async function load(){ try{ take(await api.activity_get()); }catch(e){} }
  async function act(b){ try{ take(await api.activity_action(b)); }catch(e){ toast("That didn't save. Try again.","warn"); } }
  function open(){ drawer.classList.add("show"); load().then(()=>{ if(unread) api.activity_action({action:"read"}).then(()=>{ unread=0; bell(); }).catch(()=>{}); }); }   /* new ones stay marked until it's closed */
  function close(){ drawer.classList.remove("show"); items.forEach(x=>x.read=true); }
  $("#bBell").onclick=()=>drawer.classList.contains("show")?close():open();
  $("#nclose").onclick=close; $("#nclear").onclick=()=>act({action:"clear"});
  $("#actfilt").onclick=e=>{ const b=e.target.closest("button"); if(!b) return; filter=b.dataset.f; $$("#actfilt button").forEach(x=>x.classList.toggle("on",x===b)); paint(); };
  list.onclick=e=>{ const row=e.target.closest(".act"); if(!row) return; const x=items.find(i=>i.id===row.dataset.id);
    if(e.target.closest(".actx")) act({action:"remove",id:row.dataset.id}); else if(e.target.closest(".actopen")&&x) holoCard({...x.card,proactive:false}); };
  const _ev=ui.event; ui.event=e=>{ _ev(e); if(e.kind==="toast"||e.kind==="card"){ clearTimeout(timer); timer=setTimeout(async()=>{ await load(); if(drawer.classList.contains("show")&&unread) api.activity_action({action:"read"}).then(()=>{ unread=0; bell(); }).catch(()=>{}); },500); } };
  const booted=setInterval(()=>{ if(api&&$("#boot").classList.contains("gone")){ clearInterval(booted); load(); } },700);
  return {open,close,load};
})();

/* ================= command palette: rough typing, recents, jots ================= */
CMDS.push(["What did I miss","what did i miss","CATCH UP"],["Plan my day","plan my day","TODAY"],["Decide for me","what should I do now","TODAY"],["Show my activity",()=>Activity.open(),"CATCH UP"],
  ["Put the HUD on my second screen","put yourself on my second monitor","VIEW"],["Change the look",()=>$("#skinBtn").click(),"VIEW"],["What can you do","what can you do","HELP"]);
const Palette=(()=>{
  const box=$("#palin"), out=$("#palitems"); let sel=0, list=[], hint=0;
  const nice=s=>{ s=s.toLowerCase(); return s[0].toUpperCase()+s.slice(1); };
  const pages=()=>$$(".nav[data-page]").filter(n=>!n.classList.contains("osonly")||document.body.classList.contains("os")).map(n=>({t:nice(n.querySelector(".tip").textContent),k:"page",run:()=>go(n.dataset.page)}));
  const cmds=()=>CMDS.filter(c=>!(c[2]==="PAGE"&&/^Open /.test(c[0]))).map(c=>({t:c[0],k:nice(c[2]),run:typeof c[1]==="function"?c[1]:()=>{ go("comms"); send(c[1]); }}));
  /* every word has to be found: best at the start of a word, then inside one, then as letters in order */
  function score(q,item){ const hay=(item.t+" "+item.k).toLowerCase(); let total=0;
    for(const w of q.split(/\s+/)){ let s=0; const i=hay.indexOf(w);
      if(i===0) s=12; else if(i>0&&/\W/.test(hay[i-1])) s=9; else if(i>0&&w.length>1) s=5;
      else if(w.length>2){ let j=-1, first=-1, ok=true; for(const ch of w){ j=hay.indexOf(ch,j+1); if(j<0){ ok=false; break; } if(first<0) first=j; } if(ok&&j-first<=w.length*2) s=2; }
      if(!s) return 0; total+=s; }
    return total-item.t.length/60; }
  function build(){ const raw=box.value.trim(), q=raw.toLowerCase(), all=[...pages(),...cmds()], rec=UIP.recent||[]; sel=0;
    const jot=raw.match(/^jot(?:\s+(.*))?$/i);
    if(jot){ const text=(jot[1]||"").trim(); list=text?[{t:`Jot “${text}”`,k:"",id:"paljot",sec:"Jots",run:()=>Jots.add(text)}]:[{t:"Keep typing your thought",k:"",sec:"Jots",stay:true},{t:"Open my jots",k:"",sec:"Jots",run:()=>Jots.open()}];
      if(text){ const n=++hint; api.jot_preview(text).then(p=>{ if(n===hint&&p.label){ const e=$("#paljot small"); if(e) e.textContent="to "+p.label; } }).catch(()=>{}); } }
    else if(!q){ const r=rec.map(t=>all.find(x=>x.t===t)).filter(Boolean);
      list=[...r.map(x=>({...x,sec:"Recent"})),...pages().map(x=>({...x,k:"",sec:"Go to"})),...cmds().map(x=>({...x,sec:"Do"}))]; }
    else { const hits=all.map(x=>({...x,s:score(q,x)+(rec.includes(x.t)?1.5:0)})).filter(x=>x.s>1.5).sort((a,b)=>b.s-a.s).slice(0,12);
      const ask={t:`Ask ORION “${raw}”`,k:"",sec:"Ask",run:()=>{ go("comms"); send(raw); }};
      /* a whole sentence is a question for ORION, not a menu search */
      list=raw.split(/\s+/).length>3&&!(hits[0]&&hits[0].t.toLowerCase().startsWith(q))?[ask,...hits.map(x=>({...x,sec:"Commands"}))]:[...hits.map(x=>({...x,sec:"Best matches"})),ask]; }
    draw(); }
  function draw(){ let sec=""; out.innerHTML=list.map((c,i)=>{ const h=c.sec!==sec?`<h6>${c.sec}</h6>`:""; sec=c.sec; return `${h}<div class="it${i===sel?" sel":""}" role="option" id="${c.id||"pal"+i}" aria-selected="${i===sel}" data-i="${i}"><span>${esc(c.t)}</span><small>${esc(c.k==="page"?"page":c.k)}</small></div>`; }).join(""); mark(true); }
  function mark(top){ [...out.querySelectorAll(".it")].forEach((e,i)=>{ e.classList.toggle("sel",i===sel); e.setAttribute("aria-selected",i===sel); if(i===sel){ box.setAttribute("aria-activedescendant",e.id); if(top) out.scrollTop=0; else e.scrollIntoView({block:"nearest"}); } }); }
  function run(i){ const c=list[i]; if(!c||c.stay) return; close(); if(c.sec!=="Ask"&&c.sec!=="Jots") saveUi({recent:[c.t,...(UIP.recent||[]).filter(t=>t!==c.t)].slice(0,5)}); c.run(); }
  function open(){ $("#palette").classList.add("show"); box.value=""; build(); setTimeout(()=>box.focus(),10); }
  function close(){ $("#palette").classList.remove("show"); }
  box.addEventListener("input",build);
  box.addEventListener("keydown",e=>{ const n=list.length; if(e.key==="ArrowDown"||e.key==="ArrowUp"){ e.preventDefault(); if(n) sel=(sel+(e.key==="ArrowDown"?1:-1)+n)%n; mark(); } else if(e.key==="Enter"){ e.preventDefault(); run(sel); } });
  out.addEventListener("click",e=>{ const it=e.target.closest(".it"); if(it) run(+it.dataset.i); });
  $("#palette").addEventListener("mousedown",e=>{ if(e.target.id==="palette") close(); });
  return {open,close};
})();
function openPal(){ Palette.open(); } function closePal(){ Palette.close(); }