"""The one page of TrackSense Studio. Self-contained: inline CSS + JS, system fonts, no network."""

PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrackSense Studio</title>
<style>
:root{
  --bg:#0b0c0e; --bg2:#111215; --panel:#16171b; --panel2:#1c1d22; --row:#141519; --rowalt:#17181c;
  --line:#26272d; --line2:#30323a; --ink:#e7e8ea; --ink2:#b9bcc4; --dim:#7d818b; --faint:#555a64;
  --accent:#2f8fff; --accent2:#1f6fd6; --accentglow:rgba(47,143,255,.28);
  --ok:#35c46a; --warn:#f2a531; --bad:#ec4a52; --new:#8aa4c8; --absent:#5d6370;
  --mono:"SF Mono",ui-monospace,Menlo,monospace;
}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg);color:var(--ink);
  font:13px/1.35 -apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",sans-serif;
  -webkit-font-smoothing:antialiased;user-select:none;overflow:hidden}
button{font:inherit;color:inherit}
.app{display:grid;grid-template-rows:56px 1fr 26px;height:100vh}
/* ---------- top bar ---------- */
.top{display:flex;align-items:center;gap:14px;padding:0 16px;background:linear-gradient(#17181c,#111215);
  border-bottom:1px solid #000;box-shadow:0 1px 0 #24252b inset}
.logo{display:flex;align-items:center;gap:10px;min-width:216px}
.logo .mark{width:26px;height:26px;border-radius:7px;background:conic-gradient(from 200deg,#e62828,#e0641b,#aa72ff,#142aa0,#2f8fff,#e62828);
  box-shadow:0 0 0 1px #000,0 2px 10px rgba(47,143,255,.25);position:relative}
.logo .mark:after{content:"";position:absolute;inset:6px;border-radius:50%;background:#0b0c0e;box-shadow:0 0 0 2px #0b0c0e}
.logo b{font-weight:700;letter-spacing:.14em;font-size:12px}
.logo span{color:var(--dim);font-size:10px;letter-spacing:.2em;display:block;margin-top:1px}
.chip{display:flex;align-items:center;gap:8px;background:var(--panel);border:1px solid var(--line);border-radius:6px;
  padding:5px 10px;color:var(--ink2);font-size:12px;max-width:520px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chip .dot{width:7px;height:7px;border-radius:50%;flex:none}
.spacer{flex:1}
.btn{background:var(--panel2);border:1px solid var(--line2);border-radius:6px;padding:7px 13px;cursor:pointer;
  color:var(--ink);font-weight:500;transition:background .12s,border-color .12s}
.btn:hover{background:#24252b;border-color:#3a3c45}
.btn:disabled{opacity:.38;cursor:default}
.btn.ghost{background:transparent;border-color:transparent;color:var(--ink2)}
.btn.ghost:hover{background:var(--panel2);color:var(--ink)}
.btn.primary{background:linear-gradient(#3a97ff,#2176e6);border-color:#1b64c7;color:#fff;font-weight:600;
  padding:8px 18px;box-shadow:0 0 0 1px rgba(0,0,0,.4),0 4px 18px var(--accentglow)}
.btn.primary:hover{background:linear-gradient(#4aa1ff,#2a80ef)}
.btn.primary:disabled{box-shadow:none}
.btn .k{opacity:.7;margin-right:6px}
.iconbtn{width:32px;height:32px;display:grid;place-items:center;padding:0}
/* ---------- body ---------- */
.body{display:grid;grid-template-columns:232px 1fr;min-height:0}
.side{background:var(--bg2);border-right:1px solid #000;box-shadow:-1px 0 0 #1e1f24 inset;display:flex;flex-direction:column;min-height:0}
.side h4{margin:16px 16px 6px;font-size:10px;letter-spacing:.16em;color:var(--dim);font-weight:600}
.tree{overflow:auto;flex:1;padding-bottom:10px}
.node{display:flex;align-items:center;gap:9px;padding:6px 16px;cursor:pointer;color:var(--ink2);border-left:3px solid transparent}
.node:hover{background:#17181d;color:var(--ink)}
.node.sel{background:linear-gradient(90deg,rgba(47,143,255,.18),rgba(47,143,255,.04));color:#fff;border-left-color:var(--accent)}
.node svg{flex:none;opacity:.8}
.node .n{margin-left:auto;color:var(--faint);font:11px var(--mono)}
.sidefoot{border-top:1px solid var(--line);padding:10px 12px;display:grid;grid-template-columns:1fr 1fr;gap:6px}
.sidefoot .btn{font-size:11.5px;padding:6px 8px;text-align:left;color:var(--ink2)}
.main{display:flex;flex-direction:column;min-width:0;min-height:0}
/* checklist */
.checks{display:grid;grid-template-columns:1fr 1.3fr 1.1fr;gap:12px;padding:14px 16px;border-bottom:1px solid var(--line);background:var(--bg)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:12px 14px;display:flex;gap:12px;align-items:flex-start}
.card.warn{border-color:rgba(242,165,49,.45);background:linear-gradient(rgba(242,165,49,.07),var(--panel))}
.card.good{border-color:rgba(53,196,106,.35)}
.card h5{margin:0 0 3px;font-size:12.5px;font-weight:600}
.card p{margin:0;color:var(--dim);font-size:11.5px;line-height:1.45}
.card .big{font:600 12px var(--mono);color:var(--ink2)}
.tick{appearance:none;width:20px;height:20px;border-radius:5px;border:1.5px solid #4a4d57;background:#0f1013;flex:none;margin-top:1px;cursor:pointer;display:grid;place-items:center}
.tick:checked{background:var(--accent);border-color:var(--accent)}
.tick:checked:after{content:"";width:6px;height:10px;border:solid #fff;border-width:0 2px 2px 0;transform:rotate(45deg) translate(-1px,-1px)}
.badge{width:20px;height:20px;border-radius:50%;flex:none;display:grid;place-items:center;font-weight:700;font-size:12px;margin-top:1px}
.linkbtn{background:none;border:none;color:var(--accent);cursor:pointer;padding:0;font-size:11.5px}
/* table */
.tablewrap{flex:1;overflow:auto;min-height:0}
table{width:100%;border-collapse:separate;border-spacing:0}
thead th{position:sticky;top:0;z-index:2;background:#131418;border-bottom:1px solid #000;box-shadow:0 1px 0 #24252b;
  text-align:left;font-size:10.5px;letter-spacing:.1em;font-weight:600;color:var(--dim);padding:8px 10px;white-space:nowrap}
tbody tr{background:var(--row)}
tbody tr:nth-child(even){background:var(--rowalt)}
tbody tr:hover{background:#1d2028}
tbody td{padding:7px 10px;border-bottom:1px solid #0d0e10;white-space:nowrap;vertical-align:middle}
td.title{max-width:340px;overflow:hidden;text-overflow:ellipsis}
td.title b{font-weight:500}
td.title small{display:block;color:var(--dim);font-size:11.5px;overflow:hidden;text-overflow:ellipsis}
td.num{font:12px var(--mono);color:var(--ink2);text-align:right}
td.key{font:12px var(--mono);color:#6fd0b0}
.pill{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:600;padding:3px 8px 3px 7px;border-radius:20px;background:#1e2026;color:var(--ink2)}
.pill i{width:7px;height:7px;border-radius:50%;display:block}
.s-done i{background:var(--ok)} .s-flagged i{background:var(--warn)} .s-refused i,.s-failed i{background:var(--bad)}
.s-new i{background:var(--new)} .s-changed i{background:var(--accent)} .s-absent i{background:var(--absent)}
.s-flagged{color:#f7c77a} .s-refused,.s-failed{color:#f48a90} .s-absent{color:var(--dim)}
.strip{display:flex;height:12px;width:190px;border-radius:3px;overflow:hidden;background:#0c0d10;box-shadow:0 0 0 1px #000}
.strip span{height:100%;border-right:1px solid rgba(0,0,0,.55)}
.pads{display:grid;grid-template-columns:repeat(4,15px);gap:2px}
.pads span.free{background:repeating-linear-gradient(135deg,#0e0f12 0 3px,#1a1c21 3px 5px);color:#3a3d45}
.pads span{width:15px;height:11px;border-radius:2px;line-height:11px !important;background:#0e0f12;box-shadow:inset 0 0 0 1px #2c2e35;
  font:700 8.5px/15px var(--mono);text-align:center;color:#555}
.pads span.on{color:#fff;text-shadow:0 1px 1px rgba(0,0,0,.6);box-shadow:inset 0 0 0 1px rgba(255,255,255,.18)}
.play{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:#22252d;color:var(--ink);
  text-decoration:none;border:1px solid #333743}
.tabs{display:flex;background:#121318;border:1px solid var(--line2);border-radius:7px;padding:2px;margin:0 6px}
.tabs button{background:none;border:none;color:var(--dim);font:600 12px -apple-system,system-ui;padding:6px 14px;border-radius:5px;cursor:pointer}
.tabs button.on{background:#2a2d36;color:var(--ink)}
.tabs button span{color:var(--faint);font-weight:500;margin-left:3px}
.addbtn{background:#1d3b2a;color:#7fe0a6;border:1px solid #2c5a3f;border-radius:5px;padding:4px 9px;font:600 11px -apple-system,system-ui;cursor:pointer;white-space:nowrap;margin-right:6px}
.addbtn:hover{background:#25503a}
.inlib{color:#7fe0a6;font-size:11px;white-space:nowrap;margin-right:6px}
.app.testmode #c1,.app.testmode #c2,.app.testmode #xmlchip,.app.testmode #choosexml{display:none}
.app.testmode .side{opacity:.45}
.play:hover{background:var(--accent);border-color:var(--accent)}
.why{color:var(--dim);font-size:11.5px;max-width:240px;overflow:hidden;text-overflow:ellipsis}
td.why{width:100%;max-width:0}
.layout{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:6px 0 4px;max-width:440px}
.layout div{border-radius:6px;padding:7px 6px;background:#121317;border:1px solid var(--line2);text-align:center;font-size:11.5px;color:var(--ink2)}
.layout div b{display:block;font:700 10px var(--mono);color:var(--dim);margin-bottom:2px}
.layout div.free{background:repeating-linear-gradient(135deg,#101114 0 5px,#16181c 5px 9px);color:var(--dim)}
.pads span.user{color:#fff;opacity:.55;box-shadow:inset 0 0 0 1px rgba(255,255,255,.5)}
input[type=checkbox]#redoall{width:15px;height:15px}
.empty{padding:60px;text-align:center;color:var(--dim)}
/* run drawer */
.drawer{position:fixed;top:56px;right:0;bottom:26px;width:400px;background:var(--panel);border-left:1px solid #000;
  box-shadow:-20px 0 40px rgba(0,0,0,.45);transform:translateX(105%);transition:transform .22s ease;display:flex;flex-direction:column;z-index:20}
.drawer.open{transform:none}
.drawer header{padding:14px 16px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:10px}
.drawer header h3{margin:0;font-size:14px}
.bar{height:4px;background:#0c0d10;border-radius:4px;overflow:hidden;margin:0 16px 10px}
.bar div{height:100%;background:linear-gradient(90deg,#2f8fff,#7cc0ff);width:0;transition:width .3s}
.events{flex:1;overflow:auto;padding:4px 10px 12px}
.ev{display:flex;gap:9px;padding:6px 6px;border-radius:6px;align-items:flex-start}
.ev:hover{background:#1b1d23}
.ev .nm{font-weight:500}
.ev .w{color:var(--dim);font-size:11.5px;white-space:normal}
.spin{width:12px;height:12px;border:2px solid #2f8fff55;border-top-color:#2f8fff;border-radius:50%;animation:sp .8s linear infinite;flex:none;margin-top:2px}
@keyframes sp{to{transform:rotate(360deg)}}
.sum{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;padding:12px 16px}
.sum div{background:#121317;border:1px solid var(--line);border-radius:8px;padding:9px 10px}
.sum b{display:block;font:600 20px var(--mono)}
.sum span{font-size:10.5px;color:var(--dim);letter-spacing:.08em}
.steps{margin:0 16px 14px;padding:12px 14px 12px 32px;background:#121317;border:1px solid var(--line);border-radius:8px;color:var(--ink2);line-height:1.7}
.steps li::marker{color:var(--accent);font-weight:700}
.steps b{color:var(--ink)}
.steps code{font:11px var(--mono);background:#0b0c0e;padding:1px 5px;border-radius:4px;color:#9cc7ff;user-select:text;word-break:break-all}
.note{margin:0 16px 12px;color:var(--dim);font-size:11.5px}
/* modal */
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);display:none;z-index:40;backdrop-filter:blur(3px)}
.scrim.open{display:grid;place-items:center}
.modal{width:620px;max-height:86vh;overflow:auto;background:var(--panel);border:1px solid var(--line2);border-radius:12px;box-shadow:0 30px 80px rgba(0,0,0,.6)}
.modal header{padding:16px 20px;border-bottom:1px solid var(--line);display:flex;align-items:center}
.modal header h3{margin:0;font-size:15px}
.modal section{padding:14px 20px;border-bottom:1px solid var(--line)}
.modal h6{margin:0 0 10px;font-size:10.5px;letter-spacing:.14em;color:var(--dim)}
.row{display:flex;align-items:center;gap:12px;margin:8px 0}
.row label{flex:1;color:var(--ink2)}
.row small{color:var(--dim)}
input[type=number],input[type=text]{background:#0e0f12;border:1px solid var(--line2);border-radius:6px;color:var(--ink);padding:6px 8px;font:12px var(--mono);width:70px}
input[type=text]{width:100%}
input[type=color]{width:34px;height:24px;border:1px solid var(--line2);border-radius:5px;background:none;padding:0}
.lab{display:grid;grid-template-columns:24px 1fr 70px 40px;gap:10px;align-items:center;padding:5px 0}
.lab input[type=checkbox]{width:16px;height:16px;accent-color:var(--accent)}
.modal footer{padding:14px 20px;display:flex;gap:10px}
.status{display:flex;align-items:center;gap:14px;padding:0 14px;background:#0d0e10;border-top:1px solid #000;color:var(--faint);font-size:11px}
.toast{position:fixed;left:50%;bottom:44px;transform:translateX(-50%);background:#22252d;border:1px solid var(--line2);padding:9px 16px;border-radius:8px;display:none;z-index:50}
select{background:#0e0f12;border:1px solid var(--line2);color:var(--ink);border-radius:6px;padding:5px}
.s-hand i{background:#b58cff} .s-hand{color:#cdb4ff} .s-moved i,.s-inbox i{background:#6fd0b0} .s-moved,.s-inbox{color:#9fe3cb}
tbody tr{cursor:pointer}
.tag{display:inline-block;font:600 9.5px -apple-system,system-ui;letter-spacing:.06em;padding:1px 5px;border-radius:4px;margin-left:6px;vertical-align:1px;background:#23262e;color:var(--ink2)}
.tag.fest{background:#2a2140;color:#cdb4ff} .tag.voc{background:#14313a;color:#8fe0f0} .tag.pre{background:#16263b;color:#9cc7ff}
td.genre{font-size:12px;color:var(--ink2)} td.genre .guess{color:var(--dim);font-style:italic}
td.genre button{background:#1d3b2a;color:#7fe0a6;border:1px solid #2c5a3f;border-radius:4px;font:600 10px -apple-system;padding:1px 5px;margin-left:4px;cursor:pointer}
#preset{height:30px;font:600 12px -apple-system,system-ui;background:#16181d;border-color:var(--line2)}
.modal.wide{width:760px}
.cands{max-height:300px;overflow:auto;border:1px solid var(--line);border-radius:8px;background:#0f1013}
.cand{display:grid;grid-template-columns:24px 1fr 70px 60px;gap:8px;align-items:center;padding:5px 10px;border-bottom:1px solid #16181c}
.cand i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:7px}
.cand .t{font:11px var(--mono);color:var(--dim);text-align:right}
.cand.off{opacity:.45}
.seg{display:flex;gap:6px;flex-wrap:wrap}
.seg label{background:#16181d;border:1px solid var(--line2);border-radius:6px;padding:6px 10px;cursor:pointer;color:var(--ink2)}
.seg input{display:none} .seg label:has(input:checked){border-color:var(--accent);color:#fff;background:#16263b}
.types{display:grid;grid-template-columns:repeat(3,1fr);gap:4px 14px}
.types label{display:flex;gap:6px;align-items:center;color:var(--ink2);padding:3px 0}
.order{display:flex;flex-direction:column;gap:4px;margin-top:8px}
.order div{display:flex;align-items:center;gap:8px;background:#121317;border:1px solid var(--line);border-radius:6px;padding:4px 8px}
.order div span{flex:1}
.order button{background:none;border:1px solid var(--line2);color:var(--ink2);border-radius:4px;cursor:pointer;padding:0 6px}
.sortt td{padding:5px 8px;font-size:12px} .sortt select{width:150px}
.warnbox{background:#2a2112;border:1px solid #5a4520;color:#f7d9a0;border-radius:8px;padding:10px 12px;margin:0 0 10px;font-size:12px;line-height:1.5}
</style></head>
<body>
<div class="app">
  <div class="top">
    <div class="logo"><div class="mark"></div><div><b>TRACKSENSE</b><span>STUDIO</span></div></div>
    <div class="tabs" id="tabs"><button data-tab="lib" class="on">Library</button><button data-tab="test">Test tracks <span id="tabn"></span></button></div>
    <div class="chip" id="xmlchip"><i class="dot"></i><span>…</span></div>
    <button class="btn ghost" id="choosexml" title="Choose the exported collection XML">Change…</button>
    <div class="spacer"></div>
    <label style="display:flex;align-items:center;gap:6px;color:var(--ink2);font-size:12px" title="Redo every track, not only new or changed ones">
      <input type="checkbox" id="redoall" style="accent-color:var(--accent)"> Redo all</label>
    <button class="btn" id="sortbtn" title="Move tracks from DJ Songs/_Inbox into genre folders (preview first)">Sort</button>
    <select id="preset" title="Which points get pads on the tracks of this run (a track's own setting wins)"></select>
    <button class="btn ghost" id="presetedit" title="Save as preset / edit your presets">＋</button>
    <button class="btn" id="dry" title="Show what would change. Writes nothing.">Dry run</button>
    <button class="btn primary" id="run"><span class="k">▶</span>Run TrackSense</button>
    <button class="btn ghost iconbtn" id="gear" title="Settings">
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>
    </button>
  </div>
  <div class="body">
    <aside class="side">
      <h4>COLLECTION</h4>
      <div id="coll"></div>
      <h4>PLAYLISTS <span style="font-weight:400;letter-spacing:0">(from your export)</span></h4>
      <div class="tree" id="pls"></div>
      <div class="sidefoot">
        <button class="btn" data-open="dj">DJ Songs</button>
        <button class="btn" data-open="project">TrackSense</button>
        <button class="btn" data-open="backups">Backups</button>
        <button class="btn" data-open="logs">Logs</button>
      </div>
    </aside>
    <main class="main">
      <div class="checks">
        <div class="card" id="c1"><input type="checkbox" class="tick" id="backed">
          <div><h5>Backed up your rekordbox library?</h5>
          <p>rekordbox: <b>File → Library → Backup Library</b>. Tick to unlock Run (asked every time).</p></div></div>
        <div class="card" id="c2"><div class="badge" id="c2b"></div>
          <div><h5 id="c2h">Fresh collection export</h5><p id="c2p"></p></div></div>
        <div class="card" id="c3"><div class="badge" style="background:#1f2a3a;color:#9cc7ff">i</div>
          <div><h5 id="scopeh">Scope</h5><p id="scopep"></p></div></div>
      </div>
      <div class="tablewrap"><table>
        <thead><tr><th style="width:96px">STATUS</th><th>TITLE / ARTIST</th><th style="text-align:right">BPM</th><th>KEY</th>
          <th>GENRE</th><th>STRUCTURE</th><th>HOT CUES</th><th>NOTE</th><th></th></tr></thead>
        <tbody id="rows"></tbody></table>
        <div class="empty" id="empty" style="display:none"></div>
      </div>
    </main>
  </div>
  <div class="status"><span id="st1"></span><span class="spacer"></span><span id="st2">offline · 127.0.0.1 only · never writes master.db</span></div>
</div>

<div class="drawer" id="drawer">
  <header><div class="spin" id="dspin"></div><h3 id="dtitle">Running…</h3><div class="spacer"></div>
    <button class="btn ghost" id="dclose">Close</button></header>
  <div class="bar"><div id="dbar"></div></div>
  <div id="dsum"></div>
  <div class="events" id="devents"></div>
</div>

<div class="scrim" id="scrim"><div class="modal">
  <header><h3>Settings</h3><div class="spacer"></div><span id="custom" style="color:var(--dim);font-size:11px;margin-right:12px"></span>
    <button class="btn ghost" id="sclose">✕</button></header>
  <section><h6>HOT CUES</h6>
    <div class="row"><label>TrackSense pads per track (at most)<br><small>Fewer if a track has fewer strong points (4–6 is typical). Never filler.</small></label><input type="number" id="hot_max" min="0" max="8"></div>
    <div class="row"><label>Pads always kept free for you</label><input type="number" id="keep_free" min="0" max="8"></div>
  </section>
  <section><h6>SECTIONS — PAD · PRIORITY · COLOUR</h6><div id="labs"></div>
    <p style="color:var(--dim);font-size:11.5px;margin:6px 0 0">The first beat (mix-in) always gets a pad. Higher priority wins when pads run out.</p></section>
  <section><h6>MEMORY CUES</h6>
    <div class="row"><label>Memory cues per track, yours included<br><small>rekordbox keeps 10.</small></label><input type="number" id="memory_max" min="0" max="10"></div></section>
  <section><h6>MY LAYOUT (DEFAULT PRESET) · FLX4 PADS</h6><div id="layoutdiag"></div>
    <p style="color:var(--dim);font-size:11.5px;margin:4px 0 0">The same pads on every track. An empty slot stays empty (one drop: pad 8 empty). Pads 6 and 7 are never written, in any preset. Your own cue on a slot pad wins.</p></section>
  <section><h6>SORT · GENRE · PLAYLISTS</h6>
    <div class="row"><label>Genre folders for <b>Sort</b> (one per line). Not sure → Unsorted.</label></div>
    <textarea id="sortfolders" rows="4" style="width:100%;background:#0e0f12;border:1px solid var(--line2);border-radius:6px;color:var(--ink);font:12px var(--mono);padding:6px"></textarea>
    <div class="row"><label>Merges, one per line: <code>Electro Tech House = Tech House</code></label></div>
    <textarea id="merges" rows="2" style="width:100%;background:#0e0f12;border:1px solid var(--line2);border-radius:6px;color:var(--ink);font:12px var(--mono);padding:6px"></textarea>
    <div class="row"><label>Genre playlists in rekordbox that follow your folders</label><input type="checkbox" id="gpl"></div>
    <div class="row"><label>Fill EMPTY Genre / Artist fields (never replaces one)<br><small id="gmodel"></small></label><input type="checkbox" id="ftags"></div></section>
  <section><h6>LIBRARY</h6>
    <div class="row"><label>DJ folders (the only folders TrackSense writes cues for), one per line</label></div>
    <textarea id="folders" rows="2" style="width:100%;background:#0e0f12;border:1px solid var(--line2);border-radius:6px;color:var(--ink);font:12px var(--mono);padding:6px"></textarea></section>
  <footer><button class="btn" id="sreset">Restore defaults</button><div class="spacer"></div>
    <button class="btn ghost" id="scancel">Cancel</button><button class="btn primary" id="ssave">Save</button></footer>
</div></div>
<div class="toast" id="toast"></div>

<div class="scrim" id="tscrim"><div class="modal wide">
  <header><div><h3 id="ttitle"></h3><small id="tsub" style="color:var(--dim)"></small></div><div class="spacer"></div><button class="btn ghost" id="tclose">✕</button></header>
  <section><h6>PADS FOR THIS TRACK</h6><div class="seg" id="tpresets"></div>
    <p style="color:var(--dim);font-size:11.5px;margin:8px 0 0">“Run preset” = whatever you pick next to Run. A choice here is remembered and wins on every later run.</p></section>
  <section id="tlaysec"><div id="tlayout"></div><p style="color:var(--dim);font-size:11.5px;margin:0">With <b>My layout</b>, ticks below pick what goes on pads 2 and 3 (at most 2, Builds / Breaks / vocals). No ticks = TrackSense picks.</p></section>
  <section id="tcustom"><h6>OR TICK EXACTLY WHICH POINTS GET PADS <span id="tcount" style="letter-spacing:0;font-weight:400"></span></h6><div class="cands" id="tcands"></div>
    <div class="row"><label>Pads kept free on this track<br><small>Lower it only if you need more pads here.</small></label><input type="number" id="tfree" min="0" max="8"></div></section>
  <footer><button class="btn" id="tclear">Back to the run preset</button><div class="spacer"></div>
    <button class="btn ghost" id="tsave">Save</button><button class="btn primary" id="tredo">Save + Redo this track</button></footer>
</div></div>

<div class="scrim" id="pscrim"><div class="modal">
  <header><h3>Save as preset</h3><div class="spacer"></div><button class="btn ghost" id="pclose">✕</button></header>
  <section><div class="row"><label>Name</label><input type="text" id="pname" style="width:220px" list="pnames"><datalist id="pnames"></datalist></div>
    <div class="row"><label>Pads TrackSense may use (at most)</label><input type="number" id="ppads" min="1" max="8" value="4"></div></section>
  <section><h6>WHICH KINDS OF CUES</h6><div class="types" id="ptypes"></div>
    <h6 style="margin-top:14px">ORDER (TOP = MOST IMPORTANT) · “ALL” = EVERY ONE OF THAT KIND BEFORE ANY SECOND OF THE OTHERS</h6><div class="order" id="porder"></div></section>
  <footer><button class="btn" id="pdel">Delete</button><div class="spacer"></div><button class="btn primary" id="psave">Save preset</button></footer>
</div></div>

<div class="scrim" id="oscrim"><div class="modal wide">
  <header><h3>Sort into genre folders</h3><div class="spacer"></div><button class="btn ghost" id="oclose">✕</button></header>
  <section id="obody"></section>
  <footer><button class="btn" id="oundo">Undo last sort</button><div class="spacer"></div><button class="btn ghost" id="ocancel">Cancel</button><button class="btn primary" id="omove">Move ticked tracks</button></footer>
</div></div>

<script>
const $=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let S=null, scope='', since=0, poll=null, lastRunDry=false;
const STATUS={done:'Done',flagged:'TS:check',refused:'Refused',failed:'Failed',new:'New',changed:'Changed',absent:'Not in rekordbox',
  hand:'Hand-finished',moved:'Moved',inbox:'Inbox'};
const CODE={Intro:'I',Groove:'G',Verse:'V',Break:'B',Build:'U',Drop:'D',Outro:'O'};
async function api(p,body){const r=await fetch(p,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});return r.json()}
function toast(t){const e=$('#toast');e.textContent=t;e.style.display='block';clearTimeout(e._t);e._t=setTimeout(()=>e.style.display='none',2600)}
const ico={coll:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>',
  pl:'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 6h13M3 12h13M3 18h8"/><path d="M18 14v6l4-3z" fill="currentColor"/></svg>'};

async function load(){S=await api('/api/state');render()}
const TEST='\u0000test';
function rowsInScope(){
  if(scope===TEST) return S.testbatch||[];
  if(!scope) return S.tracks;
  const set=new Set(S.playlist_tracks[scope]||[]);
  return S.tracks.filter(t=>set.has(t.path));
}
function render(){
  // xml chip
  const x=S.xml, chip=$('#xmlchip');
  if(!x){chip.innerHTML='<i class="dot" style="background:var(--bad)"></i><span>No collection XML chosen</span>'}
  else{const warn=S.warnings.length;chip.innerHTML=`<i class="dot" style="background:${warn?'var(--warn)':'var(--ok)'}"></i><span>${esc(x.path.replace(/^\/Users\/[^/]+/,'~'))}</span>`;chip.title=x.path}
  // sidebar
  const n=t=>t.filter(r=>r.status!=='absent').length;
  $('#coll').innerHTML=`<div class="node ${scope?'':'sel'}" data-pl="">${ico.coll}<span>All DJ Songs</span><span class="n">${S.tracks.length}</span></div>`;
  $('#pls').innerHTML=S.playlists.length?S.playlists.map(p=>{const k=(S.playlist_tracks[p]||[]).length;
    return `<div class="node ${scope===p?'sel':''}" data-pl="${esc(p)}">${ico.pl}<span>${esc(p)}</span><span class="n">${k}</span></div>`}).join('')
    :'<div style="padding:4px 16px;color:var(--faint);font-size:11.5px">No playlists in the export.</div>';
  const tb=S.testbatch||[];
  $('#tabn').textContent=tb.length||'';
  document.querySelectorAll('#tabs button').forEach(b=>{b.classList.toggle('on',(b.dataset.tab==='test')===(scope===TEST));
    b.onclick=()=>{scope=b.dataset.tab==='test'?TEST:'';render()}});
  document.querySelector('.app').classList.toggle('testmode',scope===TEST);
  document.querySelectorAll('.node').forEach(e=>e.onclick=()=>{scope=e.dataset.pl;render()});
  // checklist card 2
  const c2=$('#c2'), b=$('#c2b');
  if(!x){c2.className='card warn';b.style.cssText='background:#3a2a12;color:var(--warn)';b.textContent='!';
    $('#c2h').textContent='Choose your collection export';
    $('#c2p').innerHTML='rekordbox: <b>File → Export Collection in xml format</b>, then <button class="linkbtn" onclick="chooseXml()">choose the file</button>.'}
  else{const stale=S.warnings.length;c2.className='card '+(stale?'warn':'good');
    b.style.cssText=stale?'background:#3a2a12;color:var(--warn)':'background:#12301f;color:var(--ok)';b.textContent=stale?'!':'✓';
    $('#c2h').innerHTML=`Collection exported <span class="big">${esc(x.date)}</span>`;
    const age=x.age_h<1?'less than an hour ago':x.age_h<48?Math.round(x.age_h)+' hours ago':Math.round(x.age_h/24)+' days ago';
    $('#c2p').innerHTML=(stale?`<b style="color:#f7c77a">Exported ${age}.</b> `:`Exported ${age}. `)+
      'Cues you set in rekordbox after the export would be lost on import: export again right before running '+
      '(<b>File → Export Collection in xml format</b>).'+(S.warnings.some(w=>w.includes('newest track'))?' Some tracks are newer than the export.':'')}
  // scope card
  const R=rowsInScope(), counts={};R.forEach(r=>counts[r.status]=(counts[r.status]||0)+1);
  const todo=(counts.new||0)+(counts.changed||0)+(counts.failed||0);
  if(scope===TEST){$('#scopeh').textContent='Overnight test batch (read-only)';
    $('#scopep').innerHTML=`${R.length} free CC-licensed tracks from Internet Archive netlabels, analysed by TrackSense. `+
      `<b style="color:var(--ink)">Least sure first</b>: open ▶ and check the pads by ear. `+
      `${counts.flagged||0} to check · ${counts.refused||0} refused. Nothing here goes near rekordbox `+
      `unless you press <b style="color:#7fe0a6">+ DJ Songs</b>, which copies that one track into your DJ folder.`}
  else{$('#scopeh').textContent=scope?`Playlist “${scope}”`:'All DJ Songs';
  $('#scopep').innerHTML=`${R.length} track${R.length==1?'':'s'} · <b style="color:var(--ink)">${todo}</b> new or changed`+
    (counts.flagged?` · <span style="color:#f7c77a">${counts.flagged} to check</span>`:'')+
    (counts.absent?` · ${counts.absent} not in rekordbox yet`:'')+'. Run only processes new or changed tracks.';}
  // table
  $('#rows').innerHTML=R.map(r=>{
    const tot=r.sections.reduce((a,s)=>a+s.b,0)||1;
    const strip=r.sections.length?`<div class="strip" title="${esc(r.sections.map(s=>(CODE[s.l]||'G')+s.b).join(' '))}">`+
      r.sections.map(s=>`<span style="width:${(100*s.b/tot).toFixed(2)}%;background:${S.colors[s.l]||'#666'}" title="${esc(s.l)} ${s.b} bars"></span>`).join('')+'</div>':'<span style="color:var(--faint)">—</span>';
    const pm={};r.pads.forEach(p=>pm[p.p]=p);
    const um={};(r.user_pads||[]).forEach(p=>um[p.p]=p);
    const pads='<div class="pads">'+'ABCDEFGH'.split('').map(k=>pm[k]?`<span class="on" style="background:${S.colors[pm[k].l]||'#888'}" title="${k}: ${esc(pm[k].n)} (TrackSense)">${k}</span>`
      :um[k]?`<span class="user" style="background:${um[k].c}" title="${k}: ${esc(um[k].n||'your cue')} (yours, kept)">${k}</span>`:'FG'.includes(k)?`<span class="free" title="pad ${'ABCDEFGH'.indexOf(k)+1}: always free">${k}</span>`:`<span title="pad ${'ABCDEFGH'.indexOf(k)+1}: empty">${k}</span>`).join('')+'</div>';
    return `<tr title="${esc(r.file)}"><td><span class="pill s-${r.status}"><i></i>${STATUS[r.status]}</span></td>
      <td class="title"><b>${esc(r.title)}</b>${r.style==='festival'?'<span class="tag fest" title="vocals in the breaks / builds, drops instrumental">FESTIVAL</span>':r.style==='vocal'?'<span class="tag voc" title="the drops carry vocals">VOCAL</span>':''}${r.preset&&(r.own||r.preset!==S.settings.last_preset)?`<span class="tag pre" title="${r.own?'this track\'s own setting':'preset of the last run'}">${esc(r.preset.toUpperCase())}${r.own?' ●':''}</span>`:''}<small>${esc(r.artist||r.file)}${r.folder&&r.folder!=='.'?' · 📁 '+esc(r.folder):''}</small></td>
      <td class="num">${r.bpm?r.bpm.toFixed(2):''}</td><td class="key">${esc(r.key||'')}</td>
      <td class="genre">${genreCell(r)}</td><td>${strip}</td><td>${r.pads.length||(r.user_pads||[]).length?pads:'<span style="color:var(--faint)">—</span>'}</td>
      <td class="why" title="${esc(r.why)}">${esc(r.why)}</td>
      <td style="white-space:nowrap;text-align:right">${scope===TEST?(r.in_library?'<span class="inlib">✓ in DJ Songs</span>'
        :`<button class="addbtn" data-add="${esc(r.path)}" title="Copy this track into your DJ Songs folder">+ DJ Songs</button>`):''}${r.page?`<a class="play" href="${r.page}" title="Open the player page">▶</a>`:''}</td></tr>`}).join('');
  document.querySelectorAll('#rows tr').forEach((tr,i)=>tr.onclick=e=>{if(e.target.closest('a,button'))return;
    if(scope!==TEST&&R[i]&&!['absent','moved','inbox'].includes(R[i].status))openTrack(R[i])});
  document.querySelectorAll('[data-acc]').forEach(b=>b.onclick=async e=>{e.stopPropagation();
    await api('/api/track',{path:b.dataset.acc,genre:b.dataset.g});toast('Genre accepted: written on the next run (only because the field is empty)');load()});
  fillPresets();
  document.querySelectorAll('[data-add]').forEach(b=>b.onclick=async()=>{b.disabled=true;b.textContent='Copying…';
    const r=await api('/api/add-to-library',{path:b.dataset.add});
    toast(r.ok?'Copied to DJ Songs. In rekordbox: add it, let it analyse, export the XML again.':('Not added: '+r.error));load()});
  $('#empty').style.display=R.length?'none':'block';
  $('#empty').textContent=scope===TEST?'No test batch results.':scope?'No tracks from this playlist are in your DJ folders.':'No audio files in your DJ folders yet.';
  $('#st1').textContent=`TrackSense ${S.version} · ${S.tracks.length} files in ${S.roots.join(', ').replace(/\/Users\/[^/]+/g,'~')}`;
  gate();
}
function gate(){
  const busy=S&&S.running, ok=S&&S.xml;
  const test=scope===TEST;
  $('#run').disabled=test||!ok||busy||!$('#backed').checked; $('#dry').disabled=test||!ok||busy;
  $('#run').title=test?'Test tracks are never run or imported: pick All DJ Songs or a playlist':'';
  $('#c1').className='card '+($('#backed').checked?'good':'');
}
$('#backed').onchange=gate;
async function chooseXml(){const r=await api('/api/choose-xml',{});if(r.path){toast('Collection XML set');load()}}
$('#choosexml').onclick=chooseXml;
document.querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>api('/api/open',{what:b.dataset.open}));

// ---------- run ----------
async function start(dry){
  const r=await api('/api/run',{dry_run:dry,playlist:scope,all:$('#redoall').checked,preset:$('#preset').value});
  if(!r.started){toast('Already running');return}
  lastRunDry=dry;since=0;$('#devents').innerHTML='';$('#dsum').innerHTML='';$('#dbar').style.width='0';
  $('#dtitle').textContent=dry?'Dry run (writes nothing)…':'Running TrackSense…';$('#dspin').style.display='block';
  $('#drawer').classList.add('open');S.running=true;gate();poll=setInterval(tick,700);
}
$('#run').onclick=()=>start(false);$('#dry').onclick=()=>start(true);
$('#dclose').onclick=()=>$('#drawer').classList.remove('open');
let total=0,doneN=0;const evEl={};
async function tick(){
  const p=await api('/api/progress?since='+since);since=p.n;
  for(const e of p.events){
    if(e.type==='start'){total=e.total;doneN=0;
      if(!total)$('#devents').innerHTML='<div class="ev"><div class="w">Nothing new or changed in this scope. Tick “Redo all” to redo every track.</div></div>'}
    if(e.type==='track'){
      let el=evEl[e.path];if(!el||!el.isConnected){el=document.createElement('div');el.className='ev';$('#devents').prepend(el);evEl[e.path]=el}
      if(e.state==='analysing'||e.state==='listening'){el.innerHTML=`<div class="spin"></div><div><div class="nm">${esc(e.name)}</div><div class="w">${e.state==='listening'?'listening for the genre…':'analysing…'}</div></div>`}
      else{doneN++;const cls={done:'s-done',flagged:'s-flagged',refused:'s-refused',failed:'s-failed',skipped:'s-absent'}[e.state]||'';
        el.innerHTML=`<span class="pill ${cls}" style="margin-top:1px"><i></i>${esc(e.state)}</span><div><div class="nm">${esc(e.name)}</div><div class="w">${esc(e.why||'')}</div></div>`}
      $('#dbar').style.width=(total?100*doneN/total:100)+'%'}
  }
  if(!p.running){clearInterval(poll);$('#dspin').style.display='none';$('#dbar').style.width='100%';finish(p)}
}
function finish(p){
  if(p.kind==='sort'){showSort(p);return}
  if(p.error){$('#dtitle').textContent='Stopped';$('#dsum').innerHTML=`<p class="note" style="color:#f48a90">${esc(p.error)}</p>`;load();return}
  const s=p.summary, n=s.done.length+s.flagged.length+s.refused.length;
  $('#dtitle').textContent=lastRunDry?'Dry run finished — nothing written':'Finished';
  let h=`<div class="sum"><div><b style="color:var(--ok)">${s.done.length}</b><span>DONE</span></div><div><b style="color:var(--warn)">${s.flagged.length}</b><span>TS:CHECK</span></div>
    <div><b style="color:var(--bad)">${s.refused.length}</b><span>REFUSED</span></div><div><b>${s.skipped.length}</b><span>SKIPPED</span></div></div>`;
  if(s.warnings.length)h+=`<p class="note" style="color:#f7c77a">${esc(s.warnings.join('. '))}</p>`;
  h+=`<p class="note">Preset: <b style="color:var(--ink)">${esc(s.preset||'Full')}</b> (tracks with their own setting keep theirs)`+
    (s.hand&&s.hand.length?` · <span style="color:#cdb4ff">${s.hand.length} hand-finished, not touched</span>`:'')+
    (s.tags&&s.tags.length?` · ${s.tags.length} with empty Genre/Artist filled`:'')+'</p>';
  if(s.drops3&&s.drops3.length)h+=`<div class="warnbox" style="margin:0 16px 12px"><b>3 or more drops:</b> pads 4 and 8 hold the first two. Check by ear: ${s.drops3.map(([p,n])=>esc(p.split('/').pop())+' ('+n+')').join(', ')}</div>`;
  if(s.moved&&s.moved.length)h+=`<div class="warnbox" style="margin:0 16px 12px"><b>${s.moved.length} moved track(s):</b> rekordbox still looks in the old place, so they got no cues. In rekordbox: <b>File → Display All Missing Files</b> → select → <b>Relocate</b> (or once: Preferences → Advanced → Database → <b>Auto Relocate Search Folders</b> → add DJ Songs), then export again.</div>`;
  if(lastRunDry){h+=`<p class="note">This is what a real run would change:</p>`+(s.changes||[]).map(c=>`<div class="ev"><div><div class="nm">${esc(c[0].split('/').pop())}</div><div class="w">${esc(c[1])}</div></div></div>`).join('')}
  else if(n||(s.tags&&s.tags.length)||(s.playlists&&s.playlists.length)){h+=`<ol class="steps"><li>In rekordbox: <b>File → Library → Backup Library</b> (if not done yet).</li>
    <li>Once: <b>Preferences → Advanced → Database → rekordbox xml</b> → Imported Library:<br><code>${esc(s.out)}</code></li>
    <li>In the browser tree: <b>rekordbox xml</b> → refresh → <b>Playlists → TrackSense</b>.</li>
    <li>Select all tracks → right-click → <b>Import To Collection</b> → <b>Yes</b>.</li>
    ${s.playlists&&s.playlists.length?`<li>Genre playlists: right-click the folder <b>${esc(s.playlists[0][0].split(' / ')[0])}</b> → <b>Import Playlist</b>. If rekordbox asks to replace playlists of the same name: <b>Yes</b> (${s.playlists.length} playlist${s.playlists.length>1?'s':''}: ${esc(s.playlists.map(x=>x[0].split(' / ').pop()+' '+x[1]).join(', '))}).</li>`:''}</ol>
    <p class="note">Your own cues, tags, star rating and grid are in the file too, so they stay. Tracks marked TS:check: listen to those first.</p>`}
  else h+=`<p class="note">Nothing to import.</p>`;
  $('#dsum').innerHTML=h;load();
}

// ---------- settings ----------
let SET=null;
async function openSettings(){SET=(await api('/api/state')).settings;fillSettings();$('#scrim').classList.add('open')}
function fillSettings(){
  $('#hot_max').value=SET.hot_max;$('#keep_free').value=SET.keep_free;$('#memory_max').value=SET.memory_max;
  $('#folders').value=SET.folders.join('\n');$('#custom').textContent=SET.custom?'custom rules (tracksense.toml)':'default rules';
  $('#layoutdiag').innerHTML=layoutDiag();
  $('#sortfolders').value=SET.sort_folders.join('\n');$('#merges').value=Object.entries(SET.merges).map(([a,b])=>a+' = '+b).join('\n');
  $('#gpl').checked=SET.genre_playlists;$('#ftags').checked=SET.fill_tags;
  $('#gmodel').textContent=SET.genre_model?'Genre from the audio: Discogs-EffNet, offline (licence CC BY-NC-SA: personal use).':'Genre model not installed: only tags and file names are used.';
  $('#labs').innerHTML=SET.all_labels.map(l=>`<div class="lab"><input type="checkbox" data-l="${l}" ${SET.labels.includes(l)?'checked':''}>
    <span>${l}</span><input type="number" data-p="${l}" value="${SET.priority[l]??10}" title="priority"><input type="color" data-c="${l}" value="${SET.colors[l]||'#888888'}"></div>`).join('');
}
$('#gear').onclick=openSettings;$('#sclose').onclick=$('#scancel').onclick=()=>$('#scrim').classList.remove('open');
$('#ssave').onclick=async()=>{
  const d={hot_max:+$('#hot_max').value,keep_free:+$('#keep_free').value,memory_max:+$('#memory_max').value,labels:[],priority:{},colors:{},
    folders:$('#folders').value.split('\n').map(s=>s.trim()).filter(Boolean),
    sort_folders:$('#sortfolders').value.split('\n').map(s=>s.trim()).filter(Boolean),genre_playlists:$('#gpl').checked,fill_tags:$('#ftags').checked,
    merges:Object.fromEntries($('#merges').value.split('\n').map(l=>l.split('=').map(x=>x.trim())).filter(x=>x.length==2&&x[0]&&x[1]))};
  document.querySelectorAll('[data-l]').forEach(e=>{if(e.checked)d.labels.push(e.dataset.l)});
  document.querySelectorAll('[data-p]').forEach(e=>d.priority[e.dataset.p]=+e.value);
  document.querySelectorAll('[data-c]').forEach(e=>d.colors[e.dataset.c]=e.value);
  d.colors.Vocal=SET.colors.Vocal;d.colors.Key=SET.colors.Key;
  const r=await api('/api/settings',d);if(r.error){toast(r.error);return}
  $('#scrim').classList.remove('open');toast('Saved. Changed rules redo the affected tracks on the next run.');load()};
$('#sreset').onclick=async()=>{SET=await api('/api/settings/reset',{});fillSettings();toast('Defaults restored');load()};
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('#scrim').classList.remove('open')}});
// ---------- presets ----------
const TCOL={'Vocal in':'Vocal','Vocal out':'Vocal','Vocal section':'Vocal','Acapella':'Vocal','Instrumental':'Groove','Mix in':'Intro','Mix out':'Outro','Key change':'Key','Intro loop':'Intro','Outro loop':'Outro'};
function fillPresets(){const sel=$('#preset'),cur=sel.value||S.settings.last_preset;
  sel.innerHTML=Object.entries(S.settings.presets).map(([k,v])=>`<option value="${esc(k)}" title="${esc(v.note||'')}">${esc(k)}${v.pads?' ('+v.pads+')':''}</option>`).join('');
  sel.value=S.settings.presets[cur]?cur:'Full';}
const LAYOUT=[['1','Intro'],['2','Build / Break'],['3','Build / Break'],['4','Drop 1'],['5','Outro'],['6','free'],['7','free'],['8','Drop 2']];
function layoutDiag(){return '<div class="layout">'+LAYOUT.map(([n,l])=>`<div class="${l==='free'?'free':''}"><b>${n} · ${'ABCDEFGH'[n-1]}</b>${l}</div>`).join('')+'</div>'}
function genreCell(r){if(r.genre)return esc(r.genre);const g=r.genre_guess;if(!g||!g.genre)return '<span class="guess">—</span>';
  if(g.mine)return `${esc(g.genre)} <span class="guess">(yours)</span>`;
  return g.sure?`<span title="${esc(g.why)}">${esc(g.genre)} <span class="guess">(audio)</span></span>`
    :`<span class="guess" title="not sure: ${esc(g.why)}">${esc(g.genre)}?</span><button data-acc="${esc(r.path)}" data-g="${esc(g.genre)}" title="Use this genre">✓</button>`}
let TR=null,TD=null;
async function openTrack(r){TR=r;TD=await api('/api/track?path='+encodeURIComponent(r.path));if(TD.error){toast(TD.error);return}
  $('#ttitle').textContent=r.title;$('#tsub').textContent=(r.artist||r.file)+(TD.vocal_style?' · vocals: '+(TD.vocal_style==='festival'?'festival-style (in breaks/builds)':'in the drops'):'')+(TD.hand?' · HAND-FINISHED':'');
  const set=TD.setting||{},ps=S.settings.presets;
  const cur=set.preset||(TD.setting?'__custom':'');
  $('#tlayout').innerHTML=layoutDiag();
  $('#tpresets').innerHTML=[['','Run preset'],...Object.keys(ps).map(k=>[k,k]),['__custom','Custom (ticks below)']].map(([v,l])=>`<label><input type="radio" name="tp" value="${esc(v)}" ${v===cur?'checked':''}>${esc(l)}</label>`).join('');
  const ticked=new Set(set.cues||set.fav||[]);
  $('#tcands').innerHTML=TD.candidates.length?TD.candidates.map(c=>`<label class="cand ${c.ok?'':'off'}"><input type="checkbox" data-cid="${esc(c.id)}" ${ticked.has(c.id)?'checked':''}>
    <span><i style="background:${S.colors[c.label]||S.colors[TCOL[c.type]]||'#888'}"></i>${esc(c.name)}${c.ok?'':' <small style="color:var(--dim)">(no pad by default)</small>'}</span>
    <span class="t">${Math.floor(c.time/60)}:${(c.time%60).toFixed(1).padStart(4,'0')}</span><span class="t">${c.bars?c.bars+' bars':''}</span></label>`).join('')
    :'<div style="padding:14px;color:var(--dim)">Not analysed yet: run it once, then the points show up here.</div>';
  $('#tfree').value=set.keep_free??TD.keep_free;
  const lay=v=>v==='My layout'||(v===''&&$('#preset').value==='My layout');
  const sync=()=>{const v=document.querySelector('[name=tp]:checked')?.value;$('#tcustom').style.opacity=v==='__custom'||lay(v)?1:.5;
    $('#tlaysec').style.display=lay(v)?'':'none';
    const n=document.querySelectorAll('[data-cid]:checked').length,free=8-TD.user_pads.length-(+$('#tfree').value);
    $('#tcount').textContent=`· ${n} ticked · room for ${Math.max(0,free)}`;$('#tcount').style.color=n>free?'#f48a90':''};
  document.querySelectorAll('[name=tp],[data-cid],#tfree').forEach(e=>e.oninput=()=>{const v=document.querySelector('[name=tp]:checked')?.value;
    if(e.dataset.cid&&!lay(v))document.querySelector('[name=tp][value=__custom]').checked=true;
    if(e.dataset.cid&&lay(v)&&!/^(Build|Break|Vocal in|Vocal section)#/.test(e.dataset.cid)){e.checked=false;toast('With My layout only Builds, Breaks and vocals go on pads 2 and 3')}
    if(e.dataset.cid&&lay(v)&&document.querySelectorAll('[data-cid]:checked').length>2){e.checked=false;toast('Pads 2 and 3: at most 2')}
    sync()});
  sync();$('#tredo').textContent=TD.hand?'Save + Redo (hand-finished)':'Save + Redo this track';$('#tscrim').classList.add('open')}
function trackSetting(){let v=document.querySelector('[name=tp]:checked')?.value||'';
  const ids=[...document.querySelectorAll('[data-cid]:checked')].map(e=>e.dataset.cid);
  if(!v&&$('#preset').value==='My layout'&&ids.length)v='My layout';
  if(v==='My layout')return {preset:v,fav:ids.length?ids:null};
  if(!v)return {};if(v!=='__custom')return {preset:v,keep_free:+$('#tfree').value!==TD.keep_free?+$('#tfree').value:null};
  return {cues:[...document.querySelectorAll('[data-cid]:checked')].map(e=>e.dataset.cid),keep_free:+$('#tfree').value}}
async function saveTrack(){const r=await api('/api/track',{path:TR.path,setting:trackSetting()});if(r.error){toast(r.error);return false}return true}
$('#tsave').onclick=async()=>{if(await saveTrack()){$('#tscrim').classList.remove('open');toast('Saved: used on the next run of this track');load()}};
$('#tclear').onclick=async()=>{await api('/api/track',{path:TR.path,setting:{}});$('#tscrim').classList.remove('open');toast('This track follows the run preset again');load()};
$('#tredo').onclick=async()=>{
  if(TD.hand&&!confirm("This will replace TrackSense's cues on this track; your own cues stay. Continue?"))return;
  if(!await saveTrack())return;$('#tscrim').classList.remove('open');
  if(!$('#backed').checked){toast('Tick “Backed up” first, then press Redo again');return}
  const r=await api('/api/run',{only:TR.path,preset:$('#preset').value});if(!r.started){toast('Busy');return}
  lastRunDry=false;since=0;$('#devents').innerHTML='';$('#dsum').innerHTML='';$('#dtitle').textContent='Redoing '+TR.title+'…';$('#dspin').style.display='block';
  $('#drawer').classList.add('open');S.running=true;gate();poll=setInterval(tick,700)};
$('#tclose').onclick=()=>$('#tscrim').classList.remove('open');

let PO=[];
function openPreset(name){const ps=S.settings.presets,p=ps[name]&&!S.settings.builtin.includes(name)?ps[name]:null;
  $('#pname').value=p?name:'';$('#pnames').innerHTML=Object.keys(ps).filter(k=>!S.settings.builtin.includes(k)).map(k=>`<option value="${esc(k)}">`).join('');
  $('#ppads').value=p?.pads??4;PO=(p?.labels||['Build','Drop','Break','Outro']).map(t=>({t,all:(p?.every||[]).includes(t)}));drawPreset();$('#pscrim').classList.add('open')}
function drawPreset(){const on=new Set(PO.map(x=>x.t));
  $('#ptypes').innerHTML=S.settings.types.map(t=>`<label><input type="checkbox" data-pt="${esc(t)}" ${on.has(t)?'checked':''}>${esc(t)}</label>`).join('');
  $('#porder').innerHTML=PO.map((x,i)=>`<div><span>${i+1}. ${esc(x.t)}</span><label style="color:var(--dim);font-size:11px"><input type="checkbox" data-all="${i}" ${x.all?'checked':''}> all</label><button data-up="${i}">↑</button><button data-dn="${i}">↓</button></div>`).join('');
  document.querySelectorAll('[data-pt]').forEach(e=>e.onchange=()=>{if(e.checked)PO.push({t:e.dataset.pt,all:false});else PO=PO.filter(x=>x.t!==e.dataset.pt);drawPreset()});
  document.querySelectorAll('[data-all]').forEach(e=>e.onchange=()=>{PO[+e.dataset.all].all=e.checked});
  document.querySelectorAll('[data-up]').forEach(e=>e.onclick=()=>{const i=+e.dataset.up;if(i>0)[PO[i-1],PO[i]]=[PO[i],PO[i-1]];drawPreset()});
  document.querySelectorAll('[data-dn]').forEach(e=>e.onclick=()=>{const i=+e.dataset.dn;if(i<PO.length-1)[PO[i+1],PO[i]]=[PO[i],PO[i+1]];drawPreset()})}
$('#pname').oninput=()=>{const n=$('#pname').value;if(S.settings.presets[n]&&!S.settings.builtin.includes(n))openPreset(n)};
$('#presetedit').onclick=()=>openPreset($('#preset').value);$('#pclose').onclick=()=>$('#pscrim').classList.remove('open');
$('#psave').onclick=async()=>{const name=$('#pname').value.trim();
  const r=await api('/api/preset',{name,spec:{pads:+$('#ppads').value,labels:PO.map(x=>x.t),every:PO.filter(x=>x.all).map(x=>x.t)}});
  if(r.error){toast(r.error);return}S.settings=r;fillPresets();$('#preset').value=name;$('#pscrim').classList.remove('open');toast('Preset saved')};
$('#pdel').onclick=async()=>{const name=$('#pname').value.trim();if(!confirm('Delete the preset “'+name+'”?'))return;
  const r=await api('/api/preset',{name,spec:null});if(r.error){toast(r.error);return}S.settings=r;fillPresets();$('#pscrim').classList.remove('open')};

// ---------- sort ----------
let SP=null;
$('#sortbtn').onclick=async()=>{const r=await api('/api/sort/preview',{});if(!r.started){toast('Busy: wait for the run to finish');return}
  since=0;$('#devents').innerHTML='';$('#dsum').innerHTML='';$('#dtitle').textContent='Listening for genres…';$('#dspin').style.display='block';
  $('#drawer').classList.add('open');S.running=true;gate();poll=setInterval(tick,700)};
function showSort(p){$('#drawer').classList.remove('open');if(p.error){toast(p.error);return}SP=p.summary;
  const rows=SP.sort,opts=f=>SP.folders.map(x=>`<option ${x===f?'selected':''}>${esc(x)}</option>`).join('');
  const known=rows.filter(r=>r.in_rekordbox).length;
  let h=rows.length?'':`<p style="color:var(--dim)">Nothing to sort: drop new tracks into <code>${esc(SP.root)}/_Inbox</code> first.</p>`;
  if(!SP.genre_model)h+='<div class="warnbox">The genre model is not installed: only Genre tags are used, the rest goes to Unsorted.</div>';
  if(known)h+=`<div class="warnbox"><b>${known} of these are already in rekordbox</b> (not ticked). If you move them, rekordbox shows them as missing until it relocates them: once, in rekordbox <b>Preferences → Advanced → Database → Auto Relocate Search Folders</b> → add your DJ Songs folder. Their TrackSense cues and settings follow them; nothing is re-cued.</div>`;
  if(rows.length)h+=`<table class="sortt" style="width:100%"><thead><tr><th></th><th>TRACK</th><th>GENRE</th><th>FOLDER</th></tr></thead><tbody>`+rows.map((r,i)=>`<tr>
    <td><input type="checkbox" data-si="${i}" ${r.inbox?'checked':''}></td><td><b>${esc(r.name)}</b><br><small style="color:var(--dim)">${r.inbox?'Inbox':'DJ Songs (loose)'}${r.in_rekordbox?' · in rekordbox':''}</small></td>
    <td>${r.genre?esc(r.genre):'<span style="color:var(--dim)">?</span>'} <small style="color:var(--dim)">${r.source==='audio'?(r.sure?'from the audio':'not sure')+(r.why?' ('+esc(r.why)+')':''):r.source==='tag'?'tag':'yours'}</small></td>
    <td><select data-sf="${i}">${opts(r.folder)}</select></td></tr>`).join('')+'</tbody></table><p style="color:var(--dim);font-size:11.5px">Nothing moves until you press Move. Same name in the folder: the file is called “… (2)”, nothing is overwritten. Undo puts the last sort back.</p>';
  $('#obody').innerHTML=h;$('#omove').disabled=!rows.length;$('#oundo').disabled=!S.last_sort;$('#oscrim').classList.add('open');load()}
$('#omove').onclick=async()=>{const rows=[...document.querySelectorAll('[data-si]:checked')].map(e=>({path:SP.sort[+e.dataset.si].path,folder:document.querySelector(`[data-sf="${e.dataset.si}"]`).value}));
  if(!rows.length){toast('Tick the tracks to move');return}
  const r=await api('/api/sort/apply',{rows});if(r.error){toast(r.error);return}
  $('#oscrim').classList.remove('open');toast(`${r.moved.length} moved`+(r.failed.length?`, ${r.failed.length} not: ${r.failed.map(x=>x[1]).join(', ')}`:''));load()};
$('#oundo').onclick=async()=>{if(!confirm('Put the files of the last sort back where they were?'))return;const r=await api('/api/sort/undo',{});
  if(r.error){toast(r.error);return}$('#oscrim').classList.remove('open');toast(`${r.moved.length} moved back`);load()};
$('#oclose').onclick=$('#ocancel').onclick=()=>$('#oscrim').classList.remove('open');
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.querySelectorAll('.scrim').forEach(x=>x.classList.remove('open'))});
load();setInterval(()=>{if(!S||!S.running)load()},15000);
</script></body></html>
"""
