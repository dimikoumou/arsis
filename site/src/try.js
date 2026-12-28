
/* your own songs: decoded here, analysed in the worker above, never sent anywhere */
const MAX=__FREE__,KEY='pads',mem=(()=>{try{return JSON.parse(localStorage[KEY])}catch{return{}}})();mem.used??=[];mem.ledger??={};
const keep=()=>{try{localStorage[KEY]=JSON.stringify(mem)}catch{}};
let W=null,wid=0,jobs={},coll=null,rows=[],busy=0;
function engine(){if(W)return;W=new Worker('engine.js',{type:'module'});W.onmessage=({data:m})=>{if('ready' in m){if(!m.ready)dead(m.error);return}const j=jobs[m.id];delete jobs[m.id];if(j)m.error?j[1](Error(m.error)):j[0](m.r)};W.onerror=e=>dead(e.message)}
function dead(e){console.error(e);W?.terminate();W=null;for(const j of Object.values(jobs))j[1](Error('load'));jobs={}}
const ask=(f,a,move=[])=>new Promise((ok,no)=>{engine();const id=++wid;jobs[id]=[ok,no];W.postMessage({id,f,a},move)});
const tally=what=>fetch('/',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({'form-name':'count',what})}).catch(()=>{});
const nfc=s=>s.normalize('NFC').toLowerCase(),isXml=f=>/\.xml$/i.test(f.name),isSong=f=>/\.(mp3|wav|aiff?|flac|m4a|aac|mp4|ogg)$/i.test(f.name)||f.type.startsWith('audio/');
/* most browsers can't read AIFF, which rekordbox users have plenty of */
function aiff(b){const v=new DataView(b),id=o=>String.fromCharCode(v.getUint8(o),v.getUint8(o+1),v.getUint8(o+2),v.getUint8(o+3));if(b.byteLength<12||id(0)!=='FORM'||!id(8).startsWith('AIF'))return null;let o=12,ch,n,bits,rate,little=false,at;
 while(o+8<=b.byteLength){const k=id(o),len=v.getUint32(o+4),p=o+8;if(k==='COMM'){ch=v.getUint16(p);n=v.getUint32(p+2);bits=v.getUint16(p+6);rate=v.getUint32(p+10)/2**(16414-(v.getUint16(p+8)&32767));if(len>18){const t=id(p+18);if(t==='sowt')little=true;else if(t!=='NONE'&&t!=='twos')return null}}else if(k==='SSND')at=p+8+v.getUint32(p);o=p+len+(len&1)}
 if(!ch||!at||![16,24,32].includes(bits))return null;const B=bits/8;n=Math.min(n,Math.floor((b.byteLength-at)/B/ch));const out=ctx.createBuffer(ch,n,Math.round(rate));
 for(let c=0;c<ch;c++){const d=out.getChannelData(c);for(let i=0,q=at+c*B;i<n;i++,q+=B*ch)d[i]=bits===16?v.getInt16(q,little)/32768:bits===24?(little?v.getUint8(q)|v.getUint8(q+1)<<8|v.getInt8(q+2)<<16:v.getInt8(q)<<16|v.getUint8(q+1)<<8|v.getUint8(q+2))/8388608:v.getInt32(q,little)/2147483648}return out}
async function decode(f){ctx??=new(window.AudioContext||webkitAudioContext)();const b=await f.arrayBuffer();return aiff(b)||await ctx.decodeAudioData(b)}
async function mono(a){const R=22050,o=new OfflineAudioContext(1,Math.ceil(a.duration*R),R),s=o.createBufferSource();s.buffer=a;s.connect(o.destination);s.start();return(await o.startRendering()).getChannelData(0)}
const why=e=>/Python|memory|allocation/i.test(e.message)?'That one was too much for the browser. Try a shorter song.':e.message==='load'?'The analysis couldn’t load. Check your connection and try again.':'Your browser can’t read this file. Try an mp3 or wav.';
/* one song into the record at the top */
async function one(f){if(busy)return hint('One moment, still listening.');busy=1;scrollTo({top:0,behavior:still?'auto':'smooth'});if(on)pause();document.body.classList.add('wait');
 const t=performance.now(),say=setInterval(()=>hint(performance.now()-t<4000?`Opening ${f.name}`:'Listening for the drop. The first song takes longest.'),400);hint(`Opening ${f.name}`);
 try{const a=await decode(f);if(a.duration>900)throw Object.assign(Error(),{say:'That’s longer than 15 minutes. Try a single track.'});const y=await mono(a),d=await ask('song',[y,f.name.replace(/\.[^.]+$/,'')],[y.buffer]);
  if(d.refused)throw Object.assign(Error(),{say:`No pads for this one: ${d.refused}.`});buf=a;D=d;pos=0;turn=0;shown='';fillPads();$('songname').textContent=d.name.replace(/ [([].*/,'').slice(0,40);$('songinfo').textContent=`${Math.round(d.bpm*10)/10} BPM`;size();document.body.classList.add('own');
  const u=d.flags.find(x=>/drop/i.test(x));clearInterval(say);hint(u?(u.startsWith('no clear')?'No clear drop in this song.':'Not sure about this drop. Have a listen.'):'Those are your pads. Press 4.');tally('song')}
 catch(e){clearInterval(say);hint(e.say||why(e))}finally{clearInterval(say);busy=0;document.body.classList.remove('wait')}}
/* a few songs into rekordbox */
const left=()=>MAX-mem.used.length,done=()=>rows.filter(r=>r.ok);
async function openXml(f){$('xs').textContent='Reading it';try{const t=await f.text();if(!t.includes('<DJ_PLAYLISTS'))throw 0;coll=await ask('collection',[t,JSON.stringify(mem.ledger)]);rows=[];$('xs').textContent=`${coll.length} tracks found.`;$('b2').disabled=false}
 catch(e){coll=null;$('b2').disabled=true;$('xs').textContent=e?.message==='load'?why(e):'That isn’t a rekordbox export. In rekordbox: File, Export Collection in xml format.'}draw()}
async function add(fs){const no=[];for(const f of fs){const c=coll.filter(t=>nfc(t.file)===nfc(f.name)),t=c.find(t=>t.size===f.size)||c[0];if(!t)no.push(f.name);else if(!rows.some(r=>r.path===t.path&&(r.ok||r.wait)))rows=rows.filter(r=>r.path!==t.path).concat({path:t.path,name:t.name,f,wait:1})}
 $('ys').textContent=no.length?`${no.length===1?`“${no[0]}” isn’t`:`${no.length} of these aren’t`} in your export. Add ${no.length===1?'it':'them'} to rekordbox and export again.`:'';draw();if(!busy)work()}
async function work(){busy=1;for(let r;r=rows.find(r=>r.wait);){if(!mem.used.includes(r.path)&&left()<=0){rows.filter(r=>r.wait).forEach(r=>{r.wait=0;r.say='Over the free limit'});break}
  r.say='Listening';draw();try{const y=await mono(await decode(r.f)),d=await ask('track',[y,r.path],[y.buffer]);if(d.refused)r.say=d.refused;else{r.ok=1;r.d=d;r.say=d.flags.length?'Have a listen first':'Ready';if(!mem.used.includes(r.path)){mem.used.push(r.path);keep()}tally('track')}}catch(e){r.say=why(e)}r.wait=0;r.f=null;draw()}busy=0;draw()}
function draw(){const n=done().length;$('mine').replaceChildren(...rows.map(r=>{const e=document.createElement('div');e.className='song';e.innerHTML='<div><h3></h3></div><div class="bar" aria-hidden="true"></div><p></p>';e.querySelector('h3').textContent=r.name;e.querySelector('p').textContent=r.say||'Waiting';let first=0;if(r.d)e.querySelector('.bar').innerHTML=r.d.sections.map(s=>`<i class="${s.label==='Drop'&&!first++?'d':''}" style="flex:${s.end-s.start};--c:${C[s.label]||C.Groove}"></i>`).join('');return e}));
 $('b3').disabled=!n||rows.some(r=>r.wait);$('b3').textContent=n?`Get the file for ${n} ${n===1?'song':'songs'}`:'Get the file';$('free').textContent=left()>0?`${left()} of ${MAX} free songs left.`:`That was all ${MAX} free songs.`;$('more').hidden=left()>0}
$('b1').onclick=()=>$('fx').click();$('b2').onclick=()=>$('fs').click();$('own').onclick=()=>$('fo').click();
$('fx').onchange=e=>{e.target.files[0]&&openXml(e.target.files[0]);e.target.value=''};$('fs').onchange=e=>{const f=[...e.target.files];e.target.value='';add(f)};$('fo').onchange=e=>{const f=e.target.files[0];e.target.value='';f&&one(f)};
$('b3').onclick=async()=>{try{const r=await ask('export',[]);for(const p in r.ledger)mem.ledger[p]=[...(mem.ledger[p]||[]),...r.ledger[p]];keep();const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([r.xml],{type:'text/xml'}));a.download='__NAME__.xml';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),6e4);$('imp').hidden=false;$('imp').scrollIntoView({block:'nearest'});tally('file')}catch(e){$('ys').textContent=why(e)}};
let over=0;addEventListener('dragenter',e=>{if([...e.dataTransfer.types].includes('Files')&&!over++)document.body.classList.add('drop')});addEventListener('dragleave',()=>{if(over&&!--over)document.body.classList.remove('drop')});addEventListener('dragover',e=>e.preventDefault());
addEventListener('drop',e=>{e.preventDefault();over=0;document.body.classList.remove('drop');const f=[...e.dataTransfer.files],x=f.find(isXml),s=f.filter(isSong);if(x)openXml(x).then(()=>coll&&s.length&&add(s));else if(!s.length)hint('Drop a song here: mp3, wav, aiff, flac or m4a.');else if(coll)add(s);else one(s[0])});
for(const b of ['own','b1'])$(b).addEventListener('pointerenter',engine,{once:true});draw();
