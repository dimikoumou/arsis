/* The room as you see it from the booth, for the lessons about people. Everyone is one shape with a place on the floor, at the
   bar and at the side; a scene only says how many dance, how hard, and where the others are. */
const Room=cv=>{
const calm=matchMedia('(prefers-reduced-motion:reduce)').matches,N=190,g=cv.getContext('2d');let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
const P=[...Array(N)].map((_,i)=>{const z=Math.pow(rnd(),.75),row=.10+z*.90;return{z:row,x:(rnd()*2-1)*(1.15-.1*row),bz:.02+rnd()*.10,bx:-.98+rnd()*.62,sx:(rnd()<.5?-1:1)*(.93+rnd()*.12),sz:.12+rnd()*.35,k:rnd(),ph:rnd()*.22,hu:rnd(),w:.88+rnd()*.26,t:rnd()*6}}).sort((a,b)=>a.z-b.z);
const order=[...P].sort((a,b)=>a.k-b.k);order.forEach((p,i)=>p.rank=(i+.5)/N);
for(const p of P){p.px=p.bx;p.pz=p.bz}
let S={n:.6,up:.6,at:'bar',ask:0,lamp:.8,bpm:126,day:0,still:''},C={up:0,lamp:.3,ask:0,day:0},raf=0,then=0,dead=false,t=0;
const spot=p=>{const d=S.front?p.z:p.rank;const on=S.front?p.z>1-S.n*.55:p.rank<S.n;if(on)return[p.x,p.z,1];if(S.at==='gone')return[p.bx*.2+1.6*Math.sign(p.sx),p.bz,0];if(S.at==='side')return[p.sx,p.sz,.12];if(S.at==='back')return[p.x*.8,.10+p.bz*1.6,.05];return[p.bx,p.bz,.08]};
function draw(now){if(dead)return;raf=requestAnimationFrame(draw);if(!cv.isConnected)return api.end();/* thirty pictures a second are plenty for a crowd */if(now-then<30)return;const dt=Math.min(.07,(now-then)/1000||0);then=now;t+=dt;const r=Math.min(2,devicePixelRatio||1),w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return;if(cv.width!==Math.round(w*r)||cv.height!==Math.round(h*r)){cv.width=Math.round(w*r);cv.height=Math.round(h*r)}g.setTransform(r,0,0,r,0,0);
 for(const k of['up','lamp','ask','day'])C[k]+=(S[k]-C[k])*Math.min(1,dt*2.2);
 const beat=calm?0:t*S.bpm/60,b=1-(beat%1),hy=h*.34,L=C.lamp,pulse=Math.pow(b,2)*C.up*(calm?0:1);
 g.globalCompositeOperation='source-over';g.fillStyle='#060607';g.fillRect(0,0,w,h);
 /* back wall and floor */
 let q=g.createLinearGradient(0,hy-h*.3,0,hy+h*.5);q.addColorStop(0,'rgba(0,0,0,0)');q.addColorStop(.42,`rgba(${120+C.day*60},${44+C.day*120},${36+C.day*120},${.20*L+C.day*.25+pulse*.10})`);q.addColorStop(1,'rgba(0,0,0,0)');g.fillStyle=q;g.fillRect(0,0,w,h);
 /* the bar, warm, at the back on the left */
 g.fillStyle=`rgba(255,196,128,${.55})`;g.fillRect(w*.02,hy-h*.115,w*.34,2);g.fillStyle='rgba(255,186,110,.10)';g.fillRect(w*.02,hy-h*.113,w*.34,h*.10);for(let i=0;i<26;i++){g.fillStyle=`rgba(255,${190+i%3*20},${120+i%4*22},${.22+i%5*.07})`;g.fillRect(w*(.03+i*.0128),hy-h*(.045+.012*(i%3)),w*.004,h*(.035+.012*(i%3)))}
 /* four lamps with their beams in the haze */
 g.globalCompositeOperation='lighter';for(let i=0;i<4;i++){const x=w*(.40+i*.165),a=Math.sin(t*.35*(calm?0:1)+i*1.7)*.35,len=h*1.05,on=L*(.55+.45*(C.up>.3?(Math.floor(beat)%4===i?1:.45):.6)),dx=Math.sin(a)*len,dy=Math.cos(a)*len;q=g.createLinearGradient(x,h*.03,x+dx,h*.03+dy);const c=i%2?'255,214,190':'255,59,40';q.addColorStop(0,`rgba(${c},${.20*on+pulse*.08})`);q.addColorStop(.5,`rgba(${c},${.05*on})`);q.addColorStop(1,`rgba(${c},0)`);g.fillStyle=q;g.beginPath();g.moveTo(x-3,h*.03);g.lineTo(x+dx-h*.16,h*.03+dy);g.lineTo(x+dx+h*.16,h*.03+dy);g.lineTo(x+3,h*.03);g.fill();q=g.createRadialGradient(x,h*.03,0,x,h*.03,h*.09);q.addColorStop(0,`rgba(${c},${.8*on})`);q.addColorStop(1,`rgba(${c},0)`);g.fillStyle=q;g.fillRect(x-h*.1,0,h*.2,h*.14)}
 g.globalCompositeOperation='source-over';
 for(const p of P){const[gx,gz,dance]=spot(p),k=Math.min(1,dt*(.9+p.k*.9));p.px+=(gx-p.px)*k;p.pz+=(gz-p.pz)*k}
 for(const p of[...P].sort((a,b)=>a.pz-b.pz)){const[,,dance]=spot(p),z=p.pz,s=h*(.030+.125*z*z+.02*z)*p.w,x=w*.5+p.px*w*(.40+.26*z),y0=hy+h*(.02+.60*z*z+.06*z);if(x<-s*3||x>w+s*3)continue;
  const bb=1-((beat+p.ph)%1),hop=calm?0:Math.pow(bb,1.4)*s*.42*C.up*dance,sway=calm?0:Math.sin(t*1.4+p.t)*s*.07*(1+C.up*dance),y=y0-hop,near=z,rim=(.16+.34*L+pulse*.35)*(1-near*.45)+C.day*.2,fog=Math.max(0,.5-z*.55);
  const base=Math.round(14+fog*56*(.4+L*.6)+C.day*26),red=Math.round(base*(1+.55*L*(1-C.day)));g.fillStyle=`rgb(${red},${Math.round(base*.92)},${Math.round(base*.9)})`;g.strokeStyle=`rgba(${p.hu<.5?'255,92,70':'255,206,180'},${rim})`;g.lineWidth=Math.max(.6,s*.055);
  const hands=dance===1&&C.up>.72&&p.rank*3%1<(C.up-.72)*2.6;
  /* arms first, then the body, then the head */
  if(hands){g.lineCap='round';const lw=g.lineWidth,st=g.strokeStyle;g.strokeStyle=g.fillStyle;g.lineWidth=s*.30;g.beginPath();g.moveTo(x-s*.72+sway,y+s*1.15);g.lineTo(x-s*.86+sway,y-s*.55-hop*.5);g.moveTo(x+s*.72+sway,y+s*1.15);g.lineTo(x+s*.80+sway,y-s*.75-hop*.5);g.stroke();g.lineWidth=lw;g.strokeStyle=st}
  g.beginPath();g.moveTo(x-s*1.05,y0+s*4);g.lineTo(x-s*.98+sway,y+s*1.35);g.quadraticCurveTo(x-s*.92+sway,y+s*.78,x-s*.34+sway,y+s*.66);g.lineTo(x+s*.34+sway,y+s*.66);g.quadraticCurveTo(x+s*.92+sway,y+s*.78,x+s*.98+sway,y+s*1.35);g.lineTo(x+s*1.05,y0+s*4);g.closePath();g.fill();
  g.beginPath();g.moveTo(x-s*.98+sway,y+s*1.35);g.quadraticCurveTo(x-s*.92+sway,y+s*.78,x-s*.34+sway,y+s*.66);g.moveTo(x+s*.34+sway,y+s*.66);g.quadraticCurveTo(x+s*.92+sway,y+s*.78,x+s*.98+sway,y+s*1.35);g.stroke();
  g.beginPath();g.ellipse(x+sway*1.3,y+s*.08,s*.40,s*.50,0,0,7);g.fill();g.beginPath();g.ellipse(x+sway*1.3,y+s*.08,s*.40,s*.50,0,Math.PI*1.05,Math.PI*1.95);g.stroke()}
 /* somebody who has come up to the booth */
 if(C.ask>.02){const s=h*.30,x=w*(.70+(1-C.ask)*.35),y=h*.34+(1-C.ask)*h*.2,sw=calm?0:Math.sin(t*1.1)*s*.02;g.fillStyle='#0d0d0e';g.strokeStyle=`rgba(255,120,92,${.65*C.ask})`;g.lineWidth=2;g.beginPath();g.moveTo(x-s*1.05,h*1.2);g.lineTo(x-s*.95,y+s*1.25);g.quadraticCurveTo(x-s*.88,y+s*.74,x-s*.24,y+s*.6);g.lineTo(x+s*.24,y+s*.6);g.quadraticCurveTo(x+s*.88,y+s*.74,x+s*.95,y+s*1.25);g.lineTo(x+s*1.05,h*1.2);g.fill();g.stroke();g.beginPath();g.ellipse(x+sw,y+s*.08,s*.36,s*.46,.06,0,7);g.fill();g.stroke()}
 /* the edge of the booth */
 q=g.createLinearGradient(0,h*.90,0,h);q.addColorStop(0,'rgba(0,0,0,0)');q.addColorStop(1,'#050505');g.fillStyle=q;g.fillRect(0,h*.86,w,h*.14)}
const api={set(s){S={n:.6,up:.6,at:'bar',ask:0,lamp:.8,bpm:126,day:0,front:0,...s};return api},end(){dead=true;cancelAnimationFrame(raf)}};raf=requestAnimationFrame(draw);return api};
/* what each question of "Read the room" looks like, and then how the room takes the answer: [before, after the usual way, after another] */
const ROOMS=[
[[{n:0,up:.2,lamp:.4},{n:.22,up:.35,lamp:.5},{n:.05,up:.15,lamp:.4}],[{n:.012,up:.5,at:'side',lamp:.5},{n:.16,up:.45,at:'side',lamp:.55},{n:0,up:.1,at:'side',lamp:.5}],[{n:.12,up:.2,lamp:.4},{n:.25,up:.35,lamp:.45},{n:.06,up:.1,at:'gone',lamp:.4}],[{n:.28,up:.3,lamp:.5},{n:.45,up:.5,lamp:.65},{n:.18,up:.25,lamp:.45}],[{n:.35,up:.35,ask:1,lamp:.5},{n:.45,up:.45,lamp:.55},{n:.25,up:.9,lamp:.9}]],
[[{n:1,up:1,lamp:1},{n:1,up:.55,lamp:.5},{n:.6,up:.5,lamp:1}],[{n:.45,up:.35,at:'gone',lamp:.7},{n:.8,up:.75,lamp:.85},{n:.2,up:.2,at:'gone',lamp:.6}],[{n:1,up:1,lamp:1},{n:1,up:.9,lamp:.9},{n:.7,up:.5,lamp:.8}],[{n:1,up:.62,lamp:.6},{n:1,up:.68,lamp:.65},{n:.7,up:.45,lamp:.9}],[{n:.7,up:1,front:1,lamp:.9},{n:.95,up:.8,lamp:.9},{n:.35,up:1,front:1,lamp:.8}]],
[[{n:.85,up:.3,lamp:.6},{n:.85,up:.8,lamp:.85},{n:.45,up:.2,lamp:.5}],[{n:.7,up:.4,lamp:1},{n:.8,up:.75,lamp:.8},{n:.35,up:.2,at:'gone',lamp:1}],[{n:.85,up:0,lamp:.15,day:.5},{n:1,up:1,lamp:1},{n:.5,up:.05,lamp:.2,day:.5}],[{n:.75,up:.1,lamp:.4},{n:.85,up:.75,lamp:.8},{n:.45,up:.1,lamp:.4}],[{n:.85,up:.6,lamp:.7},{n:.85,up:.65,lamp:.7},{n:.5,up:.05,lamp:.3}]],
[[{n:.8,up:.6,ask:1},{n:.85,up:.7},{n:.45,up:.4,at:'side'}],[{n:.8,up:.6,ask:1},{n:.85,up:.7},{n:.7,up:0,lamp:.1,day:.6}],[{n:.8,up:.6,ask:1},{n:.9,up:.75},{n:.4,up:.2}],[{n:.8,up:.6,ask:1},{n:.85,up:.7},{n:.55,up:.4,ask:1}],[{n:.85,up:.6,ask:1},{n:1,up:1,lamp:1},{n:.6,up:.3}]],
[[{n:.95,up:.85,lamp:.9},{n:1,up:.95,lamp:1},{n:.7,up:.6,lamp:.8}],[{n:1,up:.9,lamp:.9},{n:1,up:.6,lamp:.6},{n:.7,up:.1,day:.7,lamp:.2}],[{n:.9,up:.7,ask:1},{n:.95,up:.85,lamp:.9},{n:.6,up:.2,lamp:.5}],[{n:.3,up:.2,ask:1,day:.4,lamp:.3},{n:.3,up:.3,ask:1,day:.4,lamp:.4},{n:.2,up:.1,day:.5,lamp:.2}],[{n:0,up:0,at:'gone',day:.8,lamp:.1},{n:0,up:0,at:'gone',day:1,lamp:.2},{n:0,up:0,at:'gone',day:.5,lamp:.1}]]];
