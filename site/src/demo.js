/* The demos: three original songs, and the pads the app really found in them. */
const SONGS=__DEMO__,got={};let D=SONGS[0],B=null;const RATE=150,C={Intro:[170,114,255],Groove:[16,177,150],Break:[150,150,160],Build:[224,100,27],Drop:[230,40,40],Outro:[70,100,235]},rgb=l=>`rgb(${C[l]||C.Break})`,LV={Intro:.4,Groove:.6,Break:.28,Build:.75,Drop:1,Outro:.35};
const $=i=>document.getElementById(i),still=matchMedia('(prefers-reduced-motion:reduce)').matches,mm=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
let ctx=null,buf=null,src=null,t0=0,pos=0,on=false,turn=0,rpm=0,lvl=.55,goal=.55,held=null;
const at=t=>D.sections.find(s=>t<s.end)||D.sections.at(-1),now=()=>on?Math.min(D.duration,ctx.currentTime-t0):pos;
/* sound: decoded once, so a pad answers at once */
async function ready(){if(buf)return;const d=D,k=d.file;if(!k)return;ctx??=new(window.AudioContext||webkitAudioContext)();got[k]??=fetch(k+'.mp3').then(r=>{if(!r.ok)throw Error(r.status);return r.arrayBuffer()}).then(b=>ctx.decodeAudioData(b)).catch(e=>{delete got[k];throw e});const x=await got[k];if(D===d)buf=x}
/* fetched at the first sign of a visitor, so the first pad plays at once too */
for(const k of['pointermove','pointerdown','touchstart','keydown','scroll'])addEventListener(k,()=>ready().catch(()=>{}),{once:true,passive:true});
/* Browsers only let a page make sound if it asks during the click itself, not after the song has loaded. On a phone the
   finger coming up counts, not going down, so it asks on both. */
const unlock=()=>{ctx??=new(window.AudioContext||webkitAudioContext)();if(ctx.state!=='running')ctx.resume().catch(()=>{})};
for(const k of['pointerdown','pointerup','touchend','click','keydown'])addEventListener(k,unlock,{capture:true,passive:true});
try{navigator.audioSession.type='playback'}catch{}                       // iPhone: also with the ringer switched off
const awake=()=>new Promise(r=>{if(ctx.state==='running')return r();const f=()=>{if(ctx.state==='running'){ctx.removeEventListener('statechange',f);r()}};ctx.addEventListener('statechange',f)});
let turnNo=0,waiting=false;async function start(t){const was=D,me=++turnNo;pos=t;waiting=true;icon();unlock();try{if(!buf)hint('Loading the song');await ready();if(ctx.state!=='running'){const h=setTimeout(()=>me===turnNo&&hint('Click once more for sound'),700);await awake();clearTimeout(h)}if(D!==was||me!==turnNo)return}catch(e){if(D!==was||me!==turnNo)return;waiting=false;icon();return hint('The song couldn’t load. Reload the page to try again.')}stopSrc();src=ctx.createBufferSource();src.buffer=buf;const g=ctx.createGain();g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(.9,ctx.currentTime+.006);src.connect(g).connect(ctx.destination);src.start(0,t);t0=ctx.currentTime-t;on=true;waiting=false;src.onended=()=>{if(on&&now()>=D.duration-.2){on=false;pos=0;icon();paint()}};icon();hint()}
function stopSrc(){if(src){src.onended=null;try{src.stop()}catch{}src=null}}
function pause(){turnNo++;waiting=false;pos=now();stopSrc();on=false;icon();hint()}
const hint=t=>$('hint').textContent=t||(matchMedia('(pointer:coarse)').matches?'Tap a pad, or spin the record.':'Click a pad or drag the record');
const icon=()=>{$('go').innerHTML=on||waiting?'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5h3.5v13H3zM9.5 1.5H13v13H9.5z" fill="currentColor"/></svg>':'<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 1.5v13l11-6.5z" fill="currentColor"/></svg>';$('go').setAttribute('aria-label',on||waiting?'Pause the demo song':'Play the demo song')};
$('go').onclick=()=>on||waiting?pause():start(pos);
let nowPad=-1,by={};function fillPads(){nowPad=-1;by={};D.cues.forEach(c=>by[c.pad]=c);$('pads').innerHTML=[...Array(8).keys()].map(i=>{const c=by[i];return c?`<button class="pad" data-i="${i}" style="--c:${rgb(c.label)};--t:${/Drop|Outro/.test(c.label)?'#fff':'#0a0a0a'}"><b>${i+1}</b><span>${c.name.replace(/[<&]/g,'')}</span></button>`:`<div class="pad off"><b>${i+1}</b><span>Free</span></div>`}).join('')}fillPads();
function hit(i){const e=document.querySelector(`.pad[data-i="${i}"]`);if(!e)return;e.classList.add('hit');setTimeout(()=>e.classList.remove('hit'),160);start(by[i].t)}
$('pads').onpointerdown=e=>{const b=e.target.closest('button');if(b)hit(+b.dataset.i)};$('pads').onclick=e=>{const b=e.target.closest('button');if(b&&e.detail===0)hit(+b.dataset.i)};
addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey||e.repeat)return;if((buf||D.file)&&e.key>='1'&&e.key<='8'&&scrollY<innerHeight)hit(e.key-1)});
/* lows, mids and highs, 150 values a second, from the song itself */
async function bands(y){const R=22050,o=new OfflineAudioContext(3,y.length,R),b=o.createBuffer(1,y.length,R);b.getChannelData(0).set(y);const s=o.createBufferSource();s.buffer=b;const m=o.createChannelMerger(3),f=(t,q)=>{const x=o.createBiquadFilter();x.type=t;x.frequency.value=q;return x},chain=(k,...F)=>{let n=s;for(const x of F){n.connect(x);n=x}n.connect(m,0,k)};chain(0,f('lowpass',160),f('lowpass',160));chain(1,f('highpass',180),f('lowpass',2600));chain(2,f('highpass',3200),f('highpass',3200));m.connect(o.destination);s.start();const r=await o.startRendering(),n=Math.floor(y.length/R*RATE),out=new Uint8Array(n*3);
 [1,.72,.5].forEach((g,k)=>{const d=r.getChannelData(k),v=new Float32Array(n);for(let i=0;i<n;i++){let p=0;for(let j=Math.floor(i*R/RATE),e=Math.floor((i+1)*R/RATE);j<e;j++)p=Math.max(p,Math.abs(d[j]));v[i]=p}const top=[...v].sort((a,b)=>a-b)[Math.floor(n*.985)]||1;for(let i=0;i<n;i++)out[i*3+k]=Math.min(255,v[i]/top*255*g)});return out}
const BAND=[[29,91,227],[240,166,58],[255,255,255]];
/* how much of each band a stretch of the song has: the colour of its groove */
const hue=n=>{const N=B.length/3,a=[];for(let i=0;i<n;i++){const s=[0,0,0];for(let j=Math.floor(i/n*N),e=Math.floor((i+1)/n*N);j<e;j++)for(let k=0;k<3;k++)s[k]+=B[j*3+k];s[2]*=.35;const t=s[0]+s[1]+s[2]||1,w=s.map(v=>Math.pow(v/t,2.2)),q=w[0]+w[1]+w[2]||1;a.push([0,1,2].map(x=>BAND.reduce((v,c,k)=>v+c[x]*w[k]/q,0)))}return a};
/* the waveform, lows blue, mids orange, highs white, with a flag for every pad */
let base,lit;function wave(){const c=$('wave'),r=Math.min(2,devicePixelRatio||1),w=c.width=Math.round(c.clientWidth*r),h=c.height=Math.round(c.clientHeight*r);[base,lit]=[0,1].map(q=>{const b=document.createElement('canvas');b.width=w;b.height=h;const g=b.getContext('2d'),mid=h*.47,H=h*.30;g.globalAlpha=q?1:.42;
 if(B){const n=B.length/3;for(let k=0;k<3;k++){g.fillStyle=`rgb(${BAND[k]})`;for(let x=0;x<w;x+=r){let v=0,m=0;for(let i=Math.floor(x/w*n),e=Math.max(i+1,Math.floor((x+r)/w*n));i<e;i++){v+=B[i*3+k];m++}const y=v/m/255*H*1.15;g.fillRect(x,mid-y,r,y*2)}}}
 g.globalAlpha=1;g.textBaseline='middle';
 /* the parts of the song by name, along the top */
 D.sections.forEach(s=>{const x=s.start/D.duration*w,e=s.end/D.duration*w-2*r;g.globalAlpha=q?1:.55;g.fillStyle=rgb(s.label);g.fillRect(x,0,e-x,16*r);g.globalAlpha=1;g.fillStyle=/Drop|Outro/.test(s.label)?'#fff':'#0a0a0a';g.font=`600 ${11*r}px Mona`;if(g.measureText(s.label).width+10*r<e-x)g.fillText(s.label,x+5*r,8.5*r)});g.font=`600 ${12*r}px Mona`;D.cues.forEach(p=>{const x=Math.min(w-20*r,p.t/D.duration*w);g.fillStyle=rgb(p.label);g.fillRect(x,16*r,1.5*r,h-34*r);g.fillRect(x,h-18*r,18*r,16*r);g.fillStyle=/Drop|Outro/.test(p.label)?'#fff':'#0a0a0a';g.fillText(p.pad+1,x+6*r,h-9.5*r)});return b});paint()}
function which(){const t=now();let k=-1,m=-1;if(on||t>.05)D.cues.forEach(c=>{if(c.t<=t+.03&&c.t>m){m=c.t;k=c.pad}});if(k===nowPad)return;nowPad=k;document.querySelectorAll('#pads .pad').forEach((e,i)=>e.classList.toggle('now',i===k))}
function paint(){which();const c=$('wave'),g=c.getContext('2d'),r=Math.min(2,devicePixelRatio||1),x=now()/D.duration*c.width;g.clearRect(0,0,c.width,c.height);g.drawImage(base,0,0);if(x>1){g.save();g.beginPath();g.rect(0,0,x,c.height);g.clip();g.clearRect(0,0,x,c.height);g.drawImage(lit,0,0);g.restore()}g.fillStyle='#fff';g.fillRect(x,0,1.5*r,c.height-18*r)}
$('wave').onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1,ArrowUp:4,ArrowDown:-4}[e.key];if(!d)return;e.preventDefault();start(Math.max(0,Math.min(D.duration-1,now()+d*4*60/D.bpm)))};
setInterval(()=>{const w=$('wave'),t=now();w.setAttribute('aria-valuenow',Math.round(t));w.setAttribute('aria-valuetext',mm(t)+', '+at(t).label)},1000);
if(navigator.share&&matchMedia('(pointer:coarse)').matches){$('send').hidden=false;$('own').classList.remove('main');$('own').parentNode.prepend($('send'));$('send').onclick=()=>navigator.share({title:document.title,url:location.href}).catch(()=>{})}
$('wave').onpointerdown=e=>start(e.offsetX/$('wave').clientWidth*D.duration);
/* the record: drag it to scrub */
const disc=$('deck'),V=(()=>{try{return Deck(disc,{font:'Mona'})}catch(e){console.warn(e);return null}})();if(!V)disc.hidden=true;
const place=()=>{const w=disc.clientWidth,h=disc.clientHeight,a=w/h,tall=matchMedia('(max-aspect-ratio:5/4)').matches;if(V){V.shift=tall?[0,.02]:[Math.min(.70,.43+Math.max(0,a-1.6)*.42+Math.max(0,1.6-a)*.5),.05];V.arm=tall?[.95,.10,-.95,1.28]:null;V.fov=tall?Math.max(.65,.95/a*.65):.65}};
const mid=()=>{const b=disc.getBoundingClientRect(),s=V?V.shift:[0,0];return[b.left+b.width/2+s[0]*b.height,b.top+b.height/2-s[1]*b.height,b.height*.62/(V?V.fov:.62)]},off=e=>{const[x,y]=mid();return[e.clientX-x,(e.clientY-y)/.62]};
const ang=e=>{const[x,y]=off(e);return Math.atan2(y,x)*180/Math.PI};
const cover=()=>{if(!V)return;if(B)V.paint(hue(512));V.song(D,$('songname').textContent,`${Math.round(D.bpm*10)/10} BPM`)};
disc.onpointerdown=e=>{if(e.button||Math.hypot(...off(e))>mid()[2]*.62)return;held={a:ang(e),was:on,moved:0};if(on)pause();disc.setPointerCapture(e.pointerId);disc.classList.add('held')};
disc.onpointermove=e=>{if(!held)return;let a=ang(e),d=a-held.a;if(d>180)d-=360;if(d<-180)d+=360;held.a=a;held.moved+=Math.abs(d);turn+=d;pos=Math.max(0,Math.min(D.duration-.1,pos+d/200))};
disc.onpointerup=disc.onpointercancel=()=>{if(!held)return;const h=held;held=null;disc.classList.remove('held');if(h.moved<2)h.was?0:start(pos);else if(h.was)start(pos)};
let last=0,shown='',born=0,still_=0,beat=0;(function loop(n=0){requestAnimationFrame(loop);const dt=Math.min(.1,(n-last)/1000);last=n;if(!born)born=n;if(document.hidden||scrollY>innerHeight)return;const age=still?9:(n-born)/1000,open=1-Math.pow(1-Math.min(1,age/1.8),3);
 rpm+=((on?200:0)-rpm)*Math.min(1,dt*(on?3:2));if(!still&&!held)turn+=rpm*dt;const s=at(now());goal=on||held?LV[s.label]:.42;const was=lvl;lvl+=(goal-lvl)*(still?1:.06);beat=on&&!still?Math.max(0,1-(now()*D.bpm/60%1)*2.2):0;
 if(base&&(on||held))paint();const busy=on||held||age<1.9||rpm>.4||Math.abs(lvl-was)>.0005;if(busy)still_=0;else if(still_++)return;                     // the last frame is the sharpest
 V&&(V.draw({turn:turn+18-(1-open)*70,pos:now()/D.duration,lvl,beat,acc:[1,.17,.07],fade:open,best:!busy}),on&&V.pace(dt))})();
const size=()=>{place();wave();still_=0};addEventListener('resize',size);addEventListener('visibilitychange',()=>still_=0);document.fonts.load('600 90px Mona').then(()=>{cover();size()});cover();size();icon();hint();

/* the three songs. One that plays goes on from the same pad in the next song: the drop stays the drop */
const looks=()=>{const d=D;if(d.b){B=d.b;return}fetch(d.file+'.bin').then(r=>r.arrayBuffer()).then(b=>{d.b=new Uint8Array(b);if(D===d){B=d.b;cover();size()}}).catch(()=>{})};
const mark=()=>{document.querySelectorAll('#pick button').forEach((b,i)=>b.setAttribute('aria-pressed',D===SONGS[i]));$('wave').setAttribute('aria-valuemax',Math.round(D.duration))};
function choose(i){if(busy||D===SONGS[i])return;which();const was=on||waiting,k=nowPad;pause();D=SONGS[i];buf=null;B=null;pos=0;turn=0;document.body.classList.remove('own');fillPads();$('songname').textContent=D.name;looks();cover();size();mark();hint();if(was)start((by[k]||by[3]).t);else ready().catch(()=>{})}
$('pick').onclick=e=>{const b=e.target.closest('button');if(b)choose(+b.dataset.s)};looks();mark();

for(const f of document.querySelectorAll('.join'))f.onsubmit=async e=>{e.preventDefault();const s=f.querySelector('[role=status]'),b=f.querySelector('button');b.disabled=true;s.textContent='Sending';
 try{const r=await fetch('/',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(new FormData(f))});if(!r.ok)throw 0;
  f.querySelector('.two').hidden=true;b.hidden=true;s.textContent=/Windows/.test(f.setup.value)?'Thanks. The app only runs on a Mac for now, so I’ll write to you if a Windows one comes. The free tracks on this page work on Windows.':f.dataset.gift?'Got it. I’ll email you the app.':'Got it. You’ll get the link as soon as it’s on sale.'}
 catch{b.disabled=false;s.textContent='That didn’t send. Try again in a moment.'}};
