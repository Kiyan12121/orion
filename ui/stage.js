/* ORION 8.33 — the layout around the Aurora orb and the Jarvis reactor: greeting, what's next, and four live readouts.
   The orb and reactor themselves are untouched. Also the optional northern-lights sky for Aurora, painted very small and
   scaled up (light is soft anyway), so it costs almost nothing.
   Shares globals with index.html (api, cfg, state, speaking, Voice, micLevel, lite, UIP, applyUi, go, loopNext). */
const Stage8=(()=>{
  const core=$(".stage .core"), orb=$(".stage .orb"); if(!core||!orb) return {};
  document.body.insertAdjacentHTML("afterbegin",`<div id="sky" aria-hidden="true"><canvas id="skycv" width="256" height="144"></canvas><i class="stars"></i><svg class="hills" viewBox="0 0 1440 200" preserveAspectRatio="none"><path d="M0 120C160 70 300 96 430 84S700 30 860 62s330 50 580 6V200H0z"/><path d="M0 160c220-40 380-10 560-22s300-54 470-30 270 40 410 22V200H0z"/></svg></div>`);
  core.insertAdjacentHTML("beforeend",`<div class="hello8"><h2 id="h8t"></h2><p id="h8p"></p></div><div class="gl8" id="gl8"></div>`);
  const PAGE={next:"sched",weather:"today",tiktok:"streams",money:"ventures"};
  let G=[], D=null, lastSky=0, PAL=null, palKey="", lvl=0;
  const look=()=>UIP&&UIP.skin, aur=()=>look()==="aurora", hud=()=>!["aurora","core","halo"].includes(look());
  const onStage=()=>!document.querySelector(".stage.wide")&&!document.querySelector("#liveview.show"), asleep=()=>document.hidden||document.body.classList.contains("ghost");

  /* stars: one element, many shadows, always the same sky */
  { let s=7; const r=()=>(s=(s*16807)%2147483647)/2147483647; let sh=[]; for(let i=0;i<110;i++){ const a=(.15+r()*.65).toFixed(2); sh.push(`${(r()*100).toFixed(1)}vw ${(r()*72).toFixed(1)}vh 0 ${r()<.12?.8:0}px rgba(214,232,255,${a})`); } $("#sky .stars").style.boxShadow=sh.join(","); }

  /* ---- colour: the theme's accent, and the two colours a real aurora would put either side of it ---- */
  function hsl(rgb){ let [r,g,b]=rgb.split(",").map(v=>v/255), mx=Math.max(r,g,b), mn=Math.min(r,g,b), l=(mx+mn)/2, d=mx-mn, h=0, s=0; if(d){ s=d/(1-Math.abs(2*l-1)); h=mx===r?((g-b)/d)%6:mx===g?(b-r)/d+2:(r-g)/d+4; } return [h*60,s*100,l*100]; }
  function palette(){ const cs=getComputedStyle(document.body), rgb=(cs.getPropertyValue(state==="idle"?"--ar":state==="thinking"?"--thinkr":"--listenr")||"63,216,255").trim(); if(rgb===palKey) return PAL; palKey=rgb;
    const [h,s,l]=hsl(rgb), cool=h>95&&h<265, sat=Math.min(92,s), c=(dh,li)=>`hsla(${(h+dh+360)%360},${sat}%,${li}%,`;
    const low=c(cool?-34:12,62), mid=c(0,58), top=c(cool?66:-44,56);
    PAL={rgb,strips:[0,1,2].map(k=>{ const v=document.createElement("canvas"); v.width=1; v.height=96; const g=v.getContext("2d"), q=g.createLinearGradient(0,0,0,96); q.addColorStop(0,top+"0)"); q.addColorStop(.3,top+(.22+k*.05)+")"); q.addColorStop(.62,mid+(.5-k*.08)+")"); q.addColorStop(.9,low+(.95-k*.15)+")"); q.addColorStop(1,low+"0)"); g.fillStyle=q; g.fillRect(0,0,1,96); return v; })}; return PAL; }

  /* a curtain is a row of vertical rays whose foot follows a slow wave */
  function curtains(g,W,H,t,o){ const p=palette(); g.globalCompositeOperation="lighter";
    for(let k=0;k<o.n;k++){ const st=o.step||2; for(let x=0;x<W;x+=st){ const u=x/W, w=u*o.spread+k*.37;
        const foot=o.foot*H+k*o.gap*H+Math.sin(w*3.1+t*.11+k*1.7)*.085*H+Math.sin(w*7.7-t*.16+k)*.035*H;
        const ray=.5+.5*Math.sin(w*41+Math.sin(w*9+t*.28+k)*3.2+t*.35), fold=.5+.5*Math.sin(w*5.2-t*.13+k*2.1);
        const env=Math.pow(Math.max(0,Math.sin(Math.PI*Math.min(1,Math.max(0,u*.94+.03+.07*Math.sin(t*.05+k*2))))),.8), h=H*o.tall*(.55+.45*fold)*(.72+.28*ray);
        g.globalAlpha=Math.min(1,env*(.16+.84*ray*ray)*(.35+.65*fold)*o.amp*(1-k*.2)); g.drawImage(p.strips[k%3],0,0,1,96,x,foot-h,st+.6,h); } }
    g.globalAlpha=1; g.globalCompositeOperation="source-over"; }

  const sky=$("#skycv"), sg=sky.getContext("2d");
  function paintSky(t){ sg.clearRect(0,0,256,144); curtains(sg,256,144,t,{n:3,spread:1.25,foot:.52,gap:.1,tall:.5,amp:.62+lvl*.5}); }

  /* ---- words ---- */
  const hello=()=>{ const h=new Date().getHours(); return h<5?"Still up":h<12?"Good morning":h<18?"Good afternoon":"Good evening"; };
  function words(){ const det=$("#statusdetail").textContent, ttl=(cfg&&cfg.title)||"sir";
    $("#h8t").textContent=state==="listening"?"I'm listening.":state==="thinking"?"One moment.":`${hello()}, ${ttl}.`;
    $("#h8p").textContent=state!=="idle"?(state==="listening"?"Speak, then pause.":det):D&&D.next?`${D.next.title==="Nothing pressing"?"Nothing pressing. The day's yours.":D.next.title+". "+D.next.why}`:"All systems online."; }
  function glances(){ $("#gl8").innerHTML=G.slice(0,4).map((g,i)=>`<button data-p="${PAGE[g.k]||"today"}" class="g${i}${g.warn?" warn":""}"><small>${esc(g.k==="tiktok"?"TikTok":g.label.charAt(0)+g.label.slice(1).toLowerCase())}</small><b>${esc(g.title)}</b><span>${esc(g.sub)}</span></button>`).join(""); }
  $("#gl8").onclick=e=>{ const b=e.target.closest("button"); if(b) go(b.dataset.p); };

  /* the optional northern-lights sky: drifts when there's power to spare, a still picture otherwise */
  const skyOn=()=>aur()&&UIP.sky;
  function frame(now){ loopNext(frame); if(asleep()||!skyOn()) return; const t=now/1000, want=speaking?.8:state==="thinking"?.4:0; lvl+=(want-lvl)*.2;
    const gap=cfg.low||lite||!onStage()?1e9:110; if(now-lastSky>gap||palKey!==paintSky.k){ lastSky=now; paintSky(cfg.low||lite?18:t); paintSky.k=palKey; } }
  async function load(){ try{ [G,D]=await Promise.all([api.look_data(),api.today_get()]); }catch(e){} glances(); words(); }
  function show(){ palKey=""; if(skyOn()){ palette(); paintSky(18); paintSky.k=palKey; lastSky=performance.now(); } words(); }

  const _apply=applyUi; applyUi=u=>{ _apply(u); document.body.classList.toggle("skin-hud",hud()); document.body.classList.toggle("st8",hud()||aur()); document.body.classList.toggle("sky",!!skyOn()); if($("#sSky")) $("#sSky").checked=!!UIP.sky; show(); };
  const _set=setState; setState=s=>{ _set(s); words(); }; const _sp=setSpeaking; setSpeaking=on=>{ _sp(on); words(); };
  const _th=applyTheme; applyTheme=t=>{ _th(t); setTimeout(show,30); };
  const _ss=setStatus; setStatus=(a,b)=>{ _ss(a,b); if(state!=="idle") words(); };
  setInterval(()=>{ if(!asleep()&&(aur()||hud()))words(); },30000); setInterval(()=>{ if(api&&!asleep()) load(); },6e5);
  const _ev=ui.event; ui.event=e=>{ _ev(e); if(e.kind==="schedule_changed") load(); };
  const w=setInterval(()=>{ if(api&&api.look_data&&$("#boot").classList.contains("gone")){ clearInterval(w); applyUi({}); load(); } },400);
  const sk=$("#sSkin"); if(sk) sk.parentElement.insertAdjacentHTML("beforeend",`<label class="tog" id="skyTog" style="margin-top:10px"><input type="checkbox" id="sSky"> Northern lights behind Aurora</label>`), $("#sSky").onchange=e=>saveUi({sky:e.target.checked});
  CMDS.push(["Northern lights on / off",()=>saveUi({skin:"aurora",sky:!UIP.sky}),"LOOK"]);
  /* the look button swaps the two looks people actually use; Core and Halo stay in Settings and Ctrl+K */
  const sb=$("#skinBtn"); sb.title="Switch look: Aurora / Jarvis HUD"; const old=sb.onclick; sb.onclick=()=>{ if(!(aur()||hud())) return old(); const n=aur()?"hud":"aurora"; saveUi({skin:n}); toast(n==="hud"?"Jarvis HUD":"Aurora"); sfx("card"); };
  [["Aurora","aurora"],["Jarvis HUD","hud"],["Orion Core","core"],["Halo","halo"]].forEach(([n,k])=>CMDS.push([n+" look",()=>saveUi({skin:k}),"LOOK"]));
  applyUi({}); requestAnimationFrame(frame);
  return {load, curtains, palette};
})();
