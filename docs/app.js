const $=(q,e=document)=>e.querySelector(q),$$=(q,e=document)=>[...e.querySelectorAll(q)];
const calm=matchMedia('(prefers-reduced-motion:reduce)'),phone=matchMedia('(max-width:760px)');
const top_=()=>document.documentElement.style.setProperty('--top',$('header').offsetHeight+'px');top_();addEventListener('resize',top_);document.fonts?.ready.then(top_);
// sound, off until asked for: all made from filtered noise and short tones
let ac,on=false;const sb=$('#sound');sb.hidden=false;
sb.onclick=()=>{on=!on;sb.setAttribute('aria-pressed',on);sb.textContent=on?'Sound is on':'Sound is off';if(on){ac??=new AudioContext();ac.resume();play('wood')}};
function hiss(len,freq,vol,q=1){const n=ac.sampleRate*len|0,b=ac.createBuffer(1,n,ac.sampleRate),d=b.getChannelData(0);for(let i=0;i<n;i++)d[i]=(Math.random()*2-1)*(1-i/n)**2.5;const s=ac.createBufferSource(),f=ac.createBiquadFilter(),g=ac.createGain();s.buffer=b;f.type='bandpass';f.frequency.value=freq*(.93+Math.random()*.14);f.Q.value=q;g.gain.value=vol;s.connect(f).connect(g).connect(ac.destination);s.start()}
function tone(f,at,len,vol){const o=ac.createOscillator(),g=ac.createGain(),t=ac.currentTime+at;o.type='triangle';o.frequency.value=f;g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(1e-4,t+len);o.connect(g).connect(ac.destination);o.start(t);o.stop(t+len)}
const kinds={stamp(){hiss(.16,150,1.5);tone(72,0,.18,.3)},wood(){hiss(.13,420,.5,2)},paper(){hiss(.2,3200,.16)},pencil(){hiss(.09,2400,.2,3)},bell(){tone(1318,0,.9,.07);tone(1760,.09,1,.05)}};
function play(k){if(on)kinds[k]()}
const away=()=>sb.classList.toggle('away',$('#run').getBoundingClientRect().top<innerHeight*.5);addEventListener('scroll',away,{passive:true});away();
// the hero blinks now and then
const hero=$('.hero img'),heroSet=n=>hero.dataset.base+(phone.matches?'tall':'hero')+'-0'+n+'.webp';
if(!calm.matches){let ready;const blink=async()=>{ready??=Promise.all([0,1,2].map(n=>{const i=new Image;i.src=heroSet(n);return i.decode()}));try{await ready}catch{return}if(scrollY<innerHeight&&!document.hidden){const pic=hero.parentElement;for(const n of[1,2,1,0]){$$('source',pic).forEach(s=>s.srcset=heroSet(n));hero.src=heroSet(n);await new Promise(r=>setTimeout(r,85))}}setTimeout(blink,3800+Math.random()*3500)};setTimeout(blink,2600)}
// scenes: scroll picks the frame, and frames play in order like a flip book
const cues={fail:{6:'stamp',10:'wood'},search:Object.fromEntries([...Array(8)].flatMap((_,k)=>[[2*k,'paper'],[2*k+1,'wood']])),docs:{4:'wood',7:'wood',9:'paper',12:'paper'},fix:Object.fromEntries([...Array(13)].map((_,k)=>[k+2,'pencil'])),pass:{6:'stamp',10:'wood',12:'bell'}};
const scenes=$$('.scene').map(el=>({el,id:el.id,n:+el.dataset.n,img:$('img',el),cv:document.createElement('canvas'),pics:[],now:0,last:0,drawn:-1}));
let running=false;
// tall boxes use the upright crops; wider ones use the full frame, kept centred on the robot
const focus={fail:.49,search:.43,docs:.42,fix:.5,pass:.47};
function load(s){const tall=s.cv.clientWidth<s.cv.clientHeight*.95;if(s.asked===tall||!s.cv.clientHeight)return;s.asked=tall;s.drawn=-1;const p=tall?'m/':'';s.pics=[...Array(s.n)].map((_,i)=>{const im=new Image;im.src=`f/${p}${s.id}-${String(i).padStart(2,0)}.webp`;im.decode().then(()=>{im.ok=true;if(Math.abs(i-s.now)<3)s.drawn=-1},()=>{});return im})}
function draw(s){let i=s.now;while(i>=0&&!s.pics[i]?.ok)i--;if(i<0)i=s.pics.findIndex(p=>p.ok);if(i<0||i===s.drawn)return;const c=s.cv,im=s.pics[i],r=Math.min(devicePixelRatio||1,2),w=Math.round(c.clientWidth*r),h=Math.round(c.clientHeight*r);if(!w||!h)return;if(c.width!==w||c.height!==h){c.width=w;c.height=h}const k=Math.max(w/im.naturalWidth,h/im.naturalHeight),x=im.naturalWidth*k,y=im.naturalHeight*k;const g=c.getContext('2d');g.imageSmoothingQuality='high';const f=s.asked?.5:focus[s.id];g.drawImage(im,Math.min(0,Math.max(w-x,w/2-x*f)),(h-y)*.5,x,y);s.drawn=i}
function tick(t){if(!running)return;for(const s of scenes){const b=s.el.getBoundingClientRect(),H=innerHeight;if(b.top>H*2.5||b.bottom<-H)continue;load(s);const want=Math.max(0,Math.min(s.n-1,Math.floor(-b.top/(b.height-H)*(s.n+1))));if(want!==s.now&&t-s.last>66){const gap=want-s.now;s.now+=Math.sign(gap)*(Math.abs(gap)>9?Math.abs(gap)-6:1);s.last=t;if(gap>0&&b.top<H/2&&b.bottom>H/2){const q=cues[s.id][s.now];q&&play(q)}}draw(s)}requestAnimationFrame(tick)}
function mode(){const go=!calm.matches;document.documentElement.classList.toggle('live',go);for(const s of scenes){if(go){s.cv.setAttribute('aria-hidden','true');s.img.after(s.cv)}else s.cv.remove();s.drawn=-1}if(go&&!running){running=true;requestAnimationFrame(tick)}running=go}
mode();calm.addEventListener('change',mode);addEventListener('resize',()=>scenes.forEach(s=>s.drawn=-1));
// live repair, real Python in a worker
const C=[{why:'add(2, 3) returns −1 instead of 5.',from:'Fix recorded from Qwen2.5-Coder 3B.',src:'def add(a,b):\n    return a-b',old:'return a-b',fix:'return a+b'},{why:'The command “false” is mistaken for “ls”.',from:'Adapted from BugsInPy, thefuck/32, with a reference fix.',src:'def matches(s):\n    return "ls" in s and "ls -" not in s',old:'return "ls" in s and "ls -" not in s',fix:'return s == "ls" or (s.startswith("ls ") and "ls -" not in s)'},{why:'The number parser breaks on an integer.',from:'Adapted from BugsInPy, youtube-dl/11, with a reference fix.',src:'def parse(s):\n    if s is None: return None\n    return int(s.replace(",",""))',old:'if s is None: return None',fix:'if not isinstance(s,str): return s'}];
let k=0,w,timer;const R=$('#run'),say=t=>$('#say').textContent=t,go=$('#go'),yes=$('#yes'),no=$('#no'),st=$('.stamp',R),fs=$('.pick',R);
const stop=()=>{clearTimeout(timer);w?.terminate();w=null},busy=b=>{go.disabled=b;fs.disabled=b};
function rows(l){const u=$('.tag ul',R);u.replaceChildren(...[0,1,2,3].map(i=>{const li=document.createElement('li'),t=l[i];li.textContent=t?(t.startsWith('PASS')?'Pass, got ':'Fail, ')+t.slice(4).trim():!i&&!l.length?'Test results print here':'';return li}))}
function stamp(t){st.className='stamp';if(!t){st.textContent='FAILED';st.setAttribute('aria-hidden','true');return}void st.offsetWidth;st.textContent=t;st.removeAttribute('aria-hidden');st.className='stamp on'+(t==='PASSED'?' pass':'');play('stamp')}
function show(){const c=C[k];R.classList.remove('seen','fixed');$('#why').textContent=c.why;$('#from').textContent=c.from;$('.code',R).replaceChildren(...c.src.split('\n').map(l=>{const li=document.createElement('li');if(!l.includes(c.old)){li.textContent=l;return li}const[a,b]=l.split(c.old),m=document.createElement('mark'),p=document.createElement('span');m.textContent=c.old;p.className='pen';p.textContent=c.fix;p.setAttribute('aria-hidden','true');li.append(a,m,b,p);return li}));rows([]);stamp()}
function done(a){go.hidden=a;yes.hidden=no.hidden=!a}
fs.onchange=e=>{stop();k=+e.target.value;show();done(false);go.textContent='Run the repair';say('')};
const split=t=>{const[a,b]=t.split('\n\nPATCHED\n');return[a.replace('ORIGINAL\n','').split('\n'),b?b.split('\n'):[]]};
function fail(m){stop();busy(false);go.textContent='Try again';say(m)}
go.onclick=()=>{stop();show();busy(true);go.textContent='Running…';say('Loading Python. The first run takes a few seconds.');const c=C[k];w=new Worker('assets/engine.js');timer=setTimeout(()=>fail('Python took too long to load. Check your connection and try again.'),90000);w.onerror=()=>fail('Python couldn’t load. Check your connection and try again.');
w.onmessage=({data:d})=>{if(d.error)return fail(d.error);const[a,b]=split(d.log);rows(b.length?b:a);if(d.n===1){R.classList.add('seen');stamp('FAILED');say('The bug is real: a test fails.')}if(d.n===2){R.classList.add('fixed');$('.pen',R)?.removeAttribute('aria-hidden');play('pencil');say('Changing one line.')}if(d.n===3){stamp();say('Running the same tests again.')}if(d.n===4){stop();busy(false);stamp('PASSED');done(true);say('Every test passes. Now it needs you.');yes.focus({preventScroll:true})}};
w.postMessage({i:k,src:c.src,patch:c.src.replace(c.old,c.fix)})};
const end=t=>()=>{done(false);go.textContent='Run it again';go.focus({preventScroll:true});say(t)};
yes.onclick=end('Approved. In the full tool, this is where the draft pull request opens. Nothing was opened here.');no.onclick=end('Sent back. In the full tool, nothing gets published without your approval.');
fs.hidden=false;show();
