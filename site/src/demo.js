/* The deck: three-band waveform and hot cues, in the colours the cues have in rekordbox. */
let D=__DEMO__;const C={Intro:[170,114,255],Groove:[16,177,150],Break:[150,150,160],Build:[224,100,27],Drop:[230,40,40],Outro:[20,40,160]};
const $=i=>document.getElementById(i),still=matchMedia('(prefers-reduced-motion:reduce)').matches,mm=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0'),rgb=l=>`rgb(${C[l]||C.Break})`;
let ctx=null,buf=null,src=null,t0=0,pos=0,on=false,loading=null,B=null,held=null,dirty=true;const RATE=150;
const at=t=>D.sections.find(s=>t<s.end)||D.sections.at(-1),now=()=>on?Math.min(D.duration,ctx.currentTime-t0):pos;
async function ready(){if(buf)return;loading??=(async()=>{ctx??=new(window.AudioContext||webkitAudioContext)();const r=await fetch('__AUDIO__'),x=await ctx.decodeAudioData(await r.arrayBuffer());buf??=x})();return loading}
async function start(t){const was=D;pos=t;dirty=true;if(!buf)hint('Loading');try{await ready();await ctx.resume();if(D!==was)return}catch(e){loading=null;return hint('The track couldn’t load. Reload the page to try again.')}stopSrc();src=ctx.createBufferSource();src.buffer=buf;const g=ctx.createGain();g.gain.setValueAtTime(0,ctx.currentTime);g.gain.linearRampToValueAtTime(.9,ctx.currentTime+.006);src.connect(g).connect(ctx.destination);src.start(0,t);t0=ctx.currentTime-t;on=true;src.onended=()=>{if(on&&now()>=D.duration-.2){on=false;pos=0;dirty=true;icon()}};icon();hint()}
function stopSrc(){if(src){src.onended=null;try{src.stop()}catch{}src=null}}
function pause(){pos=now();stopSrc();on=false;dirty=true;icon()}
const hint=t=>$('hint').textContent=t||(matchMedia('(pointer:coarse)').matches?'Tap a pad':'Click a pad or press 1 to 8');
const icon=()=>{$('go').innerHTML=`<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="${on?'M2 1h3.5v12H2zM8.5 1H12v12H8.5z':'M2 .5v13L13 7z'}" fill="currentColor"/></svg>`;$('go').setAttribute('aria-label',on?'Pause':'Play')};
$('go').onclick=()=>on?pause():start(pos);
let nowPad=-1,by={};function fillPads(){nowPad=-1;by={};D.cues.forEach(c=>by[c.pad]=c);$('pads').innerHTML=[...Array(8).keys()].map(i=>{const c=by[i];return c?`<button class="pad" data-i="${i}" style="--c:${rgb(c.label)}"><b>${i+1}</b><span>${c.name.replace(/[<&]/g,'')}</span><small>${mm(c.t)}</small></button>`:`<div class="pad off"><b>${i+1}</b></div>`}).join('')}fillPads();
function hit(i){const e=document.querySelector(`.pad[data-i="${i}"]`);if(!e)return;e.classList.add('hit');setTimeout(()=>e.classList.remove('hit'),120);start(by[i].t)}
$('pads').onpointerdown=e=>{const b=e.target.closest('button');if(b)hit(+b.dataset.i)};$('pads').onclick=e=>{const b=e.target.closest('button');if(b&&e.detail===0)hit(+b.dataset.i)};
addEventListener('keydown',e=>{if(e.metaKey||e.ctrlKey||e.altKey||e.repeat||/INPUT|SELECT/.test(e.target.tagName))return;if(buf&&e.key>='1'&&e.key<='8'&&scrollY<innerHeight)hit(e.key-1)});
/* lows, mids and highs, 150 values a second, from the song itself */
async function bands(y){const R=22050,o=new OfflineAudioContext(3,y.length,R),b=o.createBuffer(1,y.length,R);b.getChannelData(0).set(y);const s=o.createBufferSource();s.buffer=b;const m=o.createChannelMerger(3),f=(t,q)=>{const x=o.createBiquadFilter();x.type=t;x.frequency.value=q;return x},chain=(k,...F)=>{let n=s;for(const x of F){n.connect(x);n=x}n.connect(m,0,k)};chain(0,f('lowpass',160),f('lowpass',160));chain(1,f('highpass',180),f('lowpass',2600));chain(2,f('highpass',3200),f('highpass',3200));m.connect(o.destination);s.start();const r=await o.startRendering(),n=Math.floor(y.length/R*RATE),out=new Uint8Array(n*3);
 [1,.72,.5].forEach((g,k)=>{const d=r.getChannelData(k),v=new Float32Array(n);for(let i=0;i<n;i++){let p=0;for(let j=Math.floor(i*R/RATE),e=Math.floor((i+1)*R/RATE);j<e;j++)p=Math.max(p,Math.abs(d[j]));v[i]=p}const top=[...v].sort((a,b)=>a-b)[Math.floor(n*.985)]||1;for(let i=0;i<n;i++)out[i*3+k]=Math.min(255,v[i]/top*255*g)});return out}
const BAND=['#1d5be3','#f0a63a','#ffffff'],fit=c=>{const r=Math.min(2,devicePixelRatio||1),w=Math.round(c.clientWidth*r),h=Math.round(c.clientHeight*r);if(c.width!==w||c.height!==h){c.width=w;c.height=h}return[c.getContext('2d'),w,h,r]};
/* the big waveform runs under a fixed line, like on the deck */
function zoom(t){const [g,w,h,r]=fit($('zoom')),S=(w/r<700?76:118)*r,m=h/2+6*r,H=h/2-22*r,x=u=>(u-t)*S+w/2;g.fillStyle='#000';g.fillRect(0,0,w,h);
 const beat=60/D.bpm,b0=D.cues.length?D.cues[0].t%beat:0,k0=Math.max(0,Math.ceil((t-w/2/S-b0)/beat));for(let k=k0;;k++){const u=b0+k*beat,X=Math.round(x(u));if(X>w||u>D.duration)break;g.fillStyle=k%4?'rgba(255,255,255,.16)':'rgba(255,255,255,.34)';g.fillRect(X,18*r,Math.max(1,r/2),h-18*r)}
 if(B){const a=Math.max(0,Math.floor((t-w/2/S)*RATE)-1),z=Math.min(B.length/3-1,Math.ceil((t+w/2/S)*RATE)+1);for(let k=0;k<3;k++){g.fillStyle=BAND[k];g.beginPath();g.moveTo(x(a/RATE),m);for(let i=a;i<=z;i++)g.lineTo(x(i/RATE),m-B[i*3+k]/255*H);for(let i=z;i>=a;i--)g.lineTo(x(i/RATE),m+B[i*3+k]/255*H);g.fill()}}
 g.font=`700 ${11*r}px "Helvetica Neue",Helvetica,Arial,sans-serif`;g.textBaseline='middle';for(const c of D.cues){const X=Math.round(x(c.t));if(X<-160*r||X>w)continue;const s=`${c.pad+1}  ${c.name}`,W=g.measureText(s).width+12*r;g.fillStyle=rgb(c.label);g.fillRect(X,0,2*r,h);g.fillRect(X,0,W,18*r);g.fillStyle=c.label==='Outro'||c.label==='Drop'?'#fff':'#000';g.fillText(s,X+6*r,9.5*r)}
 g.fillStyle='#ff2d2d';g.fillRect(Math.round(w/2-r),0,2*r,h)}
/* the whole song */
let small;function wave(){const c=$('wave'),[,w,h,r]=fit(c);small=document.createElement('canvas');small.width=w;small.height=h;const g=small.getContext('2d'),base=h-3*r,H=h-16*r;if(B){const n=B.length/3;for(let k=0;k<3;k++){g.fillStyle=BAND[k];for(let X=0;X<w;X+=r){let v=0,q=0;for(let i=Math.floor(X/w*n),e=Math.max(i+1,Math.floor((X+r)/w*n));i<e;i++){v+=B[i*3+k];q++}g.fillRect(X,base-v/q/255*H,r,v/q/255*H)}}}
 g.font=`700 ${9*r}px "Helvetica Neue",Helvetica,Arial,sans-serif`;g.textBaseline='middle';g.textAlign='center';D.cues.forEach(q=>{const X=Math.min(w-6*r,q.t/D.duration*w);g.fillStyle=rgb(q.label);g.fillRect(X,0,11*r,11*r);g.fillStyle=q.label==='Outro'||q.label==='Drop'?'#fff':'#000';g.fillText(q.pad+1,X+5.5*r,6*r)});dirty=true}
function paint(){const t=now(),[g,w,h,r]=fit($('wave'));zoom(t);g.clearRect(0,0,w,h);if(small){g.drawImage(small,0,0)}const X=t/D.duration*w;g.fillStyle='rgba(17,18,20,.62)';g.fillRect(0,12*r,X,h);g.fillStyle='#fff';g.fillRect(X-r/2,0,1.5*r,h);
 $('time').textContent=`${mm(t)} / ${mm(D.duration)}`;let k=-1,m=-1;if(on||t>.05)D.cues.forEach(c=>{if(c.t<=t+.03&&c.t>m){m=c.t;k=c.pad}});if(k!==nowPad){nowPad=k;document.querySelectorAll('#pads .pad').forEach((e,i)=>e.classList.toggle('now',i===k))}}
$('wave').onkeydown=e=>{const d={ArrowRight:1,ArrowLeft:-1,ArrowUp:4,ArrowDown:-4}[e.key];if(!d)return;e.preventDefault();start(Math.max(0,Math.min(D.duration-1,now()+d*4*60/D.bpm)))};
setInterval(()=>{const w=$('wave'),t=now();w.setAttribute('aria-valuemax',Math.round(D.duration));w.setAttribute('aria-valuenow',Math.round(t));w.setAttribute('aria-valuetext',mm(t)+', '+at(t).label)},1000);
if(navigator.share&&matchMedia('(pointer:coarse)').matches){$('send').hidden=false;$('own').classList.remove('main');$('own').parentNode.prepend($('send'));$('send').onclick=()=>navigator.share({title:document.title,url:location.href}).catch(()=>{})}
$('wave').onpointerdown=e=>start(e.offsetX/$('wave').clientWidth*D.duration);
const Z=$('zoom');Z.onpointerdown=e=>{if(e.button)return;held={x:e.clientX,was:on,p:now(),moved:0};if(on)pause();Z.setPointerCapture(e.pointerId)};
Z.onpointermove=e=>{if(!held)return;held.moved=Math.max(held.moved,Math.abs(e.clientX-held.x));pos=Math.max(0,Math.min(D.duration-.1,held.p-(e.clientX-held.x)/(Z.clientWidth<700?76:118)));dirty=true};
Z.onpointerup=Z.onpointercancel=()=>{if(!held)return;const h=held;held=null;if(h.was)start(pos)};
(function loop(){requestAnimationFrame(loop);if(document.hidden||(!on&&!dirty))return;dirty=false;paint()})();
const cover=()=>$('bpm').textContent=`${Math.round(D.bpm*10)/10} BPM`,size=()=>wave();addEventListener('resize',size);cover();icon();hint();size();
fetch('bands.bin').then(r=>r.arrayBuffer()).then(b=>{if(B)return;B=new Uint8Array(b);size()}).catch(()=>{});

for(const f of document.querySelectorAll('.join'))f.onsubmit=async e=>{e.preventDefault();const s=f.querySelector('[role=status]'),b=f.querySelector('button');b.disabled=true;s.textContent='Sending';
 try{const r=await fetch('/',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(new FormData(f))});if(!r.ok)throw 0;
  f.querySelector('.two').hidden=true;b.hidden=true;s.textContent='Thanks. I’ll email you when it’s ready.'}
 catch{b.disabled=false;s.textContent='That didn’t send. Try again in a moment.'}};
