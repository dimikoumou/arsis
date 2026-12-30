/* The record: a small product shot, lit and drawn live. Its grooves are the song: loud parts shine wider, drops catch the light's colour. */
function Vinyl(cv,opt={}){
const gl=cv.getContext('webgl2',{antialias:false,alpha:false,powerPreference:'high-performance'});if(!gl)return null;
const VS=`#version 300 es
in vec2 p;void main(){gl_Position=vec4(p,0,1);}`,HEAD=`#version 300 es
precision highp float;precision highp int;
uniform vec2 res,shift;uniform vec3 cam,look,tip,piv,key,acc;uniform float fov,turn,lvl,beat,seed,fade;uniform int ss;uniform sampler2D song,lab,armT,shT,colT;uniform float colA;
const float PI=3.14159265;
float h1(float n){return fract(sin(n*127.1)*43758.5453);}
float n1(float x){float i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(h1(i),h1(i+1.),f);}
float h2(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
float box(vec2 p,vec2 b,float s){vec2 d=abs(p)-b;return 1.-smoothstep(-s,s,max(d.x,d.y));}
// the room: a large soft light behind, a tinted strip on the right, a faint card in front
vec3 room(vec3 d){float y=max(d.y,.02);vec2 q=d.xz/y;vec3 c=vec3(.010)+vec3(.02)*smoothstep(-.2,.9,d.y);
 c+=key*2.6*box(q-vec2(-.55,-1.5),vec2(.95,.34),.12);c+=acc*(1.3+1.6*lvl)*box(q-vec2(1.9,-.5),vec2(.2,1.3),.14);c+=vec3(.16)*box(q-vec2(0.,1.9),vec2(1.6,.3),.4);return c*step(0.,d.y);}
void ray(vec2 fc,out vec3 d){vec2 uv=(fc-.5*res)/res.y-shift;vec3 f=normalize(look-cam),r=normalize(cross(f,vec3(0,1,0))),u=cross(r,f);d=normalize(f+(r*uv.x+u*uv.y)*fov);}
vec2 jit(int i,int n){float k=float(i)+.5;return fract(vec2(k*.7548776662,k*.5698402910)+.25)-.5;}
`,FS=HEAD+`out vec4 O;
vec3 LP(int i){return i==0?vec3(-1.5,2.3,-3.1):i==1?vec3(-.7,2.3,-3.4):i==2?vec3(.1,2.3,-3.4):i==3?vec3(3.6,1.7,-1.6):i==4?vec3(3.7,1.7,.3):vec3(-1.2,2.4,3.2);}
vec3 LC(int i){return i<3?key*.42:i<5?acc*(.9+1.5*lvl+1.1*beat*lvl):vec3(.10);}
// lines of the groove at one size, gone before they are finer than a pixel (no shimmer, no moire)
float line(float r,float f,float w,float o){return mix(.5,n1(r*f+o),1.-smoothstep(.22,.62,w*f));}
vec3 disc(vec3 p,vec3 V,float along,float across,float sh){float r=length(p.xz),a=atan(p.z,p.x);vec3 B=vec3(p.x,0,p.z)/max(r,1e-4),T=vec3(-B.z,0,B.x);float ta=a+turn;
 vec2 vh=normalize(V.xz);float w=length(vec2(dot(B.xz,vh)*along,dot(T.xz,vh)*across));                // how much radius one sample covers
 float wob=.0011*sin(ta+.7)+.0004*sin(ta*2.+2.);float rr=r+wob;
 vec3 c=vec3(0);float u=clamp((.955-r)/(.955-.385),0.,1.);vec4 s=textureLod(song,vec2(u,.5),max(0.,log2(w/(.57/1024.))));float groove=smoothstep(.385-w,.385+w,r)*(1.-smoothstep(.955-w,.955+w,r));
 vec3 cl=textureLod(colT,vec2(u,.5),max(0.,log2(w/(.57/1024.)))).rgb;cl*=cl;float ln=line(rr,900.,w,0.)*.30+line(rr,430.,w,3.)*.30+line(rr,190.,w,9.)*.24+line(rr,64.,w,17.)*.16;ln=clamp((ln-.5)*1.9+.5,0.,1.);
 float amp=mix(.10,1.,s.r)*groove,gap=s.a*groove;
 float aT=mix(.016,.050,amp*amp)*(1.+.5*(line(rr,120.,w,31.)-.5)),aB=mix(.08,.30,amp);aT=mix(.05,aT,groove);aB=mix(.05,aB,groove);aT=mix(aT,.03,gap);aB=mix(aB,.07,gap);
 float sheen=mix(.42,(.22+1.25*ln)*mix(.55,1.2,amp),groove);sheen*=1.+.16*(n1(ta*61.+r*90.)-.5)*groove;
 for(int i=0;i<6;i++){vec3 L=normalize(LP(i)-p),H=normalize(L+V);float hn=max(H.y,.05),ht=dot(H,T)/(aT*hn),hb=dot(H,B)/(aB*hn);
  float e=exp(-(ht*ht+hb*hb))+.10*exp(-(ht*ht*.16+hb*hb*.6))+.014*exp(-(ht*ht*.03+hb*hb*.2));vec3 lc=LC(i);if(i<3)lc=mix(lc,lc*.9+acc*.07,s.b*groove*(.2+.6*lvl));if(i!=3&&i!=4)lc*=mix(vec3(1),cl*1.7,groove*colA);c+=lc*e*sheen*max(L.y,0.)*mix(1.,.44,amp)*(i<3?mix(.22,1.,sh):1.);}
 c+=vec3(.0014)*(.4+1.2*ln)*groove+vec3(.0012)+cl*colA*groove*.012*(.25+1.3*ln)*(.35+amp);
 vec3 R=reflect(-V,vec3(0,1,0));float F=.04+.55*pow(1.-max(V.y,0.),5.);c+=room(R)*F*mix(.42,.09+.5*gap,groove);
 float lip=smoothstep(.962-w,.962+w,r);c*=mix(1.,.55,lip);c+=key*(.10+.55*max(0.,-B.z))*exp(-pow((r-.991)/max(.0035,w),2.))*.55;c+=key*.10*exp(-pow((r-.9615)/max(.0018,w),2.))*(.3+max(0.,-B.z));
 // the paper label, pressed into the vinyl
 float L_=1.-smoothstep(.335-w,.335+w,r);if(L_>0.){vec2 q=vec2(cos(ta),sin(ta))*r/.335;vec2 uv=vec2(q.x,-q.y)*.5+.5;vec2 e1=B.xz,g=vec2(dot(B.xz,vh),dot(T.xz,vh));float k=.5/.335;vec2 rx=mat2(cos(turn),sin(turn),-sin(turn),cos(turn))*vh;vec2 dx=vec2(rx.x,-rx.y)*along*k,dy=vec2(-rx.y,-rx.x)*across*k;
  vec3 t=textureGrad(lab,uv,dx,dy).rgb;t*=t;float fib=1.+.05*(h2(floor(uv*900.))-.5)+.06*(n1(uv.x*140.)*n1(uv.y*140.)-.25);
  float ring=1.-.16*exp(-pow((r-.262)/max(.0022,w),2.))+.10*exp(-pow((r-.2575)/max(.0022,w),2.));float lit=.40+.24*(-p.z-p.x*.55);
  vec3 d=t*fib*ring*(key*lit*mix(.42,1.,sh)+acc*(.004+.030*lvl)*max(0.,.4+p.x*2.6)+.016);d+=room(R)*F*.35;d*=mix(1.,.6,smoothstep(.322,.335,r));c=mix(c,d,L_);
  c=mix(c,vec3(.003),1.-smoothstep(.0245-w,.0245+w,r));float sp=1.-smoothstep(.0205-w,.0205+w,r);if(sp>0.){vec3 N=normalize(vec3(p.x,.012,p.z)/.0205);vec3 m=vec3(.02)+room(reflect(-V,N))*.55+key*.5*pow(max(0.,dot(N,normalize(vec3(-.35,1.,-.5)))),18.);c=mix(c,m,sp);}}
 return c;}
vec3 tone(vec3 c){c*=1.3;return pow(clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.),vec3(1./2.2));}
vec3 view(vec2 fc,float px,float sh){vec3 d;ray(fc,d);vec3 V=-d,c;float dy=max(-d.y,.05);
 float t3=(-.17-cam.y)/d.y;vec3 g=cam+d*t3;float q=length(g.xz);c=vec3(.0030,.0029,.0029)+key*.0060*exp(-pow(length(g.xz-vec2(-1.1,-1.3))*.75,2.))+acc*(.003+.016*lvl+.012*beat*lvl)*exp(-pow(length(g.xz-vec2(1.9,-.1))*.62,2.));c*=smoothstep(.98,1.75,q)*.85+.15;
 {float a=dot(d.xz,d.xz),b=dot(cam.xz,d.xz),k=dot(cam.xz,cam.xz)-1.075*1.075,D=b*b-a*k;if(D>0.){float ts=(-b-sqrt(D))/a;vec3 s=cam+d*ts;if(s.y<-.035&&s.y>-.17){vec3 N=vec3(s.x,0,s.z)/1.075;float an=(atan(s.z,s.x)+turn)*180./(2.*PI),aw=px*ts*180./(2.*PI*1.075)/max(.15,abs(dot(N,V)));vec2 e=vec2(fract(an)-.5,(s.y+.10)/.028);float o=length(e*vec2(1.,.55));float dots=1.-smoothstep(.30-aw,.30+aw,o);
   vec3 rf=reflect(d,N);vec3 m=vec3(.005)+room(normalize(rf+vec3(0,.35,0)))*.05+key*.016*max(0.,dot(N,normalize(vec3(-.8,.2,.5))))+acc*(.02+.06*lvl)*max(0.,dot(N,normalize(vec3(.9,.1,.35))));m*=1.+.25*(n1(s.y*900.)-.5);m+=dots*(key*.045*max(0.,dot(N,normalize(vec3(-.6,0,.8))))+acc*(.03+.10*lvl)*max(0.,N.x));m+=key*.05*exp(-pow((s.y+.037)/.0022,2.))*(.3+max(0.,-N.x));m*=smoothstep(-.172,-.15,s.y);c=m;}}}
 float t2=(-.035-cam.y)/d.y;vec3 p2=cam+d*t2;float R2=length(p2.xz);
 if(R2<1.075&&R2>.98){vec3 B=vec3(p2.x,0,p2.z)/R2,T=vec3(-B.z,0,B.x);vec3 m=vec3(.005);float bw=px*t2/dy;for(int i=0;i<6;i++){vec3 L=normalize(LP(i)-p2),H=normalize(L+V);float ht=dot(H,T)/.10,hb=dot(H,B)/.55;m+=LC(i)*.040*exp(-(ht*ht+hb*hb)/(H.y*H.y))*(.6+.8*line(R2,700.,bw,5.));}m+=room(reflect(d,vec3(0,1,0)))*.012;m+=key*.16*exp(-pow((R2-1.0725)/max(.0016,bw),2.))*max(0.,.35-T.x*.65);m*=.25+.75*smoothstep(1.0,1.035,R2);m*=mix(.5,1.,sh);c=m;}
 float t=-cam.y/d.y;vec3 p=cam+d*t;float R=length(p.xz),al=px*t/dy,ac=px*t;float edge=1.-smoothstep(1.-al*.5,1.+al*.5,R);if(edge>0.)c=mix(c,disc(p,V,al,ac,sh),edge);
 return c;}
void main(){vec4 A=texelFetch(armT,ivec2(gl_FragCoord.xy),0);float sh=texelFetch(shT,ivec2(gl_FragCoord.xy),0).r;vec3 c=vec3(0);float px=1./res.y*fov/sqrt(float(ss));vec2 v=(gl_FragCoord.xy-.5*res)/res.y;float vig=1.-.28*dot(v,v);
 for(int i=0;i<ss;i++)c+=tone((view(gl_FragCoord.xy+(ss>1?jit(i,ss):vec2(0)),px,sh)*(1.-A.a)+A.rgb*A.rgb*4.)*vig);
 c/=float(ss);c+=(h2(gl_FragCoord.xy+seed)-.5)*.010;O=vec4(c*fade,1);}`,
/* the arm and its shadow, drawn into their own pictures and only when they move: that leaves the time for smooth edges */
AS=HEAD+`layout(location=0) out vec4 O;layout(location=1) out vec4 S;
float cap(vec3 p,vec3 a,vec3 b,float r){vec3 pa=p-a,ba=b-a;float h=clamp(dot(pa,ba)/dot(ba,ba),0.,1.);return length(pa-ba*h)-r;}
float bx(vec3 p,vec3 b,float r){vec3 q=abs(p)-b;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;}
float cyl(vec2 k,float r,float h,float e){vec2 d=vec2(k.x-r,k.y-h)+e;return min(max(d.x,d.y),0.)+length(max(d,0.))-e;}
mat3 ax;float mat;
float arm(vec3 p){vec3 q=(p-tip)*ax;                                   // x along the arm from the stylus to the pivot
 float L=distance(tip.xz,piv.xz),d=cap(p,tip+ax[0]*.165+vec3(0,.066,0),piv+vec3(0,.03,0),.0135);mat=0.;
 float s=cap(q,vec3(.150,.066,0),vec3(.19,.066,0),.0155);if(s<d){d=s;mat=3.;}
 s=bx(q-vec3(.083,.067,0),vec3(.062,.0022,.0245-.006*clamp((q.x-.083)/.06,-1.,1.)),.0035);if(s<d){d=s;mat=1.;}
 s=bx(q-vec3(.060,.040,0),vec3(.034,.0185,.0195),.003);if(s<d){d=s;mat=2.;}
 s=bx(q-vec3(.036,.026,0),vec3(.013,.009,.011),.003);if(s<d){d=s;mat=4.;}
 s=cap(q,vec3(.024,.016,0),vec3(.004,.002,0),.0022);if(s<d){d=s;mat=0.;}
 s=cap(q,vec3(.075,.069,.028),vec3(.055,.080,.078),.0024);if(s<d){d=s;mat=0.;}
 vec3 c=q-vec3(L,0,0);s=cyl(vec2(length(c.xz),abs(c.y+.055)),.082,.10,.006);if(s<d){d=s;mat=3.;}
 s=cyl(vec2(length(c.xz),abs(c.y-.062)),.040,.026,.005);if(s<d){d=s;mat=1.;}
 c=q-vec3(L+.20,piv.y+.03,0);s=cyl(vec2(length(c.yz),abs(c.x)),.060,.048,.006);if(s<d){d=s;mat=3.;}
 s=cap(q,vec3(L,piv.y+.03,0),vec3(L+.18,piv.y+.03,0),.015);if(s<d){d=s;mat=0.;}
 return d;}
vec2 hitb(vec3 o,vec3 d){vec3 lo=min(tip,piv)-vec3(.34,.0,.34),hi=max(tip,piv)+vec3(.34,.2,.34);lo.y=-.17;hi.y=.32;vec3 i=1./d,x=(lo-o)*i,y=(hi-o)*i,mn=min(x,y),mx=max(x,y);return vec2(max(max(mn.x,mn.y),mn.z),min(min(mx.x,mx.y),mx.z));}
float shade(vec3 p,vec3 l){vec2 b=hitb(p,l);if(b.y<max(b.x,0.))return 1.;float t=max(b.x,.006),s=1.;for(int i=0;i<40;i++){float d=arm(p+l*t);s=min(s,.5+.5*d/(.11*t+.003));if(s<=0.)break;t+=clamp(d*.8,.006,.10);if(t>b.y)break;}s=clamp(s,0.,1.);return s*s*(3.-2.*s);}
void main(){vec3 a=normalize(vec3(piv.x-tip.x,0,piv.z-tip.z));ax=mat3(a,vec3(0,1,0),vec3(-a.z,0,a.x));vec4 acc_=vec4(0);float sum=0.,px=1./res.y*fov;
 for(int n=0;n<ss;n++){vec3 d;ray(gl_FragCoord.xy+jit(n,ss),d);float t=-cam.y/d.y;vec3 p=cam+d*t;float R=length(p.xz),hit=R<1.?t:1e9;if(R>=1.){float t2=(-.035-cam.y)/d.y;vec3 p2=cam+d*t2;hit=length(p2.xz)<1.075?t2:(-.17-cam.y)/d.y;p=cam+d*hit;}
  sum+=n<4?.25*shade(p+vec3(0,.0005,0),normalize(vec3(-.35,1.2,-1.1))):0.;
  vec2 b=hitb(cam,d);if(b.y<max(b.x,0.))continue;float s=max(b.x,0.);bool ok=false;for(int k=0;k<110;k++){float D=arm(cam+d*s);if(D<px*s*.35){ok=true;break;}s+=D*.94;if(s>min(b.y,hit))break;}if(!ok)continue;
  vec3 P=cam+d*s,V=-d;vec2 h=vec2(.0007,0);float m0=arm(P);float M=mat;vec3 N=normalize(vec3(arm(P+h.xyy),arm(P+h.yxy),arm(P+h.yyx))-m0),rf=reflect(d,N);float F=pow(1.-max(dot(N,V),0.),5.);vec3 m;
  vec3 sp=key*pow(max(dot(rf,normalize(vec3(-.4,1.1,-1.2))),0.),40.);
  if(M<.5)m=vec3(.075)+room(rf)*.95+key*.10*max(N.y,0.)+sp*1.1;else if(M<1.5)m=vec3(.03)+room(rf)*(.16+.5*F)+key*.085*max(N.y,0.)+sp*.25;else if(M<2.5)m=vec3(.006)+room(rf)*(.04+.4*F)+sp*.05;else if(M<3.5)m=vec3(.018)+room(rf)*.22+key*.03*max(N.y,0.)+sp*.18;else m=acc*(.10+.10*lvl)+room(rf)*(.05+.4*F)+key*.05*max(N.y,0.);
  m+=acc*(.012+.035*lvl)*max(dot(N,normalize(vec3(.9,.3,.2))),0.);m*=.4+.6*smoothstep(-.17,.02,P.y);acc_+=vec4(m,1.);}
 acc_/=float(ss);O=vec4(sqrt(acc_.rgb/4.),acc_.a);S=vec4(sum/min(1.,float(ss)*.25),0,0,1);}`;
const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o};
const link=fs=>{const p=gl.createProgram();gl.attachShader(p,sh(gl.VERTEX_SHADER,VS));gl.attachShader(p,sh(gl.FRAGMENT_SHADER,fs));gl.bindAttribLocation(p,0,'p');gl.linkProgram(p);const u={};return{p,u:n=>n in u?u[n]:u[n]=gl.getUniformLocation(p,n)}};
let A,M,fb,tex,half,aniso;const smooth=(min,mag)=>{for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(gl.TEXTURE_2D,k,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,min);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,mag)};
const init=()=>{half=gl.getExtension('EXT_color_buffer_float')||gl.getExtension('EXT_color_buffer_half_float');aniso=gl.getExtension('EXT_texture_filter_anisotropic');M=link(FS);A=link(AS);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
 tex=[0,1,2,3,4].map(i=>{const t=gl.createTexture();gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,t);i<2||i>3?smooth(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR):smooth(gl.NEAREST,gl.NEAREST);return t});if(aniso){gl.activeTexture(gl.TEXTURE1);gl.texParameterf(gl.TEXTURE_2D,aniso.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(16,gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)))}fb=gl.createFramebuffer();size=''};let size='';init();
const V={cam:[-.35,1.75,2.35],look:[0,-.05,0],shift:[.32,.06],fov:.62,...opt};
/* the song: loudness, lows, is it a drop, gap between parts */
V.song=(D,title,info,side='A')=>{const W=1024,d=new Uint8Array(W*4),avg=(a,k)=>{let v=0,n=0;for(let j=Math.max(0,k-5);j<Math.min(a.length,k+6);j++){v+=a[j];n++}return v/n},at=t=>D.sections.find(s=>t<s.end)||D.sections[D.sections.length-1];for(let i=0;i<W;i++){const t=i/W*D.duration,s=at(t),k=Math.min(D.amp.length-1,Math.floor(i/W*D.amp.length)),e=Math.min(...D.sections.slice(1).map(q=>Math.abs(q.start-t)),99)/D.duration*W;d.set([Math.min(255,avg(D.amp,k)*.45+avg(D.low,k)*.75),D.low[k],s.label==='Drop'?255:0,e<2.2?255:0],i*4)}
 gl.activeTexture(gl.TEXTURE0);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,W,1,0,gl.RGBA,gl.UNSIGNED_BYTE,d);gl.generateMipmap(gl.TEXTURE_2D);if(title!==null)V.label(title,info,side)};
/* optional: the colour of every moment, [r,g,b] 0..255 */
V.paint=a=>{const W=1024,d=new Uint8Array(W*4),n=a.length;for(let i=0;i<W;i++)d.set([...a[Math.min(n-1,Math.floor(i/W*n))],255],i*4);gl.activeTexture(gl.TEXTURE4);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,W,1,0,gl.RGBA,gl.UNSIGNED_BYTE,d);gl.generateMipmap(gl.TEXTURE_2D);V.colour=true};
V.label=(title,info,side)=>V.stick(VinylPaper(title,info,side,opt.font));
V.stick=c=>{old={};gl.activeTexture(gl.TEXTURE1);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,c);gl.generateMipmap(gl.TEXTURE_2D)};
/* pixels and samples: full sharpness, and less only if this computer really can't keep up. A still picture always gets the best */
const STEPS=[[2,3],[2,2],[1.6,2],[1.35,2],[1.1,2],[1,1]];let at=1,old={},lost=false,gauge=[],before=0,fixed=false;
cv.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true});cv.addEventListener('webglcontextrestored',()=>{lost=false;init();V.again?.()});
V.draw=s=>{if(lost)return;const dp=devicePixelRatio||1,[lim,ns]=s.best?[2,opt.best||8]:STEPS[at],k=Math.min(lim,dp),w=Math.round(cv.clientWidth*k),h=Math.round(cv.clientHeight*k);if(!w||!h)return;if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 if(size!==w+'x'+h){size=w+'x'+h;old={};for(const i of [2,3]){gl.activeTexture(gl.TEXTURE0+i);half?gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA16F,w,h,0,gl.RGBA,gl.HALF_FLOAT,null):gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null)}}
 const P=V.arm||[1.36,.10,.10],Rr=.955-(.955-.385)*(s.pos||0),D=Math.hypot(P[0],P[2]),Lg=P[3]||D*.985,c=(D*D+Lg*Lg-Rr*Rr)/(2*D*Lg),b=Math.atan2(-P[2],-P[0])-Math.acos(Math.max(-1,Math.min(1,c))),tp=[P[0]+Math.cos(b)*Lg,.002,P[2]+Math.sin(b)*Lg],lv=s.lvl??.4,acc=s.acc||[1,.2,.1];
 const set=(X,n)=>{const U=X.u;gl.useProgram(X.p);gl.viewport(0,0,w,h);gl.uniform1i(U('song'),0);gl.uniform1i(U('lab'),1);gl.uniform2f(U('res'),w,h);gl.uniform2f(U('shift'),...V.shift);gl.uniform1f(U('fov'),V.fov);gl.uniform3f(U('cam'),...V.cam);gl.uniform3f(U('look'),...V.look);gl.uniform3f(U('tip'),...tp);gl.uniform3f(U('piv'),P[0],P[1],P[2]);gl.uniform3f(U('key'),...(s.key||[1,.965,.925]));gl.uniform3f(U('acc'),...acc);gl.uniform1f(U('turn'),(s.turn||0)*Math.PI/180);gl.uniform1f(U('lvl'),lv);gl.uniform1f(U('beat'),s.beat||0);gl.uniform1f(U('seed'),0);gl.uniform1f(U('fade'),s.fade??1);gl.uniform1i(U('ss'),n)};
 const moved=Math.hypot(tp[0]-(old.t?.[0]??9),tp[2]-(old.t?.[2]??9))*h*.7,look=V.shift+V.fov+acc.map(v=>v.toFixed(2));
 if(moved>.3||Math.abs(lv-(old.l??9))>.06||old.k!==look||(s.best&&!old.best)){old={t:tp,l:lv,k:look,best:s.best};gl.bindFramebuffer(gl.FRAMEBUFFER,fb);[2,3].forEach((i,j)=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,null);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+j,gl.TEXTURE_2D,tex[i],0)});gl.drawBuffers([gl.COLOR_ATTACHMENT0,gl.COLOR_ATTACHMENT1]);set(A,s.best?16:6);gl.drawArrays(gl.TRIANGLES,0,3);gl.bindFramebuffer(gl.FRAMEBUFFER,null);[2,3].forEach(i=>{gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,tex[i])})}
 set(M,ns);gl.uniform1i(M.u('armT'),2);gl.uniform1i(M.u('shT'),3);gl.uniform1i(M.u('colT'),4);gl.uniform1f(M.u('colA'),V.colour?.62:0);gl.drawArrays(gl.TRIANGLES,0,3)};
/* Called for every frame while it spins. One step down if frames come late; back up for good if that didn't help (a screen capped at 30, say) */
V.pace=dt=>{if(fixed||dt>.25)return;gauge.push(dt);if(gauge.length<45)return;const m=gauge.sort((a,b)=>a-b)[22];gauge=[];if(before&&m>before*.88){at=Math.max(0,at-1);fixed=true;return}before=0;if(m>.024&&at<STEPS.length-1){before=m;at++}};
return V}
/* the paper in the middle, upside down as the graphics card wants it */
function VinylPaper(title,info,side,font){const n=1024,c=document.createElement('canvas');c.width=c.height=n*2;const g=c.getContext('2d');g.scale(2,2);const F=font||'sans-serif',m=n/2;g.fillStyle='#efeeec';g.fillRect(0,0,n,n);g.fillStyle='#17130f';g.textAlign='center';
 let z=92;const words=title.split(' ');const wrap=()=>{g.font=`600 ${z}px ${F}`;const L=[''];for(const w of words){const x=(L.at(-1)+' '+w).trim();if(g.measureText(x).width>620&&L.at(-1))L.push(w);else L[L.length-1]=x}return L};let L=wrap();while((L.length>2||Math.max(...L.map(l=>g.measureText(l).width))>640)&&z>34){z-=6;L=wrap()}L=L.slice(0,2);g.letterSpacing=`${-z*.03}px`;L.forEach((l,i)=>g.fillText(l,m,m-150-(L.length-1-i)*z*1.02));g.letterSpacing='0px';
 g.font=`500 32px ${F}`;g.fillText(info,m,m+222);g.font=`500 26px ${F}`;g.fillText('33⅓ rpm',m,m+268);g.textAlign='left';g.font=`600 132px ${F}`;g.fillText(side,m-400,m+48);g.textAlign='right';g.font=`500 26px ${F}`;g.fillText('Stereo',m+396,m+10);
 g.fillStyle='#17130f';g.fillRect(m-300,m-120,600,3);for(let i=0;i<8;i++){g.globalAlpha=i===3?1:.22;if(i===3)g.fillStyle='#e5301f';else g.fillStyle='#17130f';g.beginPath();g.roundRect(m-76+(i%4)*40,m+318+(i>>2)*40,32,32,6);g.fill()}g.globalAlpha=1;
 const u=document.createElement('canvas');u.width=u.height=n*2;const f=u.getContext('2d');f.translate(0,n*2);f.scale(1,-1);f.drawImage(c,0,0);return u}
/* The record on a thread of its own: however long a picture takes, a click on a pad never waits for it.
   Same use as Vinyl(). Where that isn't possible it is drawn the ordinary way. */
function Deck(cv,opt={}){
 const V={shift:[.32,.06],fov:.62,arm:null,colour:false,shown:0};let W=null,own=null,busy=false,next=null,song=null,paint=null,paper=null,dead=false,go=false;
 const here=()=>{if(own||dead)return;try{own=Vinyl(cv,opt)}catch(e){console.warn(e)}if(!own){dead=true;cv.style.visibility='hidden';return}own.again=()=>all();all()};
 const all=()=>{if(paint)V.paint(paint);if(song)V.song(...song)};
 const send=s=>{busy=true;W.postMessage({t:'draw',s,go,shift:V.shift,fov:V.fov,arm:V.arm,colour:V.colour,w:cv.clientWidth,h:cv.clientHeight,dp:devicePixelRatio||1});go=false};
 V.paint=a=>{paint=a;V.colour=true;if(own)own.paint(a);else if(W?.ready)W.postMessage({t:'paint',a})};
 V.song=(...a)=>{song=a;if(own)return own.song(...a);if(!W?.ready)return;const[D,title,info,side='A']=a,me=paper=VinylPaper(title,info,side,opt.font);
  W.postMessage({t:'song',D:{duration:D.duration,sections:D.sections,amp:Uint8Array.from(D.amp),low:Uint8Array.from(D.low)}});createImageBitmap(me).then(b=>me===paper&&W.postMessage({t:'paper',b},[b]))};
 V.draw=s=>{if(own){own.shift=V.shift;own.fov=V.fov;own.arm=V.arm;own.colour=V.colour;own.draw(s);V.shown++}else if(W?.ready)busy?next=s:send(s);else next=s};
 V.pace=dt=>{own?own.pace(dt):go=true};
 const inside=()=>{let V,cv,st,due=false,last=0,kept={};const put=k=>{const m=kept[k];if(!V||!m)return;if(k==='song')V.song(m.D,null);if(k==='paint')V.paint(m.a);if(k==='paper')V.stick(m.b)};
  const show=()=>{due=false;const m=st;if(!V||!m)return;self.devicePixelRatio=m.dp;size=[m.w,m.h];V.shift=m.shift;V.fov=m.fov;V.arm=m.arm;V.colour=m.colour;const n=performance.now();V.draw(m.s);if(m.go&&last)V.pace((n-last)/1000);last=m.go?n:0;postMessage('drawn')};let size=[0,0];
  onmessage=e=>{const m=e.data;if(m.t==='init'){cv=m.cv;Object.defineProperties(cv,{clientWidth:{get:()=>size[0]},clientHeight:{get:()=>size[1]}});try{V=Vinyl(cv,m.opt)}catch(x){console.warn(x)}if(V)V.again=()=>{['paint','song','paper'].forEach(put);show()};return}
   if(m.t==='draw'){st=m;if(!due){due=true;self.requestAnimationFrame?requestAnimationFrame(show):setTimeout(show,0)}return}kept[m.t]=m;put(m.t);if(st&&!due){due=true;setTimeout(show,0)}};
  let ok=false;try{ok=!!new OffscreenCanvas(1,1).getContext('webgl2')}catch{}postMessage(ok?'hi':'no')};
 try{if(!cv.transferControlToOffscreen||opt.here)throw 0;const u=URL.createObjectURL(new Blob([`${Vinyl};(${inside})()`],{type:'text/javascript'})),w=new Worker(u);let wait=setTimeout(()=>{w.terminate();here()},2500);
  w.onerror=e=>{if(!w.ready){clearTimeout(wait);w.terminate();here()}};
  w.onmessage=e=>{if(e.data==='no'){clearTimeout(wait);w.terminate();return here()}
   if(e.data==='hi'){clearTimeout(wait);URL.revokeObjectURL(u);const o=cv.transferControlToOffscreen();w.ready=true;W=w;w.postMessage({t:'init',cv:o,opt},[o]);all();if(next){const s=next;next=null;send(s)}return}
   if(e.data==='drawn'){busy=false;V.shown++;if(next){const s=next;next=null;send(s)}}}
 }catch{here()}
 V.thread=()=>!!W;return V}
