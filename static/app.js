(function(){
'use strict';
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const CSRF=document.body.dataset.csrf;
const App=window.App={$,$$,CSRF};

/* ───── اعداد و تاریخ شمسی ───── */
const FA='۰۱۲۳۴۵۶۷۸۹';
const toFa=s=>String(s).replace(/\d/g,d=>FA[d]);
const toEn=s=>String(s).replace(/[۰-۹]/g,d=>FA.indexOf(d)).replace(/[٠-٩]/g,d=>'٠١٢٣٤٥٦٧٨٩'.indexOf(d));
const MONTHS=['فروردین','اردیبهشت','خرداد','تیر','مرداد','شهریور','مهر','آبان','آذر','دی','بهمن','اسفند'];
const WD=['ش','ی','د','س','چ','پ','ج'];
const div=(a,b)=>Math.floor(a/b);
function g2j(gy,gm,gd){const t=[0,31,59,90,120,151,181,212,243,273,304,334];const gy2=gm>2?gy+1:gy;
 let days=355666+365*gy+div(gy2+3,4)-div(gy2+99,100)+div(gy2+399,400)+gd+t[gm-1];
 let jy=-1595+33*div(days,12053);days%=12053;jy+=4*div(days,1461);days%=1461;
 if(days>365){jy+=div(days-1,365);days=(days-1)%365}
 let jm,jd;if(days<186){jm=1+div(days,31);jd=1+days%31}else{jm=7+div(days-186,30);jd=1+(days-186)%30}
 return[jy,jm,jd]}
function j2g(jy,jm,jd){jy+=1595;
 let days=-355668+365*jy+div(jy,33)*8+div((jy%33)+3,4)+jd+(jm<7?(jm-1)*31:(jm-7)*30+186);
 let gy=400*div(days,146097);days%=146097;
 if(days>36524){days--;gy+=100*div(days,36524);days%=36524;if(days>=365)days++}
 gy+=4*div(days,1461);days%=1461;if(days>365){gy+=div(days-1,365);days=(days-1)%365}
 let gd=days+1;const leap=(gy%4===0&&gy%100!==0)||gy%400===0;
 const s=[0,31,leap?29:28,31,30,31,30,31,31,30,31,30,31];let gm=0;while(gm<13&&gd>s[gm]){gd-=s[gm];gm++}
 return[gy,gm,gd]}
const jDays=(y,m)=>m<=6?31:m<=11?30:(g2j(...j2g(y,12,30)).join()===[y,12,30].join()?30:29);
const todayJ=()=>{const d=new Date();return g2j(d.getFullYear(),d.getMonth()+1,d.getDate())};
App.g2j=g2j;App.j2g=j2g;App.toFa=toFa;App.toEn=toEn;

/* ───── تم ───── */
function applyTheme(t){const dark=t==='dark'||(t==='auto'&&matchMedia('(prefers-color-scheme: dark)').matches);
 document.documentElement.dataset.theme=dark?'':'light';const b=$('#theme-btn');if(b)b.textContent=dark?'☀️':'🌙';
 $$('[data-theme-set]').forEach(x=>x.classList.toggle('on',x.dataset.themeSet===t))}
function curTheme(){try{return localStorage.getItem('theme')||'dark'}catch(e){return'dark'}}
function setTheme(t){try{localStorage.setItem('theme',t)}catch(e){}applyTheme(t)}
applyTheme(curTheme());
document.addEventListener('click',e=>{
 if(e.target.closest('#theme-btn')){setTheme(document.documentElement.dataset.theme==='light'?'dark':'light')}
 const ts=e.target.closest('[data-theme-set]');if(ts)setTheme(ts.dataset.themeSet);
});

/* ───── منوی کناری و اعلان‌ها ───── */
const sb=$('#sidebar'),bd=$('#sb-backdrop');
function toggleSb(on){if(!sb)return;sb.classList.toggle('open',on);bd&&bd.classList.toggle('show',on)}
document.addEventListener('click',e=>{
 if(e.target.closest('#menu-btn'))toggleSb(!sb.classList.contains('open'));
 else if(e.target.closest('#sb-backdrop'))toggleSb(false);
 const n=$('#notif');if(!n)return;
 if(e.target.closest('#bell')){e.stopPropagation();n.classList.toggle('open')}
 else if(!e.target.closest('#notif'))n.classList.remove('open');
});

/* ───── مودال‌ها ───── */
App.openModal=el=>{el.classList.add('open');document.body.classList.add('noscroll')};
App.closeModals=()=>{const any=$$('.overlay.open');any.forEach(o=>o.classList.remove('open'));document.body.classList.remove('noscroll');closeDp();if(any.length)document.dispatchEvent(new Event('modalclose'))};
document.addEventListener('click',e=>{
 const o=e.target.closest('[data-open]');
 if(o){e.preventDefault();const m=document.getElementById(o.dataset.open);if(m){App.openModal(m);m.dispatchEvent(new CustomEvent('opened',{detail:o}));const f=$('input[type=text],input:not([type]),input[type=email]',m);f&&setTimeout(()=>f.focus(),30)}}
 if(e.target.closest('[data-close]'))App.closeModals();
 else if(e.target.classList&&e.target.classList.contains('overlay'))App.closeModals();
});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if($('.dp'))closeDp();else App.closeModals()}});

/* ───── اعلان کوتاه ───── */
App.toast=(msg,kind)=>{const t=document.createElement('div');t.className='toast '+(kind||'');t.textContent=msg;$('#toasts').appendChild(t);setTimeout(()=>t.remove(),3500)};

/* ───── تأیید و فرم‌های AJAX ───── */
document.addEventListener('submit',async e=>{
 const f=e.target;
 if(f.dataset.confirm&&!confirm(f.dataset.confirm)){e.preventDefault();return}
 if(!f.hasAttribute('data-ajax'))return;
 e.preventDefault();
 const btn=e.submitter||$('[type=submit],button:not([type])',f);
 const fd=new FormData(f);if(e.submitter&&e.submitter.name)fd.set(e.submitter.name,e.submitter.value);
 f.classList.add('busy');
 try{
  const r=await fetch(f.action,{method:'POST',body:fd,headers:{'X-Requested-With':'fetch','X-CSRF-Token':CSRF}});
  const j=await r.json().catch(()=>({ok:false,error:'پاسخ نامعتبر از سرور'}));
  if(!r.ok||j.ok===false){App.toast(j.error||'خطا در انجام عملیات','error');return}
  const a=f.dataset.after||'';
  if(a==='reload')location.reload();
  else if(a.startsWith('modal')&&App.afterModal)App.afterModal(j);
  if(f.hasAttribute('data-reset'))f.reset();
 }catch(err){App.toast('ارتباط با سرور برقرار نشد','error')}
 finally{f.classList.remove('busy')}
});

/* ───── تقویم شمسی برای فیلدهای تاریخ ───── */
let dp=null,dpInput=null,dpView=null;
function closeDp(){if(dp){dp.remove();dp=null;dpInput=null}}
function readInput(inp){const p=toEn(inp.value).split(/[\/\-.]/).map(Number);return p.length===3&&p.every(Number.isFinite)&&p[0]>1300&&p[0]<1700&&p[1]>=1&&p[1]<=12&&p[2]>=1&&p[2]<=31?p:null}
function renderDp(){
 const [y,m]=dpView,sel=readInput(dpInput),td=todayJ();
 const first=j2g(y,m,1),lead=(new Date(first[0],first[1]-1,first[2]).getDay()+1)%7,n=jDays(y,m);
 let h=`<div class="dp-head"><button type="button" class="dp-nav" data-dp="next" aria-label="ماه بعد">›</button><span>${MONTHS[m-1]} ${toFa(y)}</span><button type="button" class="dp-nav" data-dp="prev" aria-label="ماه قبل">‹</button></div><div class="dp-grid">`;
 WD.forEach(w=>h+=`<span class="dp-w">${w}</span>`);
 for(let i=0;i<lead;i++)h+='<span></span>';
 for(let d=1;d<=n;d++){const isSel=sel&&sel[0]===y&&sel[1]===m&&sel[2]===d,isT=td[0]===y&&td[1]===m&&td[2]===d;
  h+=`<button type="button" class="dp-d${isSel?' sel':''}${isT?' today':''}" data-day="${d}">${toFa(d)}</button>`}
 h+=`</div><div class="dp-foot"><button type="button" class="link" data-dp="today">امروز</button><button type="button" class="link" data-dp="clear">پاک کردن</button></div>`;
 dp.innerHTML=h;
}
function openDp(inp){
 closeDp();dpInput=inp;const s=readInput(inp),t=todayJ();dpView=s?[s[0],s[1]]:[t[0],t[1]];
 dp=document.createElement('div');dp.className='dp';document.body.appendChild(dp);renderDp();
 const r=inp.getBoundingClientRect(),h=dp.offsetHeight;let top=r.bottom+6;if(top+h>innerHeight-8)top=Math.max(8,r.top-h-6);
 dp.style.top=top+'px';dp.style.left=Math.min(Math.max(8,r.left),innerWidth-dp.offsetWidth-8)+'px';
}
function setDate(y,m,d){dpInput.value=toFa(`${y}/${String(m).padStart(2,'0')}/${String(d).padStart(2,'0')}`);dpInput.dispatchEvent(new Event('change',{bubbles:true}));closeDp()}
document.addEventListener('focusin',e=>{if(e.target.classList&&e.target.classList.contains('jdate')&&dpInput!==e.target)openDp(e.target)});
document.addEventListener('click',e=>{
 const inp=e.target.closest&&e.target.closest('.jdate');if(inp){if(dpInput!==inp)openDp(inp);return}
 if(!dp)return;
 const b=e.target.closest('[data-dp],[data-day]');
 if(b&&dp.contains(b)){
  if(b.dataset.day)setDate(dpView[0],dpView[1],+b.dataset.day);
  else if(b.dataset.dp==='today'){const t=todayJ();setDate(...t)}
  else if(b.dataset.dp==='clear'){dpInput.value='';closeDp()}
  else{let[y,m]=dpView;m+=b.dataset.dp==='next'?1:-1;if(m>12){m=1;y++}if(m<1){m=12;y--}dpView=[y,m];renderDp()}
  return}
 if(!dp.contains(e.target))closeDp();
});
window.addEventListener('resize',closeDp);
document.addEventListener('input',e=>{if(e.target.classList&&e.target.classList.contains('jdate'))e.target.value=toFa(toEn(e.target.value).replace(/[^\d\/\-.]/g,''))});
})();
