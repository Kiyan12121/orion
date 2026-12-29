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
