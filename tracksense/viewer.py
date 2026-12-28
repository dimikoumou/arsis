"""Standalone HTML player for one analysis: overview waveform coloured by section, scrolling 3-band zoom
waveform (rekordbox-style), playhead, hot-cue pads. Plays the audio file from disk (relative path)."""
from __future__ import annotations

import json
import os

import librosa
import numpy as np

from .analysis import SR, N_FFT, Analysis
from .rekordbox import COLORS

PPS = 100  # waveform points per second


def _peaks(path: str) -> dict:
    y, _ = librosa.load(path, sr=SR, mono=True)
    hop = SR // PPS
    n = len(y) // hop
    amp = np.abs(y[: n * hop]).reshape(n, hop).max(axis=1)
    S = np.abs(librosa.stft(y, n_fft=N_FFT, hop_length=hop))[:, :n] ** 2
    f = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    bands = [S[(f >= lo) & (f < hi)].sum(axis=0) for lo, hi in [(20, 200), (200, 2500), (2500, 11000)]]
    tot = sum(bands) + 1e-12
    q = lambda v: np.clip(np.round(v * 255), 0, 255).astype(int).tolist()
    amp = amp / (amp.max() + 1e-9)
    # each band's share of the amplitude, sqrt so quiet bands still show
    shares = [np.sqrt(b / tot) for b in bands]
    norm = sum(shares) + 1e-9
    return {"pps": PPS, "amp": q(amp), "low": q(amp * shares[0] / norm * 1.7),
            "mid": q(amp * shares[1] / norm * 1.7), "high": q(amp * shares[2] / norm * 1.7)}


def user_cues(rb) -> list[dict]:
    """The user's own rekordbox cues (hot cues with pad, memory cues without), for display."""
    out = []
    for m in (rb.user_marks if rb is not None else []):
        try:
            num, t = int(m.get("Num", "-1")), float(m.get("Start", "0"))
        except ValueError:
            continue
        col = "rgb(%s,%s,%s)" % (m.get("Red", "170"), m.get("Green", "170"), m.get("Blue", "180")) \
            if m.get("Red") is not None else "rgb(200,200,210)"
        out.append({"t": t, "name": m.get("Name", "") or "(no name)", "pad": num if 0 <= num < 8 else None,
                    "color": col})
    return out


def viewer_data(a: Analysis, audio_url: str, user: list[dict] | None = None) -> dict:
    return {
        "title": os.path.splitext(os.path.basename(a.path))[0],
        "audio": audio_url,
        "bpm": a.grid.bpm, "duration": a.duration, "bar": a.grid.bar_period,
        "barTimes": a.bar_times,
        "sections": [{"start": s.start, "end": s.end, "label": s.label, "bars": s.end_bar - s.start_bar}
                     for s in a.sections],
        "cues": [{"t": c.time, "name": c.name, "label": c.label, "pad": c.hot} for c in a.cues if c.hot is not None],
        "mem": [{"t": c.time, "name": c.name, "label": c.label} for c in a.cues if c.hot is None],
        "user": user or [],
        "colors": {k: "rgb(%d,%d,%d)" % v for k, v in COLORS.items()},
        "key": a.key, "camelot": a.camelot,
        "vocals": [{"start": v[2], "end": v[3]} for v in a.vocals],
        "wave": _peaks(a.path),
    }


def render(data: dict) -> str:
    """Page HTML for viewer data (also used by Studio to re-render saved pages with the current template)."""
    import html as _h
    js = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return TEMPLATE.replace("__TITLE__", _h.escape(data["title"])).replace("__DATA__", js)


def data_from_html(html: str) -> dict | None:
    """The data block of a saved page (any template version)."""
    k = html.find("const D = ")
    if k < 0:
        return None
    try:
        d, _ = json.JSONDecoder().raw_decode(html[k + 10:])
        return d
    except ValueError:
        return None


def write_viewer(a: Analysis, out_html: str, user: list[dict] | None = None) -> None:
    rel_audio = os.path.relpath(os.path.abspath(a.path), os.path.dirname(os.path.abspath(out_html)))
    data = viewer_data(a, rel_audio.replace(os.sep, "/"), user)
    with open(out_html, "w") as f:
        f.write(render(data))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>TrackSense · __TITLE__</title>
<style>
  :root { --bg:#0d0e11; --panel:#15171c; --line:#23262e; --ink:#e9eaee; --dim:#868a95; --faint:#4a4e58; }
  * { box-sizing:border-box }
  html,body { height:100% }
  body { margin:0; background:var(--bg); color:var(--ink); font:13px/1.4 -apple-system,system-ui,sans-serif;
         -webkit-user-select:none; user-select:none }
  header { display:flex; align-items:center; gap:16px; padding:16px 24px 12px; border-bottom:1px solid var(--line) }
  header h1 { font-size:16px; margin:0; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis }
  .meta { color:var(--dim); font-variant-numeric:tabular-nums; white-space:nowrap }
  #now { margin-left:auto; font-size:13px; font-weight:700; letter-spacing:.06em; text-transform:uppercase;
         padding:4px 10px; border-radius:4px; background:#1c1f25; white-space:nowrap }
  .wrap { padding:14px 24px 24px }
  .cv { position:relative; border-radius:6px; background:var(--panel); overflow:hidden }
  .cv canvas { display:block; width:100%; height:100% }
  #zoomBox { height:170px }
  #overBox { height:78px; margin-top:10px; cursor:pointer }
  #head { position:absolute; top:0; bottom:0; width:2px; margin-left:-1px; background:#fff;
          box-shadow:0 0 6px rgba(255,255,255,.6); pointer-events:none; will-change:transform }
  #labels { position:relative; height:18px; margin-top:4px }
  #labels div { position:absolute; font-size:10.5px; white-space:nowrap; overflow:hidden; padding-left:4px;
                border-left:1px solid var(--line); text-overflow:clip }
  .legend { display:flex; flex-wrap:wrap; gap:14px; margin-top:8px; color:var(--dim); font-size:11px }
  .legend span { display:inline-flex; align-items:center; gap:5px }
  .legend i { width:10px; height:10px; border-radius:2px; display:inline-block }
  .legend i.ring { background:transparent!important; border:2px solid #ccc }
  .controls { display:flex; gap:12px; align-items:center; margin:16px 0 12px }
  button { font:inherit }
  #play { background:#2a6df4; color:#fff; border:none; border-radius:6px; padding:8px 18px; font-weight:600; cursor:pointer; min-width:96px }
  #play:hover { background:#3a7bff }
  #pos { font-size:15px; color:var(--ink); font-weight:600 }
  #pads { display:grid; grid-template-columns:repeat(8,1fr); gap:8px }
  .pad { height:60px; border-radius:6px; border:none; color:#fff; font-weight:700; text-align:left; padding:7px 10px;
         display:flex; flex-direction:column; justify-content:space-between; cursor:pointer; position:relative }
  .pad:active { filter:brightness(1.25) }
  .pad small { font-weight:500; font-size:11px; opacity:.92; white-space:nowrap; overflow:hidden; text-overflow:ellipsis }
  .pad .who { position:absolute; top:7px; right:9px; font-size:9.5px; font-weight:700; letter-spacing:.06em; opacity:.85 }
  .pad.user { background:#1b1d22; border:2px solid; }
  .pad.empty { background:#17191d; color:var(--faint); cursor:default; border:1px dashed #2a2d34 }
  .hint { color:var(--dim); font-size:11.5px; margin-top:12px }
</style></head><body>
<header><h1>__TITLE__</h1><span class="meta" id="meta"></span><span id="now"></span></header>
<div class="wrap">
  <div class="cv" id="zoomBox"><canvas id="zoom"></canvas></div>
  <div class="cv" id="overBox"><canvas id="over"></canvas><div id="head"></div></div>
  <div id="labels"></div>
  <div class="legend" id="legend"></div>
  <div class="controls">
    <button id="play">▶ Play</button>
    <span class="meta" id="pos">0:00.0</span>
    <span class="meta">bar <b id="barno">–</b> · phrase beat <b id="phr">–</b></span>
  </div>
  <div id="pads"></div>
  <div class="hint">Space: play / pause · keys 1–8: pads A–H · click or drag the overview to seek ·
    filled pads = TrackSense · outlined pads = your own cues (never changed) · ▾ marks = memory cues</div>
  <audio id="au" preload="auto"></audio>
</div>
<script>
const D = __DATA__;
const $ = id => document.getElementById(id);
const au = $('au'); au.src = D.audio.startsWith('/') ? D.audio : encodeURI(D.audio);
const W = D.wave, pps = W.pps, N = W.amp.length, L = 'ABCDEFGH';
const U = D.user || [], MEM = D.mem || [];
const DPR = Math.min(2, window.devicePixelRatio || 1);
$('meta').textContent = `${D.bpm.toFixed(2)} BPM` + (D.key ? ` · ${D.key} (${D.camelot})` : '') + ` · ${D.sections.length} sections`;
const fmt = t => `${Math.floor(t/60)}:${(t%60).toFixed(1).padStart(4,'0')}`;
const col = l => D.colors[l] || '#999';
const secAt = t => D.sections.find(s => t >= s.start && t < s.end) || (t < D.sections[0].start ? D.sections[0] : D.sections[D.sections.length-1]);
const vocAt = t => D.vocals.some(v => t >= v.start && t < v.end);
function barAt(t){ let lo=0, hi=D.barTimes.length-1, r=-1; while(lo<=hi){ const m=(lo+hi)>>1; if(D.barTimes[m]<=t){r=m;lo=m+1}else hi=m-1 } return r; }
function fit(c){ const r=c.getBoundingClientRect(); c.width=Math.round(r.width*DPR); c.height=Math.round(r.height*DPR); return c.getContext('2d'); }

// ---------- overview: waveform coloured by section, cue flags; drawn once ----------
function drawOver(){
  const c=$('over'), g=fit(c), w=c.width, h=c.height, pxs=w/D.duration, mid=h*0.56;
  const byCol = {};
  for (let x=0; x<w; x++){
    const t=x/pxs, i0=Math.floor(t*pps), i1=Math.max(i0+1, Math.floor((x+1)/pxs*pps));
    let m=0; for (let i=i0;i<i1&&i<N;i++) if (W.amp[i]>m) m=W.amp[i];
    const k=col(secAt(t).label); (byCol[k] ||= []).push(x, m);
  }
  for (const k in byCol){ g.fillStyle=k; g.beginPath(); const a=byCol[k];
    for (let j=0;j<a.length;j+=2){ const v=a[j+1]/255*h*0.40; g.rect(a[j], mid-v, 1, 2*v); } g.fill(); }
  // memory cues: small markers on top
  for (const m of MEM){ const x=m.t*pxs; g.fillStyle=col(m.label);
    g.beginPath(); g.moveTo(x-4*DPR,0); g.lineTo(x+4*DPR,0); g.lineTo(x,6*DPR); g.fill(); }
  for (const m of U.filter(u=>u.pad===null)){ const x=m.t*pxs; g.fillStyle=m.color;
    g.beginPath(); g.moveTo(x-4*DPR,0); g.lineTo(x+4*DPR,0); g.lineTo(x,6*DPR); g.fill(); }
  // hot cues: flags with the pad letter
  g.font=`bold ${10*DPR}px -apple-system,system-ui`; g.textBaseline='bottom';
  const flag=(t,letter,color)=>{ const x=t*pxs; g.fillStyle=color; g.fillRect(x,8*DPR,1.5*DPR,h-8*DPR);
    g.fillRect(x,h-13*DPR,13*DPR,13*DPR); g.fillStyle='#fff'; g.fillText(letter,x+3*DPR,h-1.5*DPR); };
  for (const q of D.cues) flag(q.t, L[q.pad], col(q.label));
  for (const q of U) if (q.pad!==null) flag(q.t, L[q.pad], q.color);
  const lab=$('labels'); lab.innerHTML='';
  for (const s of D.sections){ const d=document.createElement('div');
    d.style.left=(s.start/D.duration*100)+'%'; d.style.width=((s.end-s.start)/D.duration*100)+'%';
    d.textContent=`${s.label} ${s.bars}`; d.style.color=col(s.label); d.title=`${s.label} · ${s.bars} bars · ${fmt(s.start)}`; lab.appendChild(d); }
}

// ---------- zoom: rekordbox-style 3-band waveform, phrase band on top, centred playhead ----------
const SPAN = 10;   // seconds visible
let zg=null, zw=0, zh=0;
function drawZoom(t){
  const g=zg, w=zw, h=zh, t0=t-SPAN/2, pxs=w/SPAN, band=7*DPR, mid=band+(h-band)/2;
  g.clearRect(0,0,w,h);
  for (const s of D.sections){ const x0=(s.start-t0)*pxs, x1=(s.end-t0)*pxs; if (x1<0||x0>w) continue;
    g.fillStyle=col(s.label); g.fillRect(Math.max(0,x0), 0, Math.min(w,x1)-Math.max(0,x0)-1, band); }
  const b0=Math.max(0, barAt(t0)), b1=barAt(t0+SPAN);
  for (let k=b0;k<=b1;k++){ const x=(D.barTimes[k]-t0)*pxs; if (x<0) continue;
    g.fillStyle = k%8===0 ? 'rgba(255,255,255,.30)' : 'rgba(255,255,255,.09)'; g.fillRect(x,band,1,h-band); }
  const layers=[['low','#2c6bff',1.0],['mid','#ff9f2e',0.82],['high','#f3f3f3',0.55]];
  for (const [k,c,sc] of layers){ g.fillStyle=c; g.beginPath(); const arr=W[k];
    for (let x=0;x<w;x+=1){ const i=Math.floor((t0+x/pxs)*pps); if(i<0||i>=N) continue;
      const a=arr[i]/255*(h-band)*0.48*sc; if (a>0.3) g.rect(x,mid-a,1,2*a); }
    g.fill(); }
  g.font=`bold ${11*DPR}px -apple-system,system-ui`; g.textBaseline='top';
  const mark=(tc,text,color)=>{ const x=(tc-t0)*pxs; if (x<-200||x>w) return;
    g.fillStyle=color; g.fillRect(x-1,band,2.5*DPR,h-band);
    const tw=g.measureText(text).width+8*DPR; g.fillRect(x,band+2*DPR,tw,15*DPR);
    g.fillStyle='#fff'; g.fillText(text,x+4*DPR,band+4*DPR); };
  for (const m of MEM) mark(m.t, '▾ '+m.name, col(m.label));
  for (const q of D.cues) mark(q.t, L[q.pad]+'  '+q.name, col(q.label));
  for (const q of U) mark(q.t, (q.pad!==null?L[q.pad]+'  ':'▾ ')+q.name+' (yours)', q.color);
  g.fillStyle=col('Vocal');
  for (const v of D.vocals){ const x0=(v.start-t0)*pxs, x1=(v.end-t0)*pxs; if (x1<0||x0>w) continue;
    g.fillRect(Math.max(0,x0), h-4*DPR, Math.min(w,x1)-Math.max(0,x0), 4*DPR); }
  g.fillStyle='#ff3b3b'; g.fillRect(w/2-1*DPR,0,2*DPR,h);
}

// ---------- legend ----------
{ const used=[...new Set(D.sections.map(s=>s.label))];
  const items=used.map(l=>`<span><i style="background:${col(l)}"></i>${l}</span>`);
  if (D.vocals.length) items.push(`<span><i style="background:${col('Vocal')};height:4px"></i>vocals (strip at the bottom)</span>`);
  else items.push(`<span>no vocals found</span>`);
  if (U.length) items.push(`<span><i class="ring"></i>your own cues</span>`);
  $('legend').innerHTML=items.join(''); }

// ---------- pads ----------
function jump(t){ au.currentTime=t; au.play(); }
for (let p=0;p<8;p++){
  const c=D.cues.find(q=>q.pad===p), u=U.find(q=>q.pad===p), b=document.createElement('button');
  if (c){ b.className='pad'; b.style.background=col(c.label);
    b.innerHTML=`<span>${L[p]}</span><span class="who">TS</span><small>${c.name} · ${fmt(c.t)}</small>`; b.onclick=()=>jump(c.t); }
  else if (u){ b.className='pad user'; b.style.borderColor=u.color; b.style.color=u.color;
    b.innerHTML=`<span>${L[p]}</span><span class="who">YOURS</span><small style="color:#ddd">${u.name} · ${fmt(u.t)}</small>`; b.onclick=()=>jump(u.t); }
  else { b.className='pad empty'; b.innerHTML=`<span>${L[p]}</span><small>free</small>`; b.disabled=true; }
  $('pads').appendChild(b); }

// ---------- playback: redraw only while playing (or after a seek) ----------
let lastT=-1, raf=0;
function show(t){
  if (t===lastT) return; lastT=t;
  drawZoom(t);
  $('head').style.transform=`translateX(${t/D.duration*$('overBox').clientWidth}px)`;
  $('pos').textContent=fmt(t);
  const s=secAt(t), now=$('now'); now.textContent=s.label+(vocAt(t)?' · vocal':''); now.style.color=col(s.label);
  const k=barAt(t); $('barno').textContent=k>=0?k+1:'–';
  if (k>=0){ const beat=Math.floor((t-D.barTimes[k])/(D.bar/4))+1, s0=barAt(s.start+0.01);
    $('phr').textContent=`${k-s0+1}.${beat} / ${s.bars}`; } else $('phr').textContent='–';
}
function loop(){ show(au.currentTime||0); raf = au.paused ? 0 : requestAnimationFrame(loop); }
function kick(){ if (!raf) raf=requestAnimationFrame(loop); }
au.addEventListener('play', ()=>{ $('play').textContent='❚❚ Pause'; kick(); });
au.addEventListener('pause', ()=>{ $('play').textContent='▶ Play'; show(au.currentTime); });
au.addEventListener('seeked', ()=>{ lastT=-1; show(au.currentTime); });
$('play').onclick=()=> au.paused ? au.play() : au.pause();
let dragging=false;
const seek=e=>{ const r=$('overBox').getBoundingClientRect(); const t=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width))*D.duration;
  au.currentTime=t; lastT=-1; show(t); };
$('overBox').addEventListener('mousedown', e=>{ dragging=true; seek(e); });
addEventListener('mousemove', e=>{ if (dragging) seek(e); });
addEventListener('mouseup', ()=> dragging=false);
addEventListener('keydown', e=>{ if (e.code==='Space'){ e.preventDefault(); $('play').click(); }
  const n=parseInt(e.key); if (n>=1&&n<=8){ const c=D.cues.find(q=>q.pad===n-1)||U.find(q=>q.pad===n-1); if (c) jump(c.t); } });
function layout(){ const z=$('zoom'); zg=fit(z); zw=z.width; zh=z.height; drawOver(); lastT=-1; show(au.currentTime||0); }
let rt=0; addEventListener('resize', ()=>{ clearTimeout(rt); rt=setTimeout(layout,120); });
layout();
</script></body></html>
"""
