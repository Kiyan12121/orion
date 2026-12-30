/* ORION 8.33 — the Settings page and the screensaver.
   Settings: the same controls as before (every id is kept, so saving works exactly as it did), sorted into sections with search. */
(()=>{
  const box=$("#vSet .modal"); if(!box) return;
  const row=id=>{ const e=document.getElementById(id); return e&&(e.closest("label.tog")||e.closest(".field")||e); };
  const S=[
    ["you","You","So I know who I'm talking to.",["sOwner","sTitle","sName","sPlace","sAbout"]],
    ["look","Look","Pick a look, then fine-tune it.",["@looks","skyTog","sText","sSimple","sSfx","sFs","sBoot"]],
    ["voice","Voice","How I sound, and how I listen.",["sVoice","sEngine","sSpeak","sAcks","sGreet","sModeVoice","#Listening","sPatience","sSens","sConvo","sBarge","sDuck"]],
    ["brains","Brains","Each key adds its own free allowance.",["sKeys","#On this PC","sLocal","sLocalV"]],
    ["screen","Second screen","A live display on your other monitor. It changes to suit what you're doing.",["sMonitors","sMainMon","sHudMon","sHud","sHudAuto","@hud"]],
    ["tiktok","TikTok","Your follower numbers, from TikTok's official sign-in.",["@tiktok"]],
    ["away","Away and lock","What happens when you step away.",["sSaver","@saver","sLock","sBreakVoice"]],
    ["auto","Automation","What I do without being asked.",["aPlan","aBook","aCheckin","sPro","aJots","aClip","sAutoMode","sSuit","#Safety","sSafe","aBackup","aRestart"]],
    ["speed","Speed","For smaller laptops.",["@low","sVis"]],
    ["modes","Your modes","Make a mode with its own colour and personality.",["cmName","cmCol","cmPersona","cmAdd","cmList"]]];
  const LOOKS=[["aurora","Aurora"],["hud","Jarvis HUD"],["core","Orion Core"],["halo","Halo"]];
  const extra={
    looks:()=>{ const d=document.createElement("div"); d.className="setlooks"; d.setAttribute("role","radiogroup"); d.setAttribute("aria-label","Look"); d.innerHTML=LOOKS.map(([k,n])=>`<button type="button" role="radio" data-k="${k}"><span class="pv ${k}"><i></i></span>${n}</button>`).join(""); d.onclick=e=>{ const b=e.target.closest("button"); if(!b) return; $("#sSkin").value=b.dataset.k; saveUi({skin:b.dataset.k}); marks(); }; return d; },
    hud:()=>{ const d=document.createElement("div"); d.className="setbtns"; const a=$("#sHudTest"); a.textContent="Open it now"; d.append(a); d.insertAdjacentHTML("beforeend",`<button type="button" class="btn small" id="sHudWin">Preview in a window</button>`); d.querySelector("#sHudWin").onclick=async()=>{ try{ const r=await api.hud_toggle(true,"window"); toast(r.msg); }catch(e){ toast("The second screen only opens from the desktop app."); } }; return d; },
    saver:()=>{ const d=document.createElement("div"); d.className="field"; d.innerHTML=`<label for="sSvLook">Screensaver style</label><div class="voicerow"><select id="sSvLook"><option value="auto">Match my look</option><option value="sky">Northern lights</option><option value="globe">Hologram globe</option></select><button type="button" class="btn small" id="sSvTry">Show me</button></div>`; d.querySelector("select").onchange=e=>saveUi({saver:e.target.value}); d.querySelector("button").onclick=()=>{ $("#vSet").classList.remove("show"); setTimeout(svStart,350); }; return d; },
    tiktok:()=>{ const d=document.createElement("div"); d.className="setbtns"; d.innerHTML=`<button type="button" class="btn small">Set up TikTok</button><small>Connect, reconnect, or change your app keys.</small>`; d.firstChild.onclick=()=>{ $("#vSet").classList.remove("show"); TikTok.show(); }; return d; },
    low:()=>{ const d=document.createElement("div"); d.className="setbtns"; d.innerHTML=`<button type="button" class="btn small">Low-RAM mode</button><small>About half the memory, with no animations.</small>`; d.firstChild.onclick=()=>{ $("#vSet").classList.remove("show"); LowRam.show(); }; return d; }};
  /* labels were typed in capitals: read them as sentences */
  const KEEP=/\b(orion|ai|hud|pin|pc|ollama|root)\b/gi, calm=t=>t===t.toUpperCase()&&/[A-Z]{3}/.test(t)?t.toLowerCase().replace(/[a-z]/,c=>c.toUpperCase()).replace(KEEP,w=>/ollama|root/i.test(w)?w[0].toUpperCase()+w.slice(1).toLowerCase():w.toUpperCase()):t;
  const soft=r=>r.querySelectorAll("label,button,a").forEach(l=>l.childNodes.forEach(n=>{ if(n.nodeType===3) n.data=calm(n.data); }));
  const undash=r=>r.querySelectorAll(".tog small").forEach(m=>{ const n=m.firstChild; if(n&&n.nodeType===3) n.data=n.data.replace(/^\s*[—…]\s*/,"").replace(/^[a-z]/,c=>c.toUpperCase()); });
  /* these three shared a row with something else */
  ["sText"].forEach(id=>{ const e=$("#"+id), f=document.createElement("div"); f.className="field"; f.innerHTML="<label>Text size</label>"; f.append(e); box.append(f); });
  const nav=document.createElement("nav"), body=document.createElement("div"), foot=box.querySelector("#sSave").closest(".row2"); body.className="setbody"; nav.className="setnav"; nav.setAttribute("aria-label","Settings sections");
  nav.innerHTML=`<h2>Settings</h2><input id="setFind" type="search" placeholder="Find a setting" aria-label="Find a setting">`+S.map(([k,n])=>`<button type="button" data-k="${k}">${n}</button>`).join("");
  for(const [k,n,sub,ids] of S){ const s=document.createElement("section"); s.dataset.k=k; s.innerHTML=`<header><h3>${n}</h3><p>${sub}</p></header>`; ids.forEach(id=>{ if(id[0]==="#") s.insertAdjacentHTML("beforeend",`<h4>${id.slice(1)}</h4>`); else { const e=id[0]==="@"?extra[id.slice(1)]():row(id); if(e){ soft(e); s.append(e); } } }); body.append(s); }
  /* nothing gets lost: anything not placed above lands in Speed & more */
  const keep=$("#sSkin"); keep.hidden=true; [...box.querySelectorAll("input,select,textarea")].forEach(e=>{ if(!body.contains(e)&&e!==keep&&!nav.contains(e)){ const r=e.closest("label.tog")||e.closest(".field")||e; body.lastChild.append(r); } });
  undash(body); box.replaceChildren(nav,body,foot); foot.append(keep); box.classList.add("setpage"); box.setAttribute("role","dialog"); box.setAttribute("aria-label","Settings"); $("#sCancel").textContent="Close"; $("#sSave").textContent="Save changes"; $("#sCancel").classList.remove("deny");
  let cur="you"; const pick=k=>{ cur=k; $("#setFind").value=""; find(); body.scrollTop=0; };
  function find(){ const q=$("#setFind").value.toLowerCase().trim(); box.classList.toggle("finding",!!q); body.querySelectorAll("section").forEach(s=>{ let any=false; [...s.children].forEach(c=>{ if(c.tagName==="HEADER") return; const hit=!q||(c.tagName!=="H4"&&(c.textContent+" "+[...c.querySelectorAll("[placeholder]")].map(x=>x.placeholder).join(" ")).toLowerCase().includes(q)); c.classList.toggle("nohit",!hit); any=any||hit; }); s.hidden=q?!any:s.dataset.k!==cur; }); body.classList.toggle("empty0",!!q&&![...body.children].some(s=>!s.hidden)); nav.querySelectorAll("button").forEach(b=>b.classList.toggle("on",!q&&b.dataset.k===cur)); }
  nav.addEventListener("click",e=>{ const b=e.target.closest("button"); if(b) pick(b.dataset.k); }); $("#setFind").oninput=find; find();
  function marks(){ box.querySelectorAll(".setlooks button").forEach(b=>{ const on=b.dataset.k===UIP.skin; b.classList.toggle("on",on); b.setAttribute("aria-checked",on); }); $("#sSvLook").value=UIP.saver||"auto"; }
  const _o=$("#nSet").onclick; $("#nSet").onclick=async()=>{ await _o(); soft($("#sKeys")); marks(); find(); };
  $("#vSet").addEventListener("mousedown",e=>{ if(e.target.id==="vSet") $("#vSet").classList.remove("show"); }); $("#vSet").addEventListener("keydown",e=>{ if(e.key==="Escape"){ e.stopPropagation(); $("#vSet").classList.remove("show"); } });
  window.Settings={open:async k=>{ await $("#nSet").onclick(); if(k) pick(k); }};
  S.forEach(([k,n])=>CMDS.push([`Settings: ${n}`,()=>Settings.open(k),"SETTINGS"]));
})();

/* ================= screensaver ================= */
(()=>{
  const sky=()=>{ const s=UIP.saver||"auto"; return s==="sky"||(s==="auto"&&UIP.skin!=="hud"&&UIP.skin!=="core"); };
  svBuild=()=>{ if($("#saver")) return; const d=document.createElement("div"); d.id="saver"; d.innerHTML=`<canvas id="svC"></canvas><canvas id="svS" width="320" height="180"></canvas><svg class="hills" viewBox="0 0 1440 200" preserveAspectRatio="none"><path d="M0 120C160 70 300 96 430 84S700 30 860 62s330 50 580 6V200H0z"/><path d="M0 160c220-40 380-10 560-22s300-54 470-30 270 40 410 22V200H0z"/></svg><div class="svvig"></div>
    <div class="svmain"><div class="svclock" id="svClock">--:--</div><div class="svdate" id="svDate"></div><div class="svwx" id="svWx"></div></div>
    <div class="svside"><div class="svnow" id="svNow"></div><div id="svNext"></div><div id="svStat"></div></div>
    <div hidden><i id="svMode"></i><i id="svLog"></i><i id="svCpu"></i><i id="svRam"></i><i id="svJobs"></i><i id="svTick"></i><u id="svCpuB"></u><u id="svRamB"></u></div>`; document.body.append(d); };
  const _start=svStart; svStart=()=>{ svBuild(); $("#saver").classList.toggle("sky",sky()); last=0; _start(); };
  /* the globe repainted the whole screen as fast as it could; both styles now keep to a calm, cheap pace */
  let last=0; const _frame=svFrame; const _raf=window.requestAnimationFrame.bind(window);
  svFrame=ts=>{ if(!SV.on||SV.paused) return; const gap=cfg.low?20000:lite?(sky()?400:140):(sky()?90:45); if(ts-last<gap&&last){ SV.raf=setTimeout(()=>_raf(svFrame),Math.min(1000,gap-(ts-last))); return; } last=ts;
    if(sky()){ const g=$("#svS").getContext("2d"), t=cfg.low?18+ts/6e4:ts/1000; g.clearRect(0,0,320,180); if(Stage8.curtains) Stage8.curtains(g,320,180,t,{n:3,spread:1.3,foot:.56,gap:.09,tall:.56,amp:.95}); SV.raf=_raf(svFrame); }
    else _frame(ts); };
  const _stop=svStop; svStop=u=>{ clearTimeout(SV.raf); _stop(u); };
  const _data=svData; svData=async()=>{ await _data(); const D=SV.data; if(!D) return; const n=(D.next||[]).slice(0,3); $("#svNext").innerHTML=n.map(e=>`<div class="svrow"><b>${esc(e.at)}</b>${esc(e.title)}</div>`).join(""); $("#svStat").innerHTML=D.homework?`<div class="svrow"><b>${D.homework}</b>homework to do</div>`:""; $("#svNow").textContent=D.job?`Working on: ${D.job}`:D.autonomy?"I'll keep an eye on things.":"Standing by."; };
  const _text=svText; svText=()=>{ _text(); $("#svDate").textContent=new Date().toLocaleDateString("en-GB",{weekday:"long",day:"numeric",month:"long"}); };
  CMDS.push(["Start the screensaver",()=>svStart(),"VIEW"]);
})();
