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
    if((s.countdowns||[]).length) out.push(part("Coming up","pocket",`<ul class="texams">${s.countdowns.map(c=>`<li class="${c.days<=7?"near":""}"><b>${c.days}</b><span>${esc(c.name)}<small>${c.days===1?"day to go":"days to go"}</small></span></li>`).join("")}</ul>`));
    if(s.level) out.push(part("Progress","progress",`<p class="tnum">Level ${s.level.level}</p><p class="tsub">${s.level.quests.filter(Boolean).length} of ${s.level.quests.length} quests done today</p>`));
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
      return `${h}<div class="actrow is-${x.kind}${x.read?"":" new"}" data-id="${esc(x.id)}"><time>${tm}</time><div>${x.card?`<button class="actopen" title="Open this card again">${esc(x.text)}</button>`:`<p>${esc(x.text)}</p>`}${x.n>1?`<small>${x.n} times</small>`:""}</div><button class="actx" aria-label="Dismiss"><svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>`; }).join(""); }
  const take=r=>{ if(r&&r.items){ items=r.items; unread=r.unread; } paint(); };
  async function load(){ try{ take(await api.activity_get()); }catch(e){} }
  async function act(b){ try{ take(await api.activity_action(b)); }catch(e){ toast("That didn't save. Try again.","warn"); } }
  function open(){ drawer.classList.add("show"); load().then(()=>{ if(unread) api.activity_action({action:"read"}).then(()=>{ unread=0; bell(); }).catch(()=>{}); }); }   /* new ones stay marked until it's closed */
  function close(){ drawer.classList.remove("show"); items.forEach(x=>x.read=true); }
  $("#bBell").onclick=()=>drawer.classList.contains("show")?close():open();
  $("#nclose").onclick=close; $("#nclear").onclick=()=>act({action:"clear"});
  $("#actfilt").onclick=e=>{ const b=e.target.closest("button"); if(!b) return; filter=b.dataset.f; $$("#actfilt button").forEach(x=>x.classList.toggle("on",x===b)); paint(); };
  list.onclick=e=>{ const row=e.target.closest(".actrow"); if(!row) return; const x=items.find(i=>i.id===row.dataset.id);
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
    if(/\d/.test(raw)&&/[-+*\/x×÷^%]|\b(in|to|of)\b/.test(raw)&&!jot){ const n=++hint; api.quick_calc(raw).then(a=>{ if(n!==hint||!a||box.value.trim()!==raw) return; list.unshift({t:`${raw} = ${a}`,k:"Enter to copy",sec:"Answer",run:()=>navigator.clipboard.writeText(a).then(()=>toast(`Copied ${a}`)).catch(()=>toast(a))}); sel=0; draw(); }).catch(()=>{}); }
    draw(); }
  function draw(){ let sec=""; out.innerHTML=list.map((c,i)=>{ const h=c.sec!==sec?`<h6>${c.sec}</h6>`:""; sec=c.sec; return `${h}<div class="it${i===sel?" sel":""}" role="option" id="${c.id||"pal"+i}" aria-selected="${i===sel}" data-i="${i}"><span>${esc(c.t)}</span><small>${esc(c.k==="page"?"page":c.k)}</small></div>`; }).join(""); mark(true); }
  function mark(top){ [...out.querySelectorAll(".it")].forEach((e,i)=>{ e.classList.toggle("sel",i===sel); e.setAttribute("aria-selected",i===sel); if(i===sel){ box.setAttribute("aria-activedescendant",e.id); if(top) out.scrollTop=0; else e.scrollIntoView({block:"nearest"}); } }); }
  function run(i){ const c=list[i]; if(!c||c.stay) return; close(); if(!["Ask","Jots","Answer"].includes(c.sec)) saveUi({recent:[c.t,...(UIP.recent||[]).filter(t=>t!==c.t)].slice(0,5)}); c.run(); }
  function open(){ $("#palette").classList.add("show"); box.value=""; build(); setTimeout(()=>box.focus(),10); }
  function close(){ $("#palette").classList.remove("show"); }
  box.addEventListener("input",build);
  box.addEventListener("keydown",e=>{ const n=list.length; if(e.key==="ArrowDown"||e.key==="ArrowUp"){ e.preventDefault(); if(n) sel=(sel+(e.key==="ArrowDown"?1:-1)+n)%n; mark(); } else if(e.key==="Enter"){ e.preventDefault(); run(sel); } });
  out.addEventListener("click",e=>{ const it=e.target.closest(".it"); if(it) run(+it.dataset.i); });
  $("#palette").addEventListener("mousedown",e=>{ if(e.target.id==="palette") close(); });
  return {open,close};
})();
function openPal(){ Palette.open(); } function closePal(){ Palette.close(); }
/* ================= one icon set: drawn lines in place of emoji on ORION's own buttons ================= */
(()=>{
  const I={"✉":"M3 6h18v12H3zM3 7l9 7 9-7","📅":"M4 6h16v14H4zM4 10h16M8 3v4M16 3v4","⚙":"M5 5h14v14H5zM9 9h6v6H9zM9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3","👁":"M2 12s4-6 10-6 10 6 10 6-4 6-10 6-10-6-10-6zM12 9a3 3 0 100 6 3 3 0 000-6","📚":"M4 5h7v15H4zM11 5h5v15h-5M16 6l4-1 2 14-4 1z",
    "📢":"M4 10v4h4l8 5V5L8 10zM19 9a4 4 0 010 6","💤":"M20 14A8 8 0 1110 4a7 7 0 0010 10z","✍":"M4 20l1-5L16 4l4 4L9 19zM14 6l4 4","🎙":"M9 4a3 3 0 016 0v7a3 3 0 01-6 0zM5 11a7 7 0 0014 0M12 18v3","🌤":"M12 8a4 4 0 100 8 4 4 0 000-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
    "🌍":"M12 3a9 9 0 100 18 9 9 0 000-18M3 12h18M12 3c-6 6-6 12 0 18M12 3c6 6 6 12 0 18","🛡":"M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM9 12l2 2 4-4","🦾":"M12 3l7 4v6l-7 8-7-8V7zM9 11l3 2 3-2","💠":"M12 3l8 9-8 9-8-9zM4 12h16M12 3v18","◎":"M12 4a8 8 0 100 16 8 8 0 000-16M12 9a3 3 0 100 6 3 3 0 000-6M12 1v3M12 20v3M1 12h3M20 12h3",
    "🗂":"M3 6h6l2 2h10v11H3zM8 13h8M12 11v5","↩":"M9 5L4 10l5 5M4 10h10a5 5 0 010 10h-3","📦":"M4 8l8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9","👯":"M8 8h12v12H8zM4 16V4h12","🔤":"M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M8 16l4-9 4 9M9.500 13h5","🎨":"M13 6l5 5M4 20l1-4 9-9 4 4-9 9zM15 5l2-2 4 4-2 2","📶":"M4 17a9 9 0 1116 0M12 15l4-6M12 14a1.500 1.500 0 100 3 1.500 1.500 0 000-3",
    "🚀":"M12 3v9M7 6a8 8 0 1010 0","🪟":"M3 5h18v14H3zM12 5v14","🎯":"M3 5h18v14H3zM7 9h10v6H7z","🌧":"M7 14a4 4 0 010-8 5 5 0 019-1 4 4 0 011 9M8 17l-1 4M13 17l-1 4M18 17l-1 4","🟫":"M3 12h2l2-6 3 12 3-9 3 6 2-3h3","⬜":"M4 10v4M8 6v12M12 9v6M16 4v16M20 10v4","🌊":"M2 9c3-4 5 4 9 0s6 4 11 0M2 16c3-4 5 4 9 0s6 4 11 0","☕":"M4 9h13v6a5 5 0 01-5 5H9a5 5 0 01-5-5zM17 10h2a2 2 0 010 5h-2M9 3v3M13 3v3",
    "🪐":"M12 7a5 5 0 100 10 5 5 0 000-10M5 15c-6 5 2 4 9-1s10-10 3-7","📞":"M6 3l3 5-2 2c1 3 4 6 7 7l2-2 5 3c0 2-2 3-4 3C10 21 3 14 3 7c0-2 1-4 3-4z","🎓":"M2 9l10-5 10 5-10 5zM6 11v5c3 3 9 3 12 0v-5M22 9v6","📷":"M3 7h4l2-3h6l2 3h4v12H3zM12 9a4 4 0 100 8 4 4 0 000-8","🎮":"M7 7h10a5 5 0 014 8c-1 4-4 4-5 1H8c-1 3-4 3-5-1a5 5 0 014-8zM8 10v4M6 12h4M16 11v2",
    "🎬":"M3 9h18v11H3zM3 9l1-4 16-2 1 4M9 4l2 4M15 3l2 4","📨":"M3 6h18v12H3zM3 7l9 7 9-7","⚡":"M13 2L5 14h6l-1 8 9-13h-6z","📊":"M4 20V10M10 20V4M16 20v-7M21 20H2","🔎":"M10 4a6 6 0 100 12 6 6 0 000-12M15 15l6 6","⚖":"M12 3v18M7 21h10M4 7h16M4 7l-3 7h6zM20 7l-3 7h6z","🧾":"M5 3h14v18l-3-2-2 2-2-2-2 2-2-2-3 2zM9 8h6M9 12h6",
    "💷":"M17 7a4 4 0 00-8 1v8c0 2-1 4-3 4h12M6 13h8","🔊":"M4 10v4h4l5 4V6L8 10zM16 9a4 4 0 010 6M19 6a8 8 0 010 12"};
  $$("#stage button,#stage label,#stage h5,.stage button,.stage label,.stage h5,.pages button,.pages label,.pages h5").forEach(el=>{ const t=el.firstChild; if(!t||t.nodeType!==3) return;
    const m=t.data.match(/^\s*(\p{Extended_Pictographic}|◎)\uFE0F?\s*/u); if(!m||!I[m[1]]) return;
    t.data=t.data.slice(m[0].length); if(el.tagName==="H5") return; t.before(Object.assign(document.createElement("template"),{innerHTML:`<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${I[m[1]]}"/></svg>`}).content); });
})();
/* ================= Low-RAM mode: the button and its panel ================= */
const LowRam=(()=>{ let S=null; const veil=$("#vLow"), btn=$("#bLow");
  function live(on){ cfg.low=on; lite=on||!!S.lite; document.body.classList.toggle("low",on); document.body.classList.toggle("lite",lite); try{ initBg(); }catch(e){} }
  function paint(){ const on=S.on, wait=S.on!==S.started; btn.classList.toggle("on",on); btn.setAttribute("aria-pressed",on); btn.title=on?"Low-RAM mode is on":"Low-RAM mode"; $("#hcProf").value=S.profile; $("#hcLow").textContent=on?"LOW-RAM MODE IS ON":"TURN ON LOW-RAM MODE";
    $("#lowNow").innerHTML=wait?`It's ${on?"on":"off"} now. <b>Restart ORION</b> to finish: ${on?"that's what frees most of the memory.":"that brings everything back."}`:`${on?"It's on.":"It's off."}${S.mb?` ORION is using <b>${S.mb} MB</b> of this PC's ${S.ram} GB.`:""}`;
    $("#lowGo").textContent=wait?"Restart now":on?"Turn off and restart":"Turn on and restart"; $("#lowLater").textContent=wait?(on?"Turn it back off":"Turn it back on"):on?"Turn off, restart later":"Turn on, restart later"; }
  async function show(open=true){ try{ S=await api.low_ram_get(); }catch(e){ return; } live(S.on); paint(); if(open){ veil.classList.add("show"); $("#lowGo").focus(); } }
  async function set(on,re){ if(re) $("#lowNow").textContent="Restarting. I'll be back in a moment, sir."; try{ S=await api.low_ram_set(on,re); live(S.on); if(!re) paint(); }catch(e){ toast("That didn't save. Try again.","warn"); } }
  const close=()=>veil.classList.remove("show");
  btn.onclick=$("#hcLow").onclick=()=>show(); $("#lowX").onclick=close; veil.addEventListener("mousedown",e=>{ if(e.target===veil) close(); }); veil.addEventListener("keydown",e=>{ if(e.key==="Escape"){ e.stopPropagation(); close(); } });
  $("#lowGo").onclick=()=>set(S.on!==S.started?S.on:!S.on,true); $("#lowLater").onclick=()=>set(!S.on,false);
  const t=setInterval(()=>{ if(api&&$("#boot").classList.contains("gone")){ clearInterval(t); show(false); } },900);
  CMDS.push(["Low-RAM mode",()=>show(),"VIEW"]);
  return {show}; })();
