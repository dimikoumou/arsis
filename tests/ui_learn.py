"""A person using Learn, on a clock that runs as fast as the computer can.

    python3 tests/ui_learn.py --url http://127.0.0.1:8790 [--only beat,one] [--sets 01234] [--how good|mash|idle]
    python3 tests/ui_learn.py --url ... --shots /tmp/shots [--size 1360x880] [--only ...]     pictures, on the ordinary clock
    python3 tests/ui_learn.py --url ... --real                                                real sound, real time, one set each

Opens the other screens first, the way he does, then plays every set of every lesson: even sets with keys, odd ones with the mouse.
Fails on any error, dead or blank button, double id, sideways scroll, sound that keeps playing, or an exercise that never ends.
Not collected by pytest: it needs Playwright, and a server with songs that have pads."""
import argparse
import sys
import time

from playwright.sync_api import sync_playwright

# Time and sound without waiting: timers, frames and the audio clock all come from one number, V.
CLOCK = r"""(()=>{const real={st:window.setTimeout.bind(window)},mc=new MessageChannel;let V=1000,id=1,T=new Map,F=new Map,pending=0,wake=null;mc.port1.onmessage=()=>{const w=wake;wake=null;w&&w()};
const yield_=()=>new Promise(r=>{wake=r;mc.port2.postMessage(0)}),nap=ms=>new Promise(r=>real.st(r,ms));
window.setTimeout=(f,ms=0,...a)=>{T.set(++id,[V+Math.max(0,+ms||0),()=>f(...a)]);return id};window.clearTimeout=i=>T.delete(i);
window.setInterval=(f,ms=0,...a)=>{const i=++id,go=()=>{f(...a);if(T.has(i))T.set(i,[V+Math.max(1,ms),go])};T.set(i,[V+Math.max(1,ms),go]);return i};window.clearInterval=i=>T.delete(i);
window.requestAnimationFrame=f=>{F.set(++id,f);return id};window.cancelAnimationFrame=i=>F.delete(i);performance.now=()=>V;Object.defineProperty(Event.prototype,'timeStamp',{get(){return V}});
const of=window.fetch;window.fetch=(...a)=>{pending++;return of(...a).then(r=>{const b=r.arrayBuffer.bind(r),j=r.json.bind(r),w=g=>()=>{pending++;return g().finally(()=>real.st(()=>pending--,0))};r.arrayBuffer=w(b);r.json=w(j);return r}).finally(()=>real.st(()=>pending--,0))};
class P{constructor(v){this.value=v}setTargetAtTime(v){this.value=v}setValueAtTime(v){this.value=v}linearRampToValueAtTime(v){this.value=v}}
const SRC=new Set,decoded=new Map,node=(x={})=>Object.assign({connect(n){return n},disconnect(){}},x),src=x=>{const s=node({...x,at:null,end:Infinity,start(t,o=0,d){this.at=t||V/1000;if(this.buffer&&!this.loop)this.end=this.at+(d??(this.buffer.duration-o));SRC.add(s)},stop(t){this.end=Math.min(this.end,Math.max(t||0,V/1000))}});return s};
window.AudioContext=window.webkitAudioContext=class{constructor(){this.state='running';this.destination=node();this.outputLatency=.012;this.baseLatency=.01;this.sampleRate=44100}get currentTime(){return V/1000}resume(){this.state='running';return Promise.resolve()}suspend(){this.state='suspended';return Promise.resolve()}getOutputTimestamp(){return{contextTime:V/1000-.012,performanceTime:V}}
 createBiquadFilter(){return node({type:'',frequency:new P(350),gain:new P(0),Q:new P(1)})}createGain(){return node({gain:new P(1)})}createStereoPanner(){return node({pan:new P(0)})}createDelay(){return node({delayTime:new P(0)})}createBufferSource(){return src({playbackRate:new P(1),buffer:null,loop:false})}createOscillator(){return src({frequency:new P(440),type:''})}createMediaElementSource(){return node()}createAnalyser(){return node({getByteFrequencyData(){},frequencyBinCount:8})}createDynamicsCompressor(){return node({threshold:new P(0),ratio:new P(1),knee:new P(0),attack:new P(0),release:new P(0)})}
 async decodeAudioData(b){const k=b.byteLength;if(!decoded.has(k)){pending++;try{decoded.set(k,await new OfflineAudioContext(1,1,44100).decodeAudioData(b))}finally{pending--}}return decoded.get(k)}};
window.VT={get now(){return V},sounding(){return[...SRC].filter(s=>s.end>V/1000).length},async run(cond,max){const end=V+max;let k=0;while(V<end){if(pending)await nap(4);else await yield_();if(cond())return true;let next=V+(F.size?24:50);for(const[,t]of T)if(t[0]<next)next=t[0];const frame=F.size&&++k&&next>=(this.f||0);V=Math.max(V,next);
  for(const[i,t]of[...T])if(t[0]<=V&&T.get(i)===t){const keep=t[1];const was=t[0];keep();if(T.get(i)===t)T.delete(i)}
  if(frame){this.f=V+24;const L=[...F.values()];F.clear();for(const f of L)f(V)}}return cond()}}})()"""

# Somebody who presses at the moment they hear it. HOW.err: how late, in ms. HOW.mouse: with the mouse instead of the keys.
PLAYER = r"""window.HOW={err:0,mouse:false,mode:'good'};window.BAD=[];
const seenOn=(b,what)=>{b.scrollIntoView({block:'nearest'});const r=b.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,e=document.elementFromPoint(x,y);if(!r.width||!(e===b||b.contains(e)))BAD.push(`${what} can’t be clicked: covered or off screen`)};
window.K=k=>{if(HOW.mouse){const b=k===' '?$('lgoon')||$('lhit')||document.querySelector('#lctl [data-k=" "]'):document.querySelector(`#lctl [data-k="${k}"]`)||(/^\d$/.test(k)&&document.querySelectorAll('#lctl [data-a],#lctl [data-o]')[k-1]);if(b){seenOn(b,b.textContent);b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true}));if(b.isConnected)b.click();return}}
 (document.activeElement&&document.activeElement!==document.body?document.activeElement:document.body).dispatchEvent(new KeyboardEvent('keydown',{key:k,bubbles:true,cancelable:true}))};
window.ROBOT=()=>{const L=Learn._,seen=new Set();let uid=0;const now=()=>L.heard(performance.now());
 const fire=(t,k)=>{const r=L.run,n=r.n,go=()=>{if(L.run!==r||r.n!==n||r.res.length>n)return;const d=(t+HOW.err/1000-now())*1000;if(d<3)return K(k);setTimeout(go,d>60?d/2:Math.max(1,d-2))};go()},slide=(id,v)=>{const e=$(id);e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}))};
 setInterval(()=>{const r=L.run;if(!r||r.dead||HOW.mode==='off')return;if($('lgoon')){r.going??=0;if(++r.going>8){r.going=0;K(' ')}return}if(r.stop||!L.ctx||r.res.length>r.n)return;const run=r.l.run,q=r.q,id=(r.uid??=++uid)+':'+r.n+':',once=k=>!seen.has(id+k)&&seen.add(id+k),C=now(),at=(d,p)=>C+(p-d.pos(C))/d.rate,open=document.querySelector('[data-a]:not(:disabled)');
  if(HOW.mode==='mash'){if(Math.random()<.16)K(pick([' ','1','2','3','4','5','e','x','b','i','o','Enter','ArrowLeft']));if($('ok_')&&Math.random()<.01)$('ok_').click();return}
  if(HOW.mode==='idle'&&!(open||run==='order'||run==='beat'||run==='one'||['match','ear','gain','speed','loop'].includes(run)))return;
  if(run==='journey'){if(r.right!==undefined&&open&&once('j'+r.step))setTimeout(()=>K(String(r.right+1)),250);return}
  if(open&&r.right!==undefined&&once('a')){setTimeout(()=>K(String(r.right+1)),run==='bands'?0:500);return}
  if(run==='order'&&r.best_&&once('o')){r.best_.slice(q.first?1:0,-1).forEach((i,j)=>setTimeout(()=>K(String(i+1)),200+j*120));return}
  if(run==='speed'&&$('bv')&&once('s')){setTimeout(()=>{slide('bv',Math.round(r.right));$('ok_').click()},900);return}
  if(run==='beat'&&r.D?.on&&once('b')){const d=r.D,b=60/d.song.bpm,b0=Math.ceil(d.beat(C))+2,s=q.clap?(((b0%4)+4)%4%2===1?b0:b0+1):b0;for(let i=0;i<(q.clap?8:16);i++)fire(C+(s+i*(q.clap?2:1)-d.beat(C))*b,' ');return}
  if(run==='one'&&r.D?.on&&once('n')){const d=r.D,b=60/d.song.bpm,m=q.four?16:4,p=(d.pos(C)-d.loop[0])/b,f=Math.ceil((p+.6)/m)*m;for(let i=0;i<4;i++)fire(C+(f+i*m-p)*b,' ');return}
  if(run==='silence'&&r.T&&r.D?.on&&once('q'))return fire(at(r.D,r.T[0]),' ');
  if((run==='match'||run==='ear')&&r.m&&once('m')){const{P,Q,base}=r.m;if($('lsp')){let best=0,e=9;for(let v=-8;v<=8;v+=.02){slide('lsp',v);const x=Math.abs(Q.rate-base);if(x<e){e=x;best=v}}slide('lsp',best)}const up=()=>document.querySelectorAll('.lnud .btn').forEach(b=>b.onpointerup()),go=()=>{if(r.dead||r.stop)return;const x=P.beat()-Q.beat(),h=x-Math.round(x);up();if(q.speed||Math.abs(h)<.02)return setTimeout(()=>K(' '),200);document.querySelector(`.lnud [data-v="${h>0?1:-1}"]`).onpointerdown();setTimeout(go,12)};setTimeout(go,300);return}
  if(run==='save'&&r.m&&once('v')){const{P,Q,N}=r.m,go=()=>{if(r.dead||r.stop)return;const x=P.beat()-Q.beat(),h=x-Math.round(x);N(Math.abs(h)<.02?0:h>0?1:-1);setTimeout(go,15)};go();return}
  if(run==='gain'&&r.m&&once('g')){let b=0,e=99;for(let v=-14;v<=14;v+=.1){$('lsp').value=v;const x=Math.abs(r.m.e());if(x<e){e=x;b=v}}slide('lsp',b);if(!q.auto&&!q.time)setTimeout(()=>K(' '),600);return}
  if(run==='bass'&&r.T&&r.D?.on&&once('B')){r.T.forEach((t,i)=>{const x=at(r.D,t),b=60/r.D.song.bpm;fire(q.air?x-b:x,'1');fire(x,'2')});return}
  if(r.pad&&once('p')){r.pad.X.forEach((x,i)=>fire(r.pad.c0+x*r.pad.b,r.pad.k||String(r.pad.W[i]+1)));return}
  if(run==='sweep'&&r.sw&&r.D?.on&&once('w')){const go=()=>{if(r.dead||r.stop)return;const p=r.D.pos(now()),x=Math.max(0,Math.min(1,(p-r.sw.T0)/(r.sw.t-r.sw.T0)));slide('lsp',r.sw.open?1-x:x);setTimeout(go,30)};go();return}
  if(run==='loop'&&r.lp&&r.D?.on&&once('l')){const d=r.D,b=60/d.song.bpm,p=(d.pos(C)-d.loop[0])/b,f=Math.ceil((p+.6)/4)*4;fire(C+(f-p)*b,'i');fire(C+(f+r.lp-p)*b,'o');return}
  if(r.rh&&once('r')){r.rh.X.forEach(x=>fire(x,' '));return}
  if(r.T&&r.D?.on&&['phrase','start','mix','roll','routine','echo','drop'].includes(run)&&once('t')){const ks={phrase:[' '],start:[' '],mix:[' ','b','x'],roll:['1','2','3','4',' '],routine:['1','2','3','4',' ','e'],echo:['e',' '],drop:[' ',' ',' ',' ']}[run];r.T.forEach((t,i)=>fire(at(r.D,t),ks[i]))}
 },40)};const pick=a=>a[Math.floor(Math.random()*a.length)];
/* what is wrong with the screen as it stands */
window.LOOK=()=>{const o=BAD.splice(0),n={};for(const e of document.querySelectorAll('[id]'))n[e.id]=(n[e.id]||0)+1;for(const k in n)if(n[k]>1)o.push('double id '+k);const L=$('learn');
 for(const b of L.querySelectorAll('button')){const r=b.getBoundingClientRect();if(!r.width)continue;if(!b.textContent.trim()&&!b.getAttribute('aria-label'))o.push('blank button '+(b.id||b.outerHTML.slice(0,80)));if(b.scrollWidth>b.clientWidth+1&&!b.classList.contains('nd'))o.push('cut text on '+b.textContent.trim().slice(0,40));if(!b.onclick&&!b.onpointerdown&&!b.disabled&&!b.closest('nav,.ltiles,#lroad,.kl,#lstage'))o.push('dead button '+b.textContent)}
 const m=$('lesson');if(m&&m.scrollWidth>m.clientWidth+1)o.push(`scrolls sideways by ${m.scrollWidth-m.clientWidth}`);if(document.documentElement.scrollWidth>innerWidth+1)o.push('the page scrolls sideways');return o};"""

OTHER_SCREENS = ("Playlists", "Make a set", "Sort songs", "Pad editor")
RESULT = "document.querySelector('.lres')||document.querySelector('#toast')?.matches(':popover-open')"


def open_learn(g, wait):
    """Everything else first: Playlists, a set, sorting, a song's pads. Then Learn."""
    wait(1500)
    g.click('#lists'); wait(800)
    g.click('#make'); wait(800)
    g.evaluate("sets('sort')"); wait(800)
    g.click('#tsongs'); wait(400)
    g.evaluate("song(S.tracks[0].path)"); wait(1200)
    g.evaluate("shut()"); wait(200)
    g.click('#learnb'); wait(1500)


def fast(a):
    bad, done = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--disable-gpu', '--disable-3d-apis'])
        g = b.new_page(viewport=a.size)
        errors = []
        g.on('pageerror', lambda e: errors.append('error: ' + str(e)[:300]))
        g.on('console', lambda m: m.type in ('error', 'warning') and not any(w in m.text for w in ('WebGL', 'webgl')) and errors.append('console: ' + m.text[:300]))
        g.add_init_script(CLOCK)
        run = lambda ms, cond='false': g.evaluate(f"VT.run(()=>!!({cond}),{ms})")
        g.goto(a.url)
        open_learn(g, run)
        g.evaluate(PLAYER)
        g.evaluate(f"HOW.mode='{a.how}';ROBOT()")
        # nobody is looking: the crowd still thinks and walks, but isn't painted
        g.evaluate("for(const k of['fill','stroke','fillRect'])CanvasRenderingContext2D.prototype[k]=()=>{}")

        def check(where, extra=()):
            nonlocal bad
            now = list(dict.fromkeys(errors)) + g.evaluate("LOOK()") + list(extra)
            errors.clear()
            for x in dict.fromkeys(now):
                bad.append((where, x))
                print(f'   !! {where}: {x}', flush=True)

        def quiet(where):
            run(700)
            n = g.evaluate("VT.sounding()")
            if n:
                check(where, [f'{n} sounds still playing after leaving'])
        check('path')
        lessons = g.evaluate("LESSONS.map(l=>l.id)")
        want = a.only.split(',') if a.only else lessons
        for l in want:
            for s in a.sets:
                t, v = time.time(), g.evaluate("VT.now")
                g.evaluate(f"HOW.mouse={'true' if s % 2 else 'false'}")
                if g.evaluate("!!Learn._.at"):
                    g.click('#xlback'); run(100)
                g.click(f'.nd[data-l="{l}"]'); run(400)
                check(f'{l} start page')
                g.click(f'#ltiles [data-i="{s}"]')
                if s % 2:
                    g.click('#xlgo')
                else:  # the space bar, wherever the last click left the focus
                    g.keyboard.press('Space')
                run(300)
                if not g.evaluate("!!Learn._.run"):
                    check(f'{l}{s}', ['Start did nothing'])
                    continue
                ok = run(600_000 if a.how != 'mash' else 900_000, RESULT)
                if not ok:
                    check(f'{l}{s}', ['stuck: ' + str(g.evaluate("[$('lsay')?.textContent,Learn._.run?.n]"))])
                    continue
                run(1200)
                if not g.locator('.lres').count():
                    check(f'{l}{s}', ['message: ' + g.inner_text('#toast')])
                    run(6000)
                    continue
                done += 1
                r = g.evaluate("[$('lsc').textContent,[...document.querySelectorAll('.lres li b')].map(x=>x.textContent).join(' | ')]")
                print(f"{l:8}{s} {r[0]:>4}  {(g.evaluate('VT.now') - v) / 1000:4.0f}s in {time.time() - t:3.0f}  {r[1]}", flush=True)
                check(f'{l}{s} result', ['a perfect player got ' + r[0]] if a.how == 'good' and int(r[0]) < 90 else [])
                quiet(f'{l}{s} result')
                # again, then leave in the middle of it: with the keyboard, the list on the left, or the button
                g.evaluate("HOW.mode='off'")
                g.click('#lagain'); run(4000 + 900 * s)
                check(f'{l}{s} again', [] if g.evaluate("!!Learn._.run") else ['Again did nothing'])
                if s in (0, 3):
                    g.keyboard.press('Escape'); run(100)
                    if g.evaluate("Learn._.at") != l or not g.locator('#xlgo').count():
                        check(f'{l}{s}', ['Escape didn’t go back to the lesson'])
                elif s in (1, 4):
                    g.click('#lnav2 .ln:not(.on)'); run(100)
                    if g.evaluate("Learn._.at") == l:
                        check(f'{l}{s}', ['couldn’t move to another lesson'])
                else:  # another page in the middle of it: no sound, no crowd, and Learn opens again
                    g.click(('#lists', '#make', '#tsongs')[done % 3]); run(700)
                    left = g.evaluate("[!$('learn').hidden&&'Learn is still open',VT.sounding()&&'still sounding',Learn._.run&&'the exercise goes on',Learn._.floor&&'the crowd stays'].filter(Boolean)")
                    check(f'{l}{s} other page', left)
                    g.click('#learnb'); run(700)
                    if g.evaluate("Learn._.at") or not g.locator('.nd').count():
                        check(f'{l}{s}', ['the path didn’t come back'])
                quiet(f'{l}{s} left')
                check(f'{l}{s} left')
                g.evaluate(f"HOW.mode='{a.how}'")
        g.click('#tsongs'); run(300)
        if not g.evaluate("$('learn').hidden"):
            check('leaving', ['Songs did nothing'])
        n = g.evaluate("new Promise(r=>r(VT.sounding()))")
        check('leaving', [f'{n} sounds after closing Learn'] if n else [])
        b.close()
    print(f'{done} sets finished, {len(bad)} problems')
    return bad


def pictures(a):
    """The start page and a running exercise of every lesson, for looking at."""
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required', '--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'])
        g = b.new_page(viewport=a.size)
        g.on('pageerror', lambda e: print('error', e))
        g.goto(a.url)
        open_learn(g, g.wait_for_timeout)
        g.evaluate(PLAYER)
        n = f"{a.size['width']}"
        g.screenshot(path=f'{a.shots}/path-{n}.png')
        for l in a.only.split(',') if a.only else g.evaluate("LESSONS.map(l=>l.id).concat('wheel','heard')"):
            if l in ('wheel', 'heard'):
                g.evaluate("Learn._.home()"); g.click(f'[data-t="{l}"]'); g.wait_for_timeout(600)
                g.screenshot(path=f'{a.shots}/{l}-{n}.png')
                g.click('[data-k="8A"]' if l == 'wheel' else '[data-h="0"]'); g.wait_for_timeout(700)
                g.screenshot(path=f'{a.shots}/{l}-{n}-on.png')
                continue
            g.evaluate(f"Learn._.show('{l}')"); g.wait_for_timeout(a.settle)
            g.evaluate(f"Learn._.set({a.sets[0]})"); g.wait_for_timeout(200)
            g.screenshot(path=f'{a.shots}/{l}-{n}.png')
            print(l, g.evaluate("LOOK()"), g.evaluate("[$('lesson').scrollHeight,$('lesson').clientHeight]"), flush=True)
            g.evaluate("void Learn._.begin()"); g.wait_for_timeout(a.settle + 1500)
            g.screenshot(path=f'{a.shots}/{l}-{n}-on.png')
            print('  on', g.evaluate("LOOK()"), g.evaluate("[$('lesson').scrollHeight,$('lesson').clientHeight,Math.round($('lstage').getBoundingClientRect().bottom)]"), flush=True)
        b.close()
    return []


def real(a):
    """The same player with the browser's own clock and sound: one set of each lesson."""
    bad = []
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--autoplay-policy=no-user-gesture-required', '--disable-3d-apis'])
        g = b.new_page(viewport=a.size)
        g.on('pageerror', lambda e: bad.append(str(e)) or print('error', e))
        g.goto(a.url)
        open_learn(g, g.wait_for_timeout)
        g.evaluate(PLAYER)
        g.evaluate("ROBOT()")
        for i, l in enumerate(a.only.split(',') if a.only else g.evaluate("LESSONS.map(l=>l.id)")):
            s = a.sets[i % len(a.sets)]
            g.evaluate(f"Learn._.show('{l}');Learn._.set({s});void Learn._.begin()")
            try:
                g.wait_for_function(RESULT, timeout=290_000)
                g.wait_for_timeout(950)
                r = g.evaluate("$('lsc')?.textContent??$('toast').textContent")
                print(f'{l:8}{s} {r}', flush=True)
                if not r.isdigit() or int(r) < 80:
                    bad.append(f'{l}{s}: {r}')
            except Exception:
                bad.append(f'{l}{s} stuck')
                print(l, s, 'stuck', flush=True)
        b.close()
    return bad


if __name__ == '__main__':
    q = argparse.ArgumentParser()
    q.add_argument('--url', default='http://127.0.0.1:8790/')
    q.add_argument('--only', default='')
    q.add_argument('--sets', default='01234', type=lambda s: [int(c) for c in s])
    q.add_argument('--how', default='good', choices=['good', 'mash', 'idle'])
    q.add_argument('--size', default='1360x880', type=lambda s: dict(zip(('width', 'height'), map(int, s.split('x')))))
    q.add_argument('--shots')
    q.add_argument('--settle', default=1800, type=int)
    q.add_argument('--real', action='store_true')
    a = q.parse_args()
    sys.exit(1 if (pictures if a.shots else real if a.real else fast)(a) else 0)
