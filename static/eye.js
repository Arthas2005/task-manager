/* چشم ASCII زنده — فقط روی <pre data-ascii-eye="lg|md|sm"> کار می‌کند و به منطق برنامه ربطی ندارد. */
(function(){
'use strict';
const pres=document.querySelectorAll('pre[data-ascii-eye]');
if(!pres.length)return;
const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
const isSmall=()=>innerWidth<=860||matchMedia('(pointer: coarse)').matches;
const GRID={lg:[[57,23],[41,17]],md:[[43,17],[33,13]],sm:[[29,11],[25,9]]}; // [دسکتاپ, موبایل]
const mouse={x:innerWidth/2,y:innerHeight/2,t:0,lx:innerWidth/2,ly:innerHeight/2,lt:0,speed:0,touch:false};
addEventListener('pointermove',e=>{
  const n=performance.now(),dt=Math.max(1,n-mouse.lt);
  mouse.speed=Math.hypot(e.clientX-mouse.lx,e.clientY-mouse.ly)/dt*1000;
  mouse.x=mouse.lx=e.clientX;mouse.y=mouse.ly=e.clientY;mouse.t=mouse.lt=n;mouse.touch=e.pointerType==='touch';
},{passive:true});

function rng(seed){return()=>{seed|=0;seed=seed+0x6D2B79F5|0;let t=Math.imul(seed^seed>>>15,1|seed);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function hash(a,b){let h=(a*374761393+b*668265263)|0;h=(h^(h>>>13))*1274126177|0;return((h^(h>>>16))>>>0)/4294967296}
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const GL='01#/\\|%';

class Eye{
  constructor(pre){
    this.pre=pre;const g=GRID[pre.dataset.asciiEye]||GRID.md;this.mobile=isSmall();
    [this.W,this.H]=g[this.mobile?1:0];
    const n=performance.now();
    this.o=1;this.base=1;this.look={x:0,y:0};this.aim={x:0,y:0};this.dil=1;this.mode='watch';
    this.nextBlink=n+2000+Math.random()*3000;this.blinkStart=-1;
    this.nextGlitch=n+4000+Math.random()*6000;this.glitchUntil=0;this.twitch=0;
    this.focus=null;this.focusUntil=0;this.near=false;this.visible=true;this.last=0;
    this.sacc={x:0,y:0,next:0};this.lastHtml='';
    this.makeVeins();this.draw(n);
  }
  makeVeins(){
    const W=this.W,H=this.H,cx=(W-1)/2,cy=(H-1)/2,A=(W-3)/2,Bm=(H-1)*0.8,r=rng(W*131+H);
    this.veins=new Set();
    for(const side of[-1,1])for(let k=0;k<6;k++){
      const u0=side*A*0.96,v0=(r()-.5)*Bm*.5,u1=side*A*(.3+r()*.2),v1=(r()-.5)*Bm*1.1,ph=r()*6;
      for(let s=0;s<=1;s+=1/30){
        const u=u0+(u1-u0)*s,v=v0+(v1-v0)*s+Math.sin(s*Math.PI*3+ph)*2.2*(1-s);
        this.veins.add(Math.round(cy+v/2)*W+Math.round(cx+u));
      }
    }
  }
  setMode(m){this.mode=m;this.base=m==='closed'?0.05:1;this.glitchUntil=performance.now()+90}
  setFocus(el){this.focus=el;this.focusUntil=performance.now()+2600}
  glitch(ms){this.glitchUntil=performance.now()+(ms||220)}
  update(now,dt){
    const r=this.pre.getBoundingClientRect(),ecx=r.left+r.width/2,ecy=r.top+r.height/2;
    const idle=!mouse.t||now-mouse.t>(this.mobile?3500:5000);
    let tx,ty;
    if(this.focus&&now<this.focusUntil&&this.mode==='watch'){
      const f=this.focus.getBoundingClientRect();
      tx=clamp((f.left+f.width/2-ecx)/(innerWidth*.3),-1,1);ty=clamp((f.top+f.height/2-ecy)/(innerHeight*.3),-1,1);
    }else if(idle){
      if(now>this.sacc.next){this.sacc.x=(Math.random()-.5)*.7;this.sacc.y=(Math.random()-.5)*.4;this.sacc.next=now+1400+Math.random()*2600}
      tx=.5*Math.sin(now/2300)+this.sacc.x;ty=.25*Math.sin(now/1900+1)+this.sacc.y;
    }else{
      const dx=(mouse.x-ecx)/(innerWidth*.38),dy=(mouse.y-ecy)/(innerHeight*.38);
      tx=Math.sign(dx)*Math.pow(Math.min(1,Math.abs(dx)),.8);ty=Math.sign(dy)*Math.pow(Math.min(1,Math.abs(dy)),.8);
    }
    // دو مرحله هموارسازی → حرکت سینمایی و کمی تأخیردار (حرکت ناگهانی موس با تأخیر دنبال می‌شود)
    const k1=1-Math.exp(-dt*(mouse.speed>1400?5:9)),k2=1-Math.exp(-dt*3.4);
    this.aim.x+=(tx-this.aim.x)*k1;this.aim.y+=(ty-this.aim.y)*k1;
    this.look.x+=(this.aim.x-this.look.x)*k2;this.look.y+=(this.aim.y-this.look.y)*k2;
    // واکنش به نزدیک شدن موس: مردمک جمع می‌شود
    const dist=Math.hypot(mouse.x-ecx,mouse.y-ecy);
    this.near=!idle&&this.mode==='watch'&&dist<Math.max(r.width*.7,150);
    const dt2=this.near?.55:(idle?1+.08*Math.sin(now/700):1);
    this.dil+=(dt2-this.dil)*(1-Math.exp(-dt*8));
    this.pre.classList.toggle('hot',this.near);
    // باز/بسته شدن و پلک زدن
    this.o+=(this.base-this.o)*(1-Math.exp(-dt*(this.base<this.o?16:9)));
    if(this.blinkStart<0&&this.mode==='watch'&&now>this.nextBlink)this.blinkStart=now;
    if(this.blinkStart>=0&&now-this.blinkStart>230){this.blinkStart=-1;this.nextBlink=now+(Math.random()<.2?260:2500+Math.random()*5000)}
    // گلیچ و فلیکر محدود
    if(now>this.nextGlitch){this.glitch(120+Math.random()*140);this.nextGlitch=now+5000+Math.random()*9000}
    this.twitch=Math.max(0,this.twitch-dt*4);
    if(Math.random()<.004)this.pre.style.opacity=(.72+Math.random()*.2).toFixed(2);else if(this.pre.style.opacity&&Math.random()<.3)this.pre.style.opacity='';
  }
  draw(now){
    const W=this.W,H=this.H,cx=(W-1)/2,cy=(H-1)/2,A=(W-3)/2,Bmax=(H-1)*.8;
    let o=this.o;if(this.blinkStart>=0){const p=Math.min(1,(now-this.blinkStart)/230);o*=Math.pow(Math.abs(2*p-1),.8)}
    const B=Bmax*o,R=Bmax*.62,pr=R*.4*this.dil;
    const pu=this.look.x*A*.4+(this.near?(Math.random()-.5)*.7:0),pv=this.look.y*Bmax*.45*Math.max(o,.3);
    const lid=u=>{const k=1-(u/A)*(u/A);return k<=0?0:B*Math.pow(k,.85)};
    const tb=Math.floor(now/900),rows=[];
    for(let r=0;r<H;r++){
      const v=(r-cy)*2,av=Math.abs(v),ch=new Array(W),cl=new Array(W);
      for(let c=0;c<W;c++){
        const u=c-cx;let s=' ',k='';
        if(Math.abs(u)<=A){
          const l1=lid(u-.5),l2=lid(u+.5),lo=Math.min(l1,l2),hi=Math.max(l1,l2);
          if(av>=lo-1&&av<hi+1){ // لبهٔ پلک
            k='e';s=Math.abs(u)>A*.88?'#':(hi-lo>1.6?((u<0)===(v<0)?'/':'\\'):'=');
          }else if(av<lo-1){
            const dx=u-pu,dy=v-pv,d=Math.hypot(dx,dy);
            if(d<R){
              if(d<pr){s=' ';if(pr>2&&Math.hypot(dx+pr*.45,dy+pr*.55)<1.4){s='*';k='w'}}
              else{
                const ring=d/R,ray=.5+.5*Math.sin(Math.atan2(dy,dx)*13+now*.0008+ring*6);
                if(ring>.86){s=ray>.5?'@':'%';k='i3'}else if(ring>.55){s=ray>.5?'O':'o';k='i2'}else{s=ray>.5?'@':'0';k='i1'}
              }
            }else if(this.veins.has(r*W+c)){s='~*%/'[Math.floor(hash(c,r)*4)];k='vn'}
            else{
              const h=hash(c+tb*7,r),edge=lo-1-av<5;
              if(edge){s=h<.5?':':'.';k='sc2'}else if(h<.18){s='.';k='sc'}
            }
          }
        }
        ch[c]=s;cl[c]=k;
      }
      rows.push({ch,cl});
    }
    if(o<.25){const rr=Math.round(cy)+1;if(rows[rr])for(let c=2;c<W-2;c+=4){if(Math.abs(c-cx)<A*.8){rows[rr].ch[c]='|';rows[rr].cl[c]='e'}}} // مژه‌ها
    const gl=now<this.glitchUntil;this.pre.classList.toggle('gl',gl);
    if(gl||this.twitch>.05){
      const n=gl?3:1;
      for(let i=0;i<n;i++){const row=rows[(Math.random()*H)|0],s=((Math.random()*3)|0)+1;row.ch=row.ch.slice(s).concat(row.ch.slice(0,s));row.cl=row.cl.slice(s).concat(row.cl.slice(0,s))}
      for(let i=0;i<(gl?10:3);i++){const row=rows[(Math.random()*H)|0],c=(Math.random()*W)|0;row.ch[c]=GL[(Math.random()*GL.length)|0];row.cl[c]='g'}
    }
    let html='';
    for(const{ch,cl}of rows){
      let pk=null,buf='';
      for(let c=0;c<W;c++){
        if(cl[c]!==pk){if(buf)html+=pk?`<i class="${pk}">${buf}</i>`:buf;pk=cl[c];buf=''}
        buf+=ch[c];
      }
      if(buf)html+=pk?`<i class="${pk}">${buf}</i>`:buf;
      html+='\n';
    }
    if(html!==this.lastHtml){this.pre.innerHTML=html;this.lastHtml=html}
  }
}

const eyes=[...pres].map(p=>new Eye(p));
window.AsciiEyes=eyes;
if(reduce)return; // حرکت کاهش‌یافته: چشم ثابت (باز) نمایش داده می‌شود

if('IntersectionObserver'in window){
  const io=new IntersectionObserver(es=>es.forEach(e=>{const ey=eyes.find(x=>x.pre===e.target);if(ey)ey.visible=e.isIntersecting}));
  eyes.forEach(e=>io.observe(e.pre));
}
let prev=performance.now();
(function frame(now){
  requestAnimationFrame(frame);
  prev=now;
  if(document.hidden)return;
  for(const e of eyes){
    if(!e.visible)continue;
    const gap=e.mobile?1000/14:1000/30;
    if(now-e.last<gap)continue;
    const dt=Math.min(.12,(now-e.last)/1000||.033);e.last=now;
    e.update(now,dt);e.draw(now);
  }
})(prev);

/* تعامل با فرم‌ها: رمز عبور → چشم بسته؛ تایپ در فیلدهای دیگر → نگاه به سمت فیلد */
document.addEventListener('focusin',e=>{
  const t=e.target;if(!(t instanceof HTMLInputElement))return;
  if(t.type==='password')eyes.forEach(x=>x.setMode('closed'));
  else if(['text','email','search'].includes(t.type))eyes.forEach(x=>x.setFocus(t));
});
document.addEventListener('focusout',e=>{if(e.target instanceof HTMLInputElement&&e.target.type==='password')eyes.forEach(x=>x.setMode('watch'))});
document.addEventListener('keydown',e=>{
  const t=e.target;if(!(t instanceof HTMLInputElement))return;
  if(t.type==='password')eyes.forEach(x=>x.twitch=1);
  else if(['text','email','search'].includes(t.type))eyes.forEach(x=>x.setFocus(t));
});
if(document.querySelector('.flash.error'))setTimeout(()=>eyes.forEach(x=>x.glitch(420)),350);
})();
