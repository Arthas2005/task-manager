(function(){
'use strict';
const {$,$$,CSRF}=window.App;
const kanban=$('#kanban');if(!kanban)return;
const BOARD=kanban.dataset.board;
const fa=window.App.toFa;
let current=null,dirty=false,suppressClick=false;

/* ───── مودال جزئیات تسک ───── */
const taskOv=$('#m-task'),taskBox=$('.modal',taskOv);
async function loadTask(){
 try{
  const r=await fetch(`/tasks/${current}/modal`,{headers:{'X-Requested-With':'fetch'}});
  if(!r.ok)throw 0;
  const keepScroll=taskBox.scrollTop;taskBox.innerHTML=await r.text();taskBox.scrollTop=keepScroll;
 }catch(e){App.toast('بارگذاری کارت ممکن نشد','error');App.closeModals()}
}
async function openTask(id){current=id;dirty=false;taskBox.innerHTML='<div class="loading">در حال بارگذاری…</div>';App.openModal(taskOv);await loadTask()}
App.afterModal=()=>{dirty=true;loadTask()};
document.addEventListener('modalclose',()=>{if(dirty){dirty=false;location.href=location.pathname}current=null});

taskOv.addEventListener('click',e=>{
 if(e.target.closest('[data-toggle-edit]'))$('.task-modal',taskOv).classList.toggle('editing');
 const dz=e.target.closest('#dropzone');if(dz)$('#file-input',taskOv).click();
});
taskOv.addEventListener('change',e=>{if(e.target.id==='file-input'){upload([...e.target.files]);e.target.value=''}});
taskOv.addEventListener('dragover',e=>{const dz=e.target.closest('#dropzone');if(dz){e.preventDefault();dz.classList.add('over')}});
taskOv.addEventListener('dragleave',e=>{const dz=e.target.closest('#dropzone');if(dz)dz.classList.remove('over')});
taskOv.addEventListener('drop',e=>{const dz=e.target.closest('#dropzone');if(dz){e.preventDefault();dz.classList.remove('over');upload([...e.dataTransfer.files])}});
taskOv.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.id==='dropzone'){e.preventDefault();$('#file-input',taskOv).click()}});
async function upload(files){
 const dz=$('#dropzone',taskOv);if(!dz||!files.length)return;let ok=false;
 for(const f of files){
  dz.textContent='در حال آپلود: '+f.name;const fd=new FormData();fd.append('file',f);
  try{const r=await fetch(dz.dataset.url,{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','X-CSRF-Token':CSRF}});
   const j=await r.json().catch(()=>({}));if(!r.ok||j.ok===false)App.toast(j.error||'آپلود ناموفق بود','error');else ok=true}
  catch(err){App.toast('آپلود ناموفق بود','error')}
 }
 if(ok){dirty=true}await loadTask();
}

/* ───── ساخت تسک: تنظیم ستون مقصد ───── */
const createOv=$('#m-create');
if(createOv)createOv.addEventListener('opened',e=>{
 const s=e.detail.dataset.status||'todo';$('input[name=status]',createOv).value=s;
 const names={todo:'برای انجام',doing:'در حال انجام',done:'انجام‌شده'};$('#create-col').textContent='· '+names[s];
});

/* ───── فیلتر ───── */
const fq=$('#f-q'),fa_=$('#f-assignee'),fp=$('#f-priority'),fl=$('#f-label'),fc=$('#f-clear');
function updateCounts(){
 let total=0;$$('.col',kanban).forEach(c=>{const n=$$('.task-card',c).length;total+=n;$('.count',c).textContent=fa(n)});
 const t=$('#total-count');if(t)t.textContent=fa(total);
}
function applyFilter(){
 const q=fq.value.trim().toLowerCase(),a=fa_.value,p=fp.value,l=fl?fl.value:'';
 $$('.task-card').forEach(c=>{
  const ok=(!q||c.dataset.search.includes(q))&&(!a||c.dataset.assignee===a)&&(!p||c.dataset.priority===p)&&(!l||c.dataset.labels.includes(','+l+','));
  c.classList.toggle('hidden',!ok);
 });
 fc.hidden=!(q||a||p||l);
}
[fq,fa_,fp,fl].forEach(x=>x&&x.addEventListener('input',applyFilter));
fc.addEventListener('click',()=>{[fq,fa_,fp,fl].forEach(x=>x&&(x.value=''));applyFilter()});

/* ───── کلیک روی کارت ───── */
kanban.addEventListener('click',e=>{
 if(suppressClick)return;
 const c=e.target.closest('.task-card');if(c)openTask(+c.dataset.id);
});
kanban.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.classList.contains('task-card'))openTask(+e.target.dataset.id)});
if(window.OPEN_TASK)openTask(window.OPEN_TASK);

/* ───── درگ‌اند‌دراپ (ماوس و لمس) ───── */
let st=null,lastX=0,lastY=0,scrollTimer=null;
const blockTouch=e=>{if(st&&st.started)e.preventDefault()};
document.addEventListener('touchmove',blockTouch,{passive:false});
kanban.addEventListener('contextmenu',e=>{if(st&&st.type==='touch')e.preventDefault()});
kanban.addEventListener('pointerdown',e=>{
 if(e.button>0)return;
 const card=e.target.closest('.task-card');if(!card||card.dataset.drag!=='1')return;
 st={card,x:e.clientX,y:e.clientY,type:e.pointerType,started:false,timer:null};lastX=e.clientX;lastY=e.clientY;
 if(st.type==='touch'){const s=st;s.timer=setTimeout(()=>{if(st===s)start(lastX,lastY)},260)}
 window.addEventListener('pointermove',onMove);window.addEventListener('pointerup',onUp);window.addEventListener('pointercancel',onCancel);
});
function cleanupListeners(){window.removeEventListener('pointermove',onMove);window.removeEventListener('pointerup',onUp);window.removeEventListener('pointercancel',onCancel);clearInterval(scrollTimer)}
function start(x,y){
 const s=st,card=s.card,r=card.getBoundingClientRect();s.started=true;clearTimeout(s.timer);
 s.dx=x-r.left;s.dy=y-r.top;s.w=r.width;s.h=r.height;
 s.origParent=card.parentNode;s.origNext=card.nextElementSibling;s.fromStatus=card.closest('.dropzone').dataset.status;
 s.ghost=document.createElement('div');s.ghost.className='drag-ghost';s.ghost.style.height=Math.max(44,r.height)+'px';s.ghost.textContent='⇠ کارت را به اینجا رها کنید';
 card.parentNode.insertBefore(s.ghost,card);
 card.classList.add('dragging');card.style.width=r.width+'px';card.style.left=r.left+'px';card.style.top=r.top+'px';
 document.body.appendChild(card);document.body.style.userSelect='none';
 if(navigator.vibrate&&s.type==='touch')navigator.vibrate(10);
 scrollTimer=setInterval(autoScroll,16);
}
function move(x,y){
 const s=st;s.card.style.left=(x-s.dx)+'px';s.card.style.top=(y-s.dy)+'px';
 const el=document.elementFromPoint(x,y),zone=el&&el.closest('.dropzone');
 $$('.dropzone.over').forEach(z=>z!==zone&&z.classList.remove('over'));
 if(!zone)return;zone.classList.add('over');
 const cards=$$('.task-card',zone).filter(c=>!c.classList.contains('hidden'));let before=null;
 for(const c of cards){const r=c.getBoundingClientRect();if(y<r.top+r.height/2){before=c;break}}
 if(before){if(s.ghost.nextElementSibling!==before)zone.insertBefore(s.ghost,before)}
 else{const last=cards[cards.length-1];const ref=last?last.nextSibling:zone.firstChild;if(s.ghost.parentNode!==zone||s.ghost.previousElementSibling!==last)zone.insertBefore(s.ghost,ref)}
}
function autoScroll(){
 if(!st||!st.started)return;const wrap=kanban.parentElement,r=wrap.getBoundingClientRect();
 if(lastX>r.right-50)wrap.scrollLeft+=14;else if(lastX<r.left+50)wrap.scrollLeft-=14;
 if(lastY>innerHeight-70)window.scrollBy(0,14);else if(lastY<70)window.scrollBy(0,-14);
 move(lastX,lastY);
}
function onMove(e){
 lastX=e.clientX;lastY=e.clientY;if(!st)return;
 if(!st.started){
  const d=Math.hypot(lastX-st.x,lastY-st.y);
  if(st.type==='touch'){if(d>9){clearTimeout(st.timer);finish(true)}return}
  if(d>5)start(lastX,lastY);else return;
 }
 e.preventDefault();move(lastX,lastY);
}
function finish(cancelOnly){cleanupListeners();document.body.style.userSelect='';st=null}
function onCancel(){
 if(!st)return;const s=st;
 if(s.started){s.origParent.insertBefore(s.card,s.origNext);restore(s)}
 clearTimeout(s.timer);finish();
}
function restore(s){s.card.classList.remove('dragging');s.card.style.cssText='';s.ghost&&s.ghost.remove();$$('.dropzone.over').forEach(z=>z.classList.remove('over'))}
async function onUp(){
 if(!st)return;const s=st;clearTimeout(s.timer);
 if(!s.started){finish();return}
 const zone=s.ghost.parentNode&&s.ghost.parentNode.closest?s.ghost.closest('.dropzone'):null;
 if(!zone){s.origParent.insertBefore(s.card,s.origNext);restore(s);finish();return}
 const nextCard=(()=>{let n=s.ghost.nextElementSibling;while(n&&!n.classList.contains('task-card'))n=n.nextElementSibling;return n})();
 s.ghost.replaceWith(s.card);restore(s);
 const status=zone.dataset.status,beforeId=nextCard?nextCard.dataset.id:'';
 const origNextId=(()=>{let n=s.origNext;while(n&&!n.classList.contains('task-card'))n=n.nextElementSibling;return n?n.dataset.id:''})();
 const unchanged=status===s.fromStatus&&beforeId===origNextId;
 finish();suppressClick=true;setTimeout(()=>suppressClick=false,60);
 updateCounts();
 if(unchanged)return;
 const fd=new FormData();fd.append('status',status);fd.append('before',beforeId);
 try{
  const r=await fetch(`/tasks/${s.card.dataset.id}/move`,{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','X-CSRF-Token':CSRF}});
  const j=await r.json().catch(()=>({}));
  if(!r.ok||j.ok===false){App.toast(j.error||'جابه‌جایی ذخیره نشد','error');setTimeout(()=>location.reload(),900)}
 }catch(err){App.toast('ارتباط با سرور برقرار نشد','error');setTimeout(()=>location.reload(),900)}
}
})();
