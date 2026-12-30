
/* the four recordings: one plays after the other while it can be seen; pick one to watch it */
(()=>{const v=document.getElementById('reel'),B=[...document.querySelectorAll('.tabs button')],still=matchMedia('(prefers-reduced-motion:reduce)').matches;let seen=false,at=0;
const show=(i,go)=>{at=i;B.forEach((b,k)=>{b.setAttribute('aria-pressed',k===i);b.style.setProperty('--p',0)});const n=B[i].dataset.v;v.poster=n+'.webp';v.src=n+'.mp4';if(go)v.play().catch(()=>{v.controls=true})};
B.forEach((b,i)=>b.onclick=()=>show(i,true));v.onended=()=>show((at+1)%B.length,seen&&!still);v.ontimeupdate=()=>B[at].style.setProperty('--p',v.duration?v.currentTime/v.duration:0);v.onclick=()=>v.paused?v.play():v.pause();if(still)v.controls=true;
new IntersectionObserver(e=>{seen=e[0].isIntersecting;if(seen&&!still)v.play().catch(()=>{v.controls=true});else v.pause()},{threshold:.35}).observe(v)})();
