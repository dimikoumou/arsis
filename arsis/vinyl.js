/* The record: a small product shot, lit and drawn live. Its grooves are the song: loud parts shine wider, drops catch the light's colour. */
function Vinyl(cv,opt={}){
const gl=cv.getContext('webgl2',{antialias:false,alpha:false,powerPreference:'high-performance'});if(!gl)return null;
const VS=`#version 300 es
in vec2 p;void main(){gl_Position=vec4(p,0,1);}`,FS=`#version 300 es
precision highp float;out vec4 O;
uniform vec2 res,shift;uniform vec3 cam,look,tip,piv,key,acc;uniform float fov,turn,lvl,beat,seed,fade;uniform sampler2D song,lab;
const float PI=3.14159265;
float h1(float n){return fract(sin(n*127.1)*43758.5453);}
float n1(float x){float i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(h1(i),h1(i+1.),f);}
float h2(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
float box(vec2 p,vec2 b,float s){vec2 d=abs(p)-b;return 1.-smoothstep(-s,s,max(d.x,d.y));}
// the room: a large soft light behind, a tinted strip on the right, a faint card in front
vec3 room(vec3 d){float y=max(d.y,.02);vec2 q=d.xz/y;vec3 c=vec3(.012)+vec3(.02)*smoothstep(-.2,.9,d.y);
 c+=key*2.6*box(q-vec2(-.55,-1.5),vec2(.95,.34),.12);c+=acc*(1.5+1.6*lvl)*box(q-vec2(1.9,-.5),vec2(.2,1.3),.14);c+=vec3(.16)*box(q-vec2(0.,1.9),vec2(1.6,.3),.4);return c*step(0.,d.y);}
vec3 LP(int i){return i==0?vec3(-1.5,2.3,-3.1):i==1?vec3(-.7,2.3,-3.4):i==2?vec3(.1,2.3,-3.4):i==3?vec3(3.6,1.7,-1.6):i==4?vec3(3.7,1.7,.3):vec3(-1.2,2.4,3.2);}
vec3 LC(int i){return i<3?key*.74:i<5?acc*(.95+1.5*lvl+1.1*beat*lvl):vec3(.10);}
float cap(vec3 p,vec3 a,vec3 b,float r){vec3 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);return length(pa-ba*h)-r;}
float bx(vec3 p,vec3 b,float r){vec3 q=abs(p)-b;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;}
mat3 ax;float mat;
float arm(vec3 p){vec3 q=(p-tip)*ax;                                   // x along the arm from the stylus to the pivot
 float L=distance(tip.xz,piv.xz),d=cap(p,tip+ax[0]*.16+vec3(0,.062,0),piv+vec3(0,.03,0),.0125);mat=0.;
 float s=bx(q-vec3(.085,.066,0),vec3(.075,.0045,.031),.004);if(s<d){d=s;mat=1.;}
 s=bx(q-vec3(.058,.036,0),vec3(.036,.022,.022),.004);if(s<d){d=s;mat=2.;}
 s=cap(q,vec3(.022,.016,0),vec3(.0,.0,0),.0028);if(s<d){d=s;mat=0.;}
 s=cap(q,vec3(.10,.07,.034),vec3(.085,.085,.095),.0035);if(s<d){d=s;mat=0.;}
 vec3 c=q-vec3(L,0,0);vec2 k=vec2(length(c.xz),abs(c.y+.06));s=max(k.x-.085,k.y-.10)-.006;if(s<d){d=s;mat=3.;}
 c=q-vec3(L+.20,piv.y+.03,0);k=vec2(length(c.yz),abs(c.x));s=max(k.x-.062,k.y-.05)-.006;if(s<d){d=s;mat=3.;}
 s=cap(q,vec3(L,piv.y+.03,0),vec3(L+.18,piv.y+.03,0),.016);if(s<d){d=s;mat=0.;}
 return d;}
float shade(vec3 p,vec3 l){float t=.02,s=1.;for(int i=0;i<14;i++){float d=arm(p+l*t);s=min(s,9.*d/t);t+=clamp(d,.02,.18);if(s<.02||t>1.6)break;}return clamp(s,0.,1.);}
vec3 disc(vec3 p,vec3 V,float px){float r=length(p.xz),a=atan(p.z,p.x);vec3 B=vec3(p.x,0,p.z)/max(r,1e-4),T=vec3(-B.z,0,B.x);float ta=a+turn;
 vec3 c=vec3(0);float u=clamp((.955-r)/(.955-.385),0.,1.);vec4 s=texture(song,vec2(u,.5));float groove=step(.385,r)*step(r,.955);
 float fw=max(px,fwidth(r)),f1=1.-smoothstep(.12,.42,fw*420.),f2=1.-smoothstep(.12,.42,fw*150.);
 float ln=mix(.5,n1(r*420.+.25*sin(ta)),f1)*.6+mix(.5,n1(r*150.+9.),f2)*.4;
 float amp=mix(.12,1.,s.r)*groove,gap=s.a*groove;float aT=mix(.018,.060,amp*amp)*(1.+.35*(n1(r*90.)-.5)),aB=mix(.10,.40,amp);if(groove<.5){aT=.05;aB=.05;}aT=mix(aT,.04,gap);aB=mix(aB,.07,gap);
 float sheen=groove*(.35+.95*ln)*mix(.5,1.15,amp)+(1.-groove)*.5;sheen*=1.+.10*(n1(ta*37.+r*60.)-.5);
 float sh=shade(p,normalize(vec3(-.35,1.2,-1.1)));
 for(int i=0;i<6;i++){vec3 L=normalize(LP(i)-p),H=normalize(L+V);float hn=max(H.y,.05),ht=dot(H,T)/(aT*hn),hb=dot(H,B)/(aB*hn);
  float e=exp(-(ht*ht+hb*hb))+.022*exp(-(ht*ht*.04+hb*hb*.2));vec3 lc=LC(i);if(i<3)lc=mix(lc,lc*.9+acc*.10,s.b*groove*(.25+.5*lvl));c+=lc*e*sheen*max(L.y,0.)*mix(.42,1.,1.-.6*amp)*(i<3?mix(.25,1.,sh):1.);}
 c+=vec3(.0016)*(.6+.8*ln);c+=groove*s.b*acc*.004*(.4+lvl)*(.5+ln);
 vec3 R=reflect(-V,vec3(0,1,0));float F=.04+.55*pow(1.-max(V.y,0.),5.);c+=room(R)*F*(groove>.5?.10+.4*gap:.45);
 if(r>.955)c*=mix(1.,.6,smoothstep(.985,1.,r));c+=key*.35*smoothstep(.988,.996,r)*(1.-smoothstep(.996,1.,r))*(.3+.7*max(0.,-B.z));
 float w=px*1.5,L_=1.-smoothstep(.335-w,.335+w,r);if(L_>0.){vec2 q=vec2(cos(ta),sin(ta))*r/.335;vec3 t=texture(lab,vec2(q.x,-q.y)*.5+.5).rgb;t*=t;
  float df=.62+.38*n1(a*2.);vec3 d=t*(key*(.20+.12*(-p.z-p.x*.6))*mix(.45,1.,sh)+acc*(.003+.022*lvl)*max(0.,.4+p.x*2.6)+.014);d+=room(R)*F*.5;d*=mix(1.,.72,smoothstep(.318,.33,r));c=mix(c,d*mix(1.,df,.06),L_);
  float hl=length(p.xz);c=mix(c,vec3(.004),1.-smoothstep(.026-w,.026+w,hl));vec3 sp=vec3(.03)+key*.9*pow(max(0.,1.-length(p.xz-vec2(-.006,-.008))/.022),1.5);c=mix(c,sp,1.-smoothstep(.02-w,.02+w,hl));}
 return c;}
void main(){vec2 uv=(gl_FragCoord.xy-.5*res)/res.y-shift;vec3 f=normalize(look-cam),r=normalize(cross(f,vec3(0,1,0))),u=cross(r,f),d=normalize(f+(r*uv.x+u*uv.y)*fov);
 vec3 c;float px=1./res.y*fov;
 float t=(0.-cam.y)/d.y;vec3 p=cam+d*t;float R=length(p.xz);float hit=1e9;
 float t2=(-.035-cam.y)/d.y;vec3 p2=cam+d*t2;float R2=length(p2.xz);
 vec3 V=-d;float foot=px*t/max(-d.y,.05);
 vec3 fl;{float t3=(-.17-cam.y)/d.y;vec3 g=cam+d*t3;float q=length(g.xz);vec3 rr=reflect(d,vec3(0,1,0));fl=vec3(.0030,.0028,.0027)+key*.0075*exp(-pow(length(g.xz-vec2(-1.1,-1.3))*.75,2.))+acc*(.003+.016*lvl+.012*beat*lvl)*exp(-pow(length(g.xz-vec2(1.9,-.1))*.62,2.));fl+=room(rr)*.0006;fl*=smoothstep(.98,1.75,q)*.85+.15;fl*=.94+.12*h2(floor(g.xz*420.));hit=t3;}
 c=fl;
 // platter: rim with strobe dots, then its top edge
 {float a=dot(d.xz,d.xz),b=dot(cam.xz,d.xz),k=dot(cam.xz,cam.xz)-1.075*1.075,D=b*b-a*k;if(D>0.){float ts=(-b-sqrt(D))/a;vec3 s=cam+d*ts;if(s.y<-.035&&s.y>-.17){vec3 N=vec3(s.x,0,s.z)/1.075;float an=(atan(s.z,s.x)+turn)*180./(2.*PI);float row=(s.y+.10)/.028;vec2 g=vec2(fract(an)-.5,row);float dots=1.-smoothstep(.26,.34,length(g*vec2(1.,.55)));vec3 rf=reflect(d,N);vec3 m=vec3(.006)+room(normalize(rf+vec3(0,.35,0)))*.05+key*.016*max(0.,dot(N,normalize(vec3(-.8,.2,.5))))+acc*(.02+.06*lvl)*max(0.,dot(N,normalize(vec3(.9,.1,.35))));m+=dots*(key*.030*max(0.,dot(N,normalize(vec3(-.6,0,.8))))+acc*(.03+.10*lvl)*max(0.,N.x));m*=smoothstep(-.172,-.15,s.y);c=m;hit=ts;}}}
 if(R2<1.075&&R2>.98){vec3 B=vec3(p2.x,0,p2.z)/R2,T=vec3(-B.z,0,B.x);vec3 m=vec3(.006);for(int i=0;i<6;i++){vec3 L=normalize(LP(i)-p2),H=normalize(L+V);float ht=dot(H,T)/.10,hb=dot(H,B)/.55;m+=LC(i)*.034*exp(-(ht*ht+hb*hb)/(H.y*H.y))*(.8+.4*n1(R2*900.));}m+=room(reflect(d,vec3(0,1,0)))*.012;m+=key*.10*smoothstep(1.066,1.071,R2)*max(0.,.2-T.x*.8);m*=.35+.65*smoothstep(1.0,1.03,R2);c=m;hit=t2;}
 float edge=1.-smoothstep(1.-foot,1.+foot,R);if(edge>0.){c=mix(c,disc(p,V,foot),edge);if(edge>.5)hit=t;}
 // tonearm
 {vec3 a=normalize(vec3(piv.x-tip.x,0,piv.z-tip.z));ax=mat3(a,vec3(0,1,0),vec3(-a.z,0,a.x));vec3 lo=min(tip,piv)-vec3(.34,.0,.34),hi=max(tip,piv)+vec3(.34,.2,.34);lo.y=-.17;hi.y=.32;vec3 i=1./d,x=(lo-cam)*i,y=(hi-cam)*i,mn=min(x,y),mx=max(x,y);float q=max(max(mn.x,mn.y),mn.z),z=min(min(mx.x,mx.y),mx.z);
 if(z>max(q,0.)){float s=max(q,0.),e=1e9,es=s;bool ok=false;for(int k=0;k<70;k++){float D=arm(cam+d*s);if(D<e){e=D;es=s;}if(D<.0006){ok=true;break;}s+=D*.92;if(s>min(z,hit))break;}
  float w=px*es;if(ok||e<w){if(!ok)s=es;vec3 P=cam+d*s;vec2 h=vec2(.0012,0);float m0=arm(P);float M=mat;vec3 N=normalize(vec3(arm(P+h.xyy),arm(P+h.yxy),arm(P+h.yyx))-m0);vec3 rf=reflect(d,N);float F=pow(1.-max(dot(N,V),0.),5.);vec3 m;
   if(M<.5)m=vec3(.05)+room(rf)*.62+key*.25*pow(max(dot(rf,normalize(vec3(-.4,1.1,-1.2))),0.),24.);else if(M<1.5)m=vec3(.02)+room(rf)*(.10+.5*F)+key*.10*max(N.y,0.);else if(M<2.5)m=vec3(.008)+room(rf)*(.05+.4*F);else m=vec3(.03)+room(rf)*.34+key*.06*max(N.y,0.);
   m+=acc*(.03+.10*lvl)*max(dot(N,normalize(vec3(.9,.3,.2))),0.);m*=.45+.55*smoothstep(-.17,.02,P.y);c=mix(c,m,ok?1.:1.-e/w);}}}
 c*=1.-.35*dot(uv+shift,uv+shift)*.8;c*=1.25;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);c=pow(clamp(c,0.,1.),vec3(1./2.2));
 c+=(h2(gl_FragCoord.xy+seed)-.5)*.022;O=vec4(c*fade,1);}`;
const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o};
let U,pr;const init=()=>{pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);gl.useProgram(pr);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);const l=gl.getAttribLocation(pr,'p');gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);U=n=>U[n]??=gl.getUniformLocation(pr,n);
 [0,1].forEach(i=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,i?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR)});gl.uniform1i(U('song'),0);gl.uniform1i(U('lab'),1)};init();
const V={cam:[-.35,1.75,2.35],look:[0,-.05,0],shift:[.32,.06],fov:.62,...opt};
/* the song: loudness, lows, is it a drop, gap between parts */
V.song=(D,title,info,side='A')=>{const W=1024,d=new Uint8Array(W*4),avg=(a,k)=>{let v=0,n=0;for(let j=Math.max(0,k-5);j<Math.min(a.length,k+6);j++){v+=a[j];n++}return v/n},at=t=>D.sections.find(s=>t<s.end)||D.sections[D.sections.length-1];for(let i=0;i<W;i++){const t=i/W*D.duration,s=at(t),k=Math.min(D.amp.length-1,Math.floor(i/W*D.amp.length)),e=Math.min(...D.sections.slice(1).map(q=>Math.abs(q.start-t)),99)/D.duration*W;d.set([Math.min(255,avg(D.amp,k)*.45+avg(D.low,k)*.75),D.low[k],s.label==='Drop'?255:0,e<2.2?255:0],i*4)}
 gl.activeTexture(gl.TEXTURE0);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,W,1,0,gl.RGBA,gl.UNSIGNED_BYTE,d);V.label(title,info,side)};
V.label=(title,info,side)=>{const n=1024,c=document.createElement('canvas');c.width=c.height=n;const g=c.getContext('2d'),F=opt.font||'sans-serif',m=n/2;g.fillStyle='#efeeec';g.fillRect(0,0,n,n);g.fillStyle='#17130f';g.textAlign='center';
 let z=92;const words=title.split(' ');const wrap=()=>{g.font=`600 ${z}px ${F}`;const L=[''];for(const w of words){const x=(L.at(-1)+' '+w).trim();if(g.measureText(x).width>620&&L.at(-1))L.push(w);else L[L.length-1]=x}return L};let L=wrap();while((L.length>2||Math.max(...L.map(l=>g.measureText(l).width))>640)&&z>34){z-=6;L=wrap()}L=L.slice(0,2);g.letterSpacing=`${-z*.03}px`;L.forEach((l,i)=>g.fillText(l,m,m-150-(L.length-1-i)*z*1.02));g.letterSpacing='0px';
 g.font=`500 32px ${F}`;g.fillText(info,m,m+222);g.font=`500 26px ${F}`;g.fillText('33⅓ rpm',m,m+268);g.textAlign='left';g.font=`600 132px ${F}`;g.fillText(side,m-400,m+48);g.textAlign='right';g.font=`500 26px ${F}`;g.fillText('Stereo',m+396,m+10);
 g.fillStyle='#17130f';g.fillRect(m-300,m-120,600,3);for(let i=0;i<8;i++){g.globalAlpha=i===3?1:.22;if(i===3)g.fillStyle='#e5301f';else g.fillStyle='#17130f';g.beginPath();g.roundRect(m-76+(i%4)*40,m+318+(i>>2)*40,32,32,6);g.fill()}g.globalAlpha=1;
 gl.activeTexture(gl.TEXTURE1);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,true);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);gl.generateMipmap(gl.TEXTURE_2D)};
/* scale: fewer pixels when the computer can't keep up */
let q=1,slow=0,lost=false;cv.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true});
V.draw=s=>{if(lost)return;const r=Math.min(opt.dpr||1.5,devicePixelRatio||1)*q,w=Math.round(cv.clientWidth*r),h=Math.round(cv.clientHeight*r);if(!w||!h)return;if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}gl.viewport(0,0,w,h);
 const P=[1.42,.10,-.06],Rr=.955-(.955-.385)*(s.pos||0),Lg=Math.hypot(P[0],P[2])*.985,D=Math.hypot(P[0],P[2]),c=(D*D+Lg*Lg-Rr*Rr)/(2*D*Lg),al=Math.acos(Math.max(-1,Math.min(1,c))),b=Math.atan2(-P[2],-P[0])-al*1,tp=[P[0]+Math.cos(b)*Lg,.002,P[2]+Math.sin(b)*Lg];
 gl.uniform2f(U('res'),w,h);gl.uniform2f(U('shift'),...V.shift);gl.uniform1f(U('fov'),V.fov);gl.uniform3f(U('cam'),...V.cam);gl.uniform3f(U('look'),...V.look);gl.uniform3f(U('tip'),...tp);gl.uniform3f(U('piv'),...P);gl.uniform3f(U('key'),...(s.key||[1,.93,.84]));gl.uniform3f(U('acc'),...(s.acc||[1,.2,.1]));gl.uniform1f(U('turn'),(s.turn||0)*Math.PI/180);gl.uniform1f(U('lvl'),s.lvl??.4);gl.uniform1f(U('beat'),s.beat||0);gl.uniform1f(U('seed'),s.still?0:Math.random()*99);gl.uniform1f(U('fade'),s.fade??1);gl.drawArrays(gl.TRIANGLES,0,3)};
V.pace=dt=>{if(dt>.028&&dt<.2){if(++slow>24&&q>.5){q*=.8;slow=0}}else slow=Math.max(0,slow-1)};
return V}
