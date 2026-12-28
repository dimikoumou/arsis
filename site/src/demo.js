/* The demo: an original song, and the pads the app really found in it. */
let D=__DEMO__;const C={Intro:'166,118,255',Groove:'32,196,168',Break:'168,170,190',Build:'255,132,40',Drop:'255,48,62',Outro:'72,116,255'},LV={Intro:.4,Groove:.6,Break:.28,Build:.75,Drop:1,Outro:.35};
const $=i=>document.getElementById(i),still=matchMedia('(prefers-reduced-motion:reduce)').matches,mm=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
let ctx=null,buf=null,src=null,t0=0,pos=0,on=false,turn=0,rpm=0,lvl=.55,goal=.55,held=null,loading=null;
const at=t=>D.sections.find(s=>t<s.end)||D.sections.at(-1),now=()=>on?Math.min(D.duration,ctx.currentTime-t0):pos;
/* sound: decoded once, so a pad answers at once */
async function ready(){if(buf)return;loading??=(async()=>{ctx??=new(window.AudioContext||webkitAudioContext)();const r=await fetch('__AUDIO__'),x=await ctx.decodeAudioData(await r.arrayBuffer());buf??=x})();return loading}
async function start(t){const was=D;pos=t;try{hint('Loading the song');await ready();await ctx.resume();if(D!==was)return}catch(e){loading=null;return hint('The song couldn’t load. Reload the page to try again.')}stopSrc();src=ctx.createBufferSource();src.buffer=buf;const g=ctx.createGain();g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(.9,ctx.currentTime+.006);src.connect(g).connect(ctx.destination);src.start(0,t);t0=ctx.currentTime-t;on=true;src.onended=()=>{if(on&&now()>=D.duration-.2){on=false;pos=0;icon()}};icon();hint()}
function stopSrc(){if(src){src.onended=null;try{src.stop()}catch{}src=null}}
function pause(){pos=now();stopSrc();on=false;icon()}
const hint=t=>$('hint').textContent=t||(matchMedia('(pointer:coarse)').matches?'Tap a pad, or spin the record.':'Press a pad, or drag the record.');
const icon=()=>{$('go').innerHTML=on?'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5h3.5v13H3zM9.5 1.5H13v13H9.5z" fill="currentColor"/></svg>':'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5v13l11-6.5z" fill="currentColor"/></svg>';$('go').setAttribute('aria-label',on?'Pause the demo song':'Play the demo song')};
$('go').onclick=()=>on?pause():start(pos);
let nowPad=-1,by={};function fillPads(){nowPad=-1;by={};D.cues.forEach(c=>by[c.pad]=c);$('pads').innerHTML=[...Array(8).keys()].map(i=>{const c=by[i];return c?`<button class="pad${c.label==='Drop'?' d':''}" data-i="${i}"><b>${i+1}</b><span>${c.name.replace(/[<&]/g,'')}</span></button>`:`<div class="pad off"><b>${i+1}</b><span>Yours</span></div>`}).join('')}fillPads();
function hit(i){const e=document.querySelector(`.pad[data-i="${i}"]`);if(!e)return;e.classList.add('hit');setTimeout(()=>e.classList.remove('hit'),160);start(by[i].t)}
$('pads').onpointerdown=e=>{const b=e.target.closest('button');if(b)hit(+b.dataset.i)};$('pads').onclick=e=>{const b=e.target.closest('button');if(b&&e.detail===0)hit(+b.dataset.i)};
addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey||e.repeat)return;if(buf&&e.key>='1'&&e.key<='8'&&scrollY<innerHeight)hit(e.key-1)});
/* the waveform: white is played, red is the drop */
let base,lit;function wave(){const c=$('wave'),r=Math.min(2,devicePixelRatio||1),w=c.width=c.clientWidth*r,h=c.height=c.clientHeight*r;[base,lit]=[0,1].map(k=>{const b=document.createElement('canvas');b.width=w;b.height=h;const g=b.getContext('2d'),mid=h*.62;
 for(let x=0;x<w;x+=4*r){const u=x/w,a=D.amp[Math.floor(u*D.amp.length)]/255,H=Math.max(1*r,Math.pow(a,1.5)*(mid-24*r)),d=at(u*D.duration).label==='Drop';g.fillStyle=d?`rgba(255,59,40,${k?1:.55})`:`rgba(255,255,255,${k?.95:.24})`;g.fillRect(x,mid-H/2,1.5*r,H)}
 g.font=`500 ${12*r}px Mona`;g.textBaseline='top';D.cues.forEach(q=>{g.fillStyle=k?'#fff':'rgba(255,255,255,.62)';g.fillText(q.pad+1,Math.max(8*r,q.t/D.duration*w),h-16*r)});return b});paint()}
function which(){const t=now();let k=-1,m=-1;if(on||t>.05)D.cues.forEach(c=>{if(c.t<=t+.03&&c.t>m){m=c.t;k=c.pad}});if(k===nowPad)return;nowPad=k;document.querySelectorAll('#pads .pad').forEach((e,i)=>e.classList.toggle('now',i===k))}
function paint(){which();const c=$('wave'),g=c.getContext('2d'),r=Math.min(2,devicePixelRatio||1),x=now()/D.duration*c.width;g.clearRect(0,0,c.width,c.height);g.drawImage(base,0,0);if(x>1){g.save();g.beginPath();g.rect(0,0,x,c.height);g.clip();g.clearRect(0,0,x,c.height);g.drawImage(lit,0,0);g.restore()}g.fillStyle='#fff';g.fillRect(x,8*r,1*r,c.height-28*r)}
$('wave').onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1,ArrowUp:4,ArrowDown:-4}[e.key];if(!d)return;e.preventDefault();start(Math.max(0,Math.min(D.duration-1,now()+d*4*60/D.bpm)))};
setInterval(()=>{const w=$('wave'),t=now();w.setAttribute('aria-valuenow',Math.round(t));w.setAttribute('aria-valuetext',mm(t)+', '+at(t).label)},1000);
if(navigator.share&&matchMedia('(pointer:coarse)').matches){$('send').hidden=false;$('own').classList.remove('main');$('own').parentNode.prepend($('send'));$('send').onclick=()=>navigator.share({title:document.title,url:location.href}).catch(()=>{})}
$('wave').onpointerdown=e=>start(e.offsetX/$('wave').clientWidth*D.duration);
/* the record: drag it to scrub */
const disc=$('deck'),V=(()=>{try{return Vinyl(disc,{font:'Mona'})}catch(e){console.warn(e);return null}})();if(!V)disc.hidden=true;
const place=()=>{const w=disc.clientWidth,h=disc.clientHeight,a=w/h,tall=matchMedia('(max-aspect-ratio:5/4)').matches;if(V){V.shift=tall?[0,.02]:[Math.min(.70,.43+Math.max(0,a-1.6)*.42+Math.max(0,1.6-a)*.5),.05];V.fov=tall?Math.max(.65,.95/a*.65):.65}};
const mid=()=>{const b=disc.getBoundingClientRect(),s=V?V.shift:[0,0];return[b.left+b.width/2+s[0]*b.height,b.top+b.height/2-s[1]*b.height,b.height*.62/(V?V.fov:.62)]},off=e=>{const[x,y]=mid();return[e.clientX-x,(e.clientY-y)/.62]};
const ang=e=>{const[x,y]=off(e);return Math.atan2(y,x)*180/Math.PI};
const cover=()=>{V&&V.song(D,$('songname').textContent,`${Math.round(D.bpm*10)/10} BPM`)};
disc.onpointerdown=e=>{if(e.button||Math.hypot(...off(e))>mid()[2]*.62)return;held={a:ang(e),was:on,moved:0};if(on)pause();disc.setPointerCapture(e.pointerId);disc.classList.add('held')};
disc.onpointermove=e=>{if(!held)return;let a=ang(e),d=a-held.a;if(d>180)d-=360;if(d<-180)d+=360;held.a=a;held.moved+=Math.abs(d);turn+=d;pos=Math.max(0,Math.min(D.duration-.1,pos+d/200))};
disc.onpointerup=disc.onpointercancel=()=>{if(!held)return;const h=held;held=null;disc.classList.remove('held');if(h.moved<2)h.was?0:start(pos);else if(h.was)start(pos)};
let last=0,shown='',born=0,still_=0,beat=0;(function loop(n=0){requestAnimationFrame(loop);const dt=Math.min(.1,(n-last)/1000);last=n;if(!born)born=n;if(document.hidden||scrollY>innerHeight)return;const age=still?9:(n-born)/1000,open=1-Math.pow(1-Math.min(1,age/1.8),3);
 rpm+=((on?200:0)-rpm)*Math.min(1,dt*(on?3:2));if(!still&&!held)turn+=rpm*dt;const s=at(now());goal=on||held?LV[s.label]:.42;const was=lvl;lvl+=(goal-lvl)*(still?1:.06);beat=on&&!still?Math.max(0,1-(now()*D.bpm/60%1)*2.2):0;
 if(base&&(on||held))paint();const busy=on||held||age<1.9||rpm>.4||Math.abs(lvl-was)>.0005;if(busy)still_=0;else if(still_++)return;                     // the last frame is the sharpest
 V&&(V.draw({turn:turn+18-(1-open)*70,pos:now()/D.duration,lvl,beat,acc:[1,.17,.07],fade:open,best:!busy}),on&&V.pace(dt))})();
const size=()=>{place();wave();still_=0};addEventListener('resize',size);addEventListener('visibilitychange',()=>still_=0);document.fonts.load('600 90px Mona').then(()=>{cover();size()});cover();size();icon();hint();

for(const f of document.querySelectorAll('.join'))f.onsubmit=async e=>{e.preventDefault();const s=f.querySelector('[role=status]'),b=f.querySelector('button');b.disabled=true;s.textContent='Sending…';
 try{const r=await fetch('/',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(new FormData(f))});if(!r.ok)throw 0;
  f.querySelector('.two').hidden=true;b.hidden=true;s.textContent='You’re on the list. We’ll write once, when it’s ready.'}
 catch{b.disabled=false;s.textContent='That didn’t go through. Try again in a moment.'}};
