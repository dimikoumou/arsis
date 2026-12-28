/* The demo: an original song, and the pads the app really found in it. */
let D=__DEMO__;const C={Intro:'166,118,255',Groove:'32,196,168',Break:'168,170,190',Build:'255,132,40',Drop:'255,48,62',Outro:'72,116,255'},LV={Intro:.4,Groove:.6,Break:.28,Build:.75,Drop:1,Outro:.35};
const $=i=>document.getElementById(i),still=matchMedia('(prefers-reduced-motion:reduce)').matches,root=document.documentElement.style,mm=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
const HEAT=[[36,92,255],[128,72,255],[226,48,176],[255,52,64],[255,138,28]],heat=x=>{x=Math.max(0,Math.min(1,x))*4;const i=Math.min(3,Math.floor(x));return HEAT[i].map((a,k)=>Math.round(a+(HEAT[i+1][k]-a)*(x-i))).join()};
let ctx=null,buf=null,src=null,t0=0,pos=0,on=false,turn=0,rpm=0,lvl=.55,goal=.55,held=null,loading=null;
const at=t=>D.sections.find(s=>t<s.end)||D.sections.at(-1),now=()=>on?Math.min(D.duration,ctx.currentTime-t0):pos;
/* sound: decoded once, so a pad answers at once */
async function ready(){if(buf)return;loading??=(async()=>{ctx??=new(window.AudioContext||webkitAudioContext)();const r=await fetch('__AUDIO__'),x=await ctx.decodeAudioData(await r.arrayBuffer());buf??=x})();return loading}
async function start(t){const was=D;pos=t;try{hint('Loading the song');await ready();await ctx.resume();if(D!==was)return}catch(e){loading=null;return hint('The song couldn’t load. Reload the page to try again.')}stopSrc();src=ctx.createBufferSource();src.buffer=buf;const g=ctx.createGain();g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(.9,ctx.currentTime+.006);src.connect(g).connect(ctx.destination);src.start(0,t);t0=ctx.currentTime-t;on=true;src.onended=()=>{if(on&&now()>=D.duration-.2){on=false;pos=0;icon()}};icon();hint()}
function stopSrc(){if(src){src.onended=null;try{src.stop()}catch{}src=null}}
function pause(){pos=now();stopSrc();on=false;icon()}
const hint=t=>$('hint').textContent=t||(matchMedia('(pointer:coarse)').matches?'Tap a pad, or spin the record.':'Press a pad, then use the keys 1 to 8. Drag the record to scrub.');
const icon=()=>{$('go').innerHTML=on?'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5h3.5v13H3zM9.5 1.5H13v13H9.5z" fill="currentColor"/></svg>':'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5v13l11-6.5z" fill="currentColor"/></svg>';$('go').setAttribute('aria-label',on?'Pause the demo song':'Play the demo song')};
$('go').onclick=()=>on?pause():start(pos);
let by={};function fillPads(){by={};D.cues.forEach(c=>by[c.pad]=c);
$('pads').innerHTML=[...Array(8).keys()].map(i=>{const c=by[i];return c?`<button class="pad" data-i="${i}" style="--c:${C[c.label]}"><b>${i+1}</b><span>${c.name.replace(/[<&]/g,'')}</span><small>${mm(c.t)}</small></button>`:`<div class="pad off"><b>${i+1}</b><span>Yours</span></div>`}).join('')}fillPads();
function hit(i){const e=document.querySelector(`.pad[data-i="${i}"]`);if(!e)return;e.classList.add('hit');setTimeout(()=>e.classList.remove('hit'),160);start(by[i].t)}
$('pads').onpointerdown=e=>{const b=e.target.closest('button');if(b)hit(+b.dataset.i)};$('pads').onclick=e=>{const b=e.target.closest('button');if(b&&e.detail===0)hit(+b.dataset.i)};
addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey||e.repeat)return;if(buf&&e.key>='1'&&e.key<='8'&&scrollY<innerHeight)hit(e.key-1)});
/* the record */
function rings(){const c=$('rings'),r=Math.min(2,devicePixelRatio||1),w=c.width=c.height=c.clientWidth*r,g=c.getContext('2d'),m=w/2,R=m*.985,I=m*.38;g.fillStyle='#0d070b';g.beginPath();g.arc(m,m,m,0,7);g.fill();
 for(let x=R;x>I;x-=2.6*r){const u=(R-x)/(R-I),s=at(u*D.duration),k=Math.floor(u*(D.amp.length-1)),a=D.amp[k]/255,l=D.low[k]/255;g.strokeStyle=`rgba(${C[s.label]},${(s.label==='Drop'?.26:.08)+.34*a*l})`;g.lineWidth=1.1*r;g.beginPath();g.arc(m,m,x,0,7);g.stroke()}
 g.strokeStyle='#0d070b';g.lineWidth=5*r;D.sections.slice(1).forEach(s=>{g.beginPath();g.arc(m,m,R-(R-I)*s.start/D.duration,0,7);g.stroke()})}
let base;function wave(){const c=$('wave'),r=Math.min(2,devicePixelRatio||1),w=c.width=c.clientWidth*r,h=c.height=c.clientHeight*r;base=document.createElement('canvas');base.width=w;base.height=h;const g=base.getContext('2d'),mid=h*.66;
 for(let x=0;x<w;x+=3*r){const u=x/w,a=D.amp[Math.floor(u*D.amp.length)]/255,H=Math.max(2*r,Math.pow(a,1.4)*(mid-20*r)),col=C[at(u*D.duration).label];g.fillStyle=`rgba(${col},.9)`;g.fillRect(x,mid-H,2*r,H);g.fillStyle=`rgba(${col},.28)`;g.fillRect(x,mid+2*r,2*r,H*.4)}
 g.font=`800 ${14*r}px Archivo`;g.textBaseline='top';D.cues.forEach(q=>{const x=q.t/D.duration*w;g.fillStyle='#fff6ee';g.fillRect(x,0,1.5*r,mid);g.fillText(q.pad+1,x+6*r,0)});paint()}
function paint(){const c=$('wave'),g=c.getContext('2d'),x=now()/D.duration*c.width;g.clearRect(0,0,c.width,c.height);g.globalAlpha=.5;g.drawImage(base,0,0);g.globalAlpha=1;g.save();g.beginPath();g.rect(0,0,x,c.height);g.clip();g.drawImage(base,0,0);g.restore();g.fillStyle='#fff';g.fillRect(x-1,0,2*(devicePixelRatio||1),c.height)}
$('wave').onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1,ArrowUp:4,ArrowDown:-4}[e.key];if(!d)return;e.preventDefault();start(Math.max(0,Math.min(D.duration-1,now()+d*4*60/D.bpm)))};
setInterval(()=>{const w=$('wave'),t=now();w.setAttribute('aria-valuenow',Math.round(t));w.setAttribute('aria-valuetext',mm(t)+', '+at(t).label)},1000);
if(navigator.share&&matchMedia('(pointer:coarse)').matches){$('send').hidden=false;$('own').classList.remove('main');$('own').parentNode.prepend($('send'));$('send').onclick=()=>navigator.share({title:document.title,url:location.href}).catch(()=>{})}
$('wave').onpointerdown=e=>start(e.offsetX/$('wave').clientWidth*D.duration);
const disc=$('disc'),ang=e=>{const b=disc.getBoundingClientRect();return Math.atan2(e.clientY-b.top-b.height/2,e.clientX-b.left-b.width/2)*180/Math.PI};
disc.onpointerdown=e=>{if(e.button)return;held={a:ang(e),was:on,moved:0};if(on)pause();disc.setPointerCapture(e.pointerId);disc.classList.add('held')};
disc.onpointermove=e=>{if(!held)return;let a=ang(e),d=a-held.a;if(d>180)d-=360;if(d<-180)d+=360;held.a=a;held.moved+=Math.abs(d);turn+=d;pos=Math.max(0,Math.min(D.duration-.1,pos+d/200))};
disc.onpointerup=disc.onpointercancel=()=>{if(!held)return;const h=held;held=null;disc.classList.remove('held');if(h.moved<2)h.was?0:start(pos);else if(h.was)start(pos)};
let last=0,shown='';(function loop(n){requestAnimationFrame(loop);const dt=Math.min(.1,((n||0)-last)/1000);last=n||0;if(scrollY>innerHeight*1.4)return;rpm+=((on?200:0)-rpm)*Math.min(1,dt*(on?3:2));if(!still&&!held)turn+=rpm*dt;$('spin').style.transform=`rotate(${turn%360}deg)`;
 const s=at(now()),k=s.label+s.start;if((on||held)&&k!==shown){shown=k;goal=LV[s.label];const x=.22+.62*LV[s.label];root.setProperty('--a',heat(x));root.setProperty('--b',heat(Math.max(.05,x-.28)))}
 lvl+=((on?goal:.5)-lvl)*(still?1:.06);root.setProperty('--lvl',lvl.toFixed(3));if(on&&!still)root.setProperty('--beat',Math.max(0,1-(now()*D.bpm/60%1)*2.2).toFixed(2));else root.setProperty('--beat',0);if(base&&(on||held))paint()})();
const size=()=>{rings();wave()};addEventListener('resize',size);document.fonts.ready.then(size);size();icon();hint();

for(const f of document.querySelectorAll('.join'))f.onsubmit=async e=>{e.preventDefault();const s=f.querySelector('[role=status]'),b=f.querySelector('button');b.disabled=true;s.textContent='Sending…';
 try{const r=await fetch('/',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(new FormData(f))});if(!r.ok)throw 0;
  f.querySelector('.two').hidden=true;b.hidden=true;s.textContent='You’re on the list. We’ll write once, when it’s ready.'}
 catch{b.disabled=false;s.textContent='That didn’t go through. Try again in a moment.'}};
