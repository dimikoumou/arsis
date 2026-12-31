"""A monkey in the app: it clicks, types and drags at random on what is on the screen, in every order, at many window sizes,
and stops counting nothing: every page error, failed request, doubled id, nameless button, text that doesn't fit, thing
that is off the screen, and button that does nothing is written down. Not part of the test run (it needs a server and
Playwright):  python tests/ui_monkey.py http://127.0.0.1:8800/ [steps] [seed]"""
import random
import sys

from playwright.sync_api import Error, sync_playwright

SIZES = [(1100, 700), (1280, 800), (1440, 900), (1920, 1080), (2560, 1400)]
WORDS = ["house", "é", "zzz", "Friday", "🎉 <b>&", "x" * 60, "2 hours of house, start chill", "", "12"]
KEYS = ["Escape", "Enter", " ", "1", "5", "9", "Tab", "ArrowDown", "ArrowUp", "ArrowLeft", "Backspace", "Alt+ArrowUp", "Alt+ArrowDown", "Shift+Tab"]

LOOK = r"""()=>{const out=[],seen={},W=innerWidth,H=innerHeight;
 const name=e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+(e.className&&e.className.baseVal===undefined?'.'+String(e.className).trim().split(/\s+/).join('.'):'')+' “'+(e.textContent||'').trim().slice(0,30)+'”';
 for(const e of document.querySelectorAll('[id]')){if(seen[e.id])out.push('doubled id '+e.id);seen[e.id]=1}
 const top=document.querySelector('dialog[open]')||['learn','lp'].map(i=>document.getElementById(i)).find(e=>e&&!e.hidden)||document.querySelector('.app');
 if(document.documentElement.scrollWidth>W)out.push('the page is wider than the window');
 const shown=e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&e.getClientRects().length;
 const box=e=>{const r=e.getBoundingClientRect();return{l:r.left,r:r.right,t:r.top,b:r.bottom,w:r.width,h:r.height}};
 if(top.id==='learn')return[...new Set(out)];
 for(const e of [...top.querySelectorAll('*'),...document.querySelectorAll('#top *')]){if(e.closest('svg,canvas,select,.shot,[inert]')||!shown(e))continue;const c=getComputedStyle(e),b=box(e);
  if(e.tagName==='BUTTON'&&!((e.innerText||'').trim()||e.getAttribute('aria-label')))out.push('nameless '+name(e));
  if(['auto','scroll'].includes(c.overflowX)&&e.scrollWidth>e.clientWidth+1&&e.clientWidth>8)out.push('scrolls sideways '+name(e));
  const words=[...e.childNodes].filter(n=>n.nodeType===3&&n.data.trim());if(!words.length||c.fontSize==='0px')continue;
  const clip=c.textOverflow==='ellipsis'||c.webkitLineClamp!=='none',R=document.createRange();
  for(const n of words){R.selectNodeContents(n);const r=R.getBoundingClientRect();if(!r.width)continue;
   if(!clip&&!e.closest('.ell')){const k=e.closest('button,.btn,.pad,label')||e,q=box(k);if(r.right>q.r+1.5||r.left<q.l-1.5||k!==e&&(r.bottom>q.b+2||r.top<q.t-2))out.push('text outside its box '+name(k)+` ${Math.round(r.right-q.r)}`)}
   if(!clip&&(r.right>W+1||r.left<-1))out.push('text off the screen '+name(e))}}
 for(const e of document.querySelectorAll('.pop,dialog[open]:not(.page) .sheet')){if(!shown(e)||e.closest('.prog'))continue;const b=box(e);if(b.l<-1||b.t<-1||b.r>W+1||b.b>H+1)out.push('off the screen '+name(e))}
 /* covered by something else */
 for(const e of [...top.querySelectorAll('*'),...document.querySelectorAll('#top *')].filter(e=>top.contains(e)||!document.querySelector('dialog[open]:not(.page)')).filter(e=>e.matches('button:not(:disabled):not(.mk),input,select'))){if(!shown(e)||e.closest('[inert]')||document.querySelector('.pop:not(.prog .pop),#menu1:not([hidden])'))continue;const b=box(e),x=b.l+b.w/2,y=b.t+b.h/2;if(x<0||y<0||x>W||y>H)continue;
  let s=e.parentElement,cut=false;while(s&&s!==document.body){const c=getComputedStyle(s);if(c.overflowY!=='visible'){const q=box(s);if(y<q.t||y>q.b||x<q.l||x>q.r)cut=true}s=s.parentElement}if(cut)continue;
  const o=document.elementFromPoint(x,y);if(o&&o!==e&&!e.contains(o)&&!o.contains(e)&&!o.closest('.toast,.foot,.lhd'))out.push('covered: '+name(e)+' by '+name(o))}
 for(const e of[document.querySelector('.stage'),document.querySelector('.lib'),...document.querySelectorAll('#lside,#lmain,#sheet,#lshell,#top,dialog[open]')])if(e&&e.checkVisibility()&&+getComputedStyle(e).opacity<1)out.push('half transparent '+name(e));
 return[...new Set(out)]}"""

WHERE = """()=>{const d=document.querySelector('dialog[open]');if(d&&!d.classList.contains('page'))return'dialog[open]';return(d?'dialog[open]':!document.querySelector('#learn').hidden?'#learn':!document.querySelector('#lp').hidden?'#lp':'.app')+',#top'}"""

PICK = """([top,want,x])=>{const L=[...document.querySelectorAll(top)].flatMap(t=>[...t.querySelectorAll(want)]).filter(e=>e.checkVisibility({checkVisibilityCSS:true})&&!e.closest('[inert]'));return L[Math.floor(x*L.length)]||null}"""

WATCH = r"""()=>{window.__n=0;const skip='#lt0,#ltr,#stime,#zp0,#zpt,#toast,[data-prog]';
 new MutationObserver(L=>{for(const m of L){const e=m.target.nodeType===1?m.target:m.target.parentElement;if(e&&!e.closest(skip))window.__n++}}).observe(document,{subtree:true,childList:true,characterData:true,attributes:true});
 new MutationObserver(()=>window.__n++).observe(document.getElementById('toast'),{childList:true});
 for(const k of['play','pause','seeking','scroll','focusin'])addEventListener(k,e=>{if(k!=='focusin'||e.target.tagName!=='BUTTON')window.__n++},true);/* the button taking the focus is no answer */
 const f=window.fetch;window.fetch=(u,o)=>{if(!String(u).includes('/api/note'))window.__n++;return f(u,o)};
 const c=AudioBufferSourceNode.prototype;for(const k of['start','stop']){const was=c[k];c[k]=function(...a){window.__n++;return was.apply(this,a)}}}"""


def main(url, steps, seed):
    rnd, bad, last = random.Random(seed), {}, []

    def note(what):
        if what not in bad:
            bad[what] = list(last[-6:])
            print("-", what, "\n     after:", " > ".join(last[-6:]), flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--disable-3d-apis"])       # the 3D parts are slow without a real screen
        g = b.new_page(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
        g.on("pageerror", lambda e: note("page error: " + (e.stack or str(e))[:300]))
        g.on("console", lambda m: m.type == "error" and "WebGL" not in m.text and note("console: " + m.text[:200]))
        g.on("response", lambda r: r.status >= 400 and note(f"HTTP {r.status} {r.url.split('/', 3)[3][:60]}"))
        g.add_init_script(f"addEventListener('DOMContentLoaded',{WATCH})")
        g.goto(url)
        g.wait_for_timeout(1500)
        for n in range(steps):
            kind = rnd.choices(["click", "key", "type", "select", "drag", "size", "home"], [70, 9, 6, 3, 6, 4, 2])[0]
            try:
                if kind == "size":
                    w, h = rnd.choice(SIZES)
                    last.append(f"{w}x{h}")
                    g.set_viewport_size({"width": w, "height": h})
                elif kind == "home":
                    last.append("reload")
                    g.reload()
                    g.wait_for_timeout(900)
                elif kind == "key":
                    k = rnd.choice(KEYS)
                    last.append("key " + k)
                    g.keyboard.press(k)
                else:
                    top = g.evaluate(WHERE)
                    pop = "dialog[open] .pop, #lp:not([hidden]) .pop"
                    if g.locator(pop).count():
                        top = pop
                    want = {"click": "button:not(:disabled),label,.row,.lr,.zr,canvas#wave,input[type=checkbox],input[type=radio]", "type": "input:not([type]),input[type=search]", "select": "select",
                            "drag": ".pad,.row,.lr,.zr,.mk,.dp button"}[kind]
                    if top.startswith("#learn"):
                        top = "#top"                         # Learn has a test of its own; coming and going is what counts here
                    e, z = (g.evaluate_handle(PICK, [top, want, rnd.random()]).as_element() for _ in "ab")
                    if not e:
                        continue
                    label = e.evaluate("e=>(e.id?'#'+e.id+' ':'')+(e.className&&e.className.split?e.className.split(' ')[0]+' ':'')+(e.innerText||e.getAttribute('aria-label')||e.tagName).trim().split('\\n')[0].slice(0,28)")
                    if kind == "click" and label.startswith("mk "):
                        continue                             # two pads close together: their marks lie on each other
                    last.append(f"{kind} {label}")
                    if kind == "type":
                        e.fill(rnd.choice(WORDS), timeout=1500)
                        if rnd.random() < .5:
                            e.press("Enter")
                    elif kind == "select":
                        e.select_option(index=rnd.randrange(e.evaluate("e=>e.options.length")), timeout=1500)
                    elif kind == "drag":
                        e.scroll_into_view_if_needed(timeout=1500)
                        q, z = e.bounding_box(), z.bounding_box()
                        if q and z:
                            g.mouse.move(q["x"] + q["width"] / 3, q["y"] + q["height"] / 2)
                            g.mouse.down()
                            g.mouse.move(z["x"] + z["width"] / 2, z["y"] + z["height"] / 2, steps=4)
                            g.mouse.up()
                    else:
                        was = g.evaluate("window.__n")
                        idle = e.evaluate("e=>e.tagName==='BUTTON'&&!e.matches('[aria-pressed=true],.on,.sel,.is')")
                        e.click(timeout=6000, click_count=2 if rnd.random() < .1 else 1)
                        g.wait_for_timeout(120)
                        if idle and g.evaluate("window.__n") == was:
                            g.wait_for_timeout(700)
                            if g.evaluate("window.__n") == was:
                                note("does nothing: " + label)
                g.wait_for_timeout(rnd.choice([60, 250, 500]))
                for x in g.evaluate(LOOK):
                    g.wait_for_timeout(350)                      # not while something slides in
                    if x in g.evaluate(LOOK):
                        note(f"{x}  [{g.viewport_size['width']}x{g.viewport_size['height']}]")
            except Error as x:
                if "closed" in str(x):
                    raise
                try:
                    there = kind == "click" and "Timeout" in str(x) and e.evaluate("e=>e.isConnected&&(!document.querySelector('dialog[open]')||e.closest('dialog'))&&!e.disabled&&!e.closest('[inert]')&&e.checkVisibility()")
                except Error:
                    there = False
                if there:                                         # and not only redrawn just then
                    note("can't be clicked: " + last[-1])
        b.close()
    print(len(bad), "problems in", steps, "steps, seed", seed)
    return bool(bad)


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(main(a[0] if a else "http://127.0.0.1:8800/", int(a[1]) if len(a) > 1 else 600, int(a[2]) if len(a) > 2 else random.randrange(10 ** 6)))
