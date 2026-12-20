const el=id=>document.getElementById(id)
const set=(id,value)=>el(id).textContent=value
const local=['localhost','127.0.0.1'].includes(location.hostname)&&location.port!=='4173'
let current,worker,timeout
const examples=[
 ['calc.py','add(2, 3) returns −1 instead of 5.','Qwen2.5-Coder 3B · recorded edit','def add(a,b):\n    return a-b','return a-b','return a+b'],
 ['commands.py','The command “false” is mistaken for “ls”.','Adapted from BugsInPy · thefuck/32','def matches(s):\n    return "ls" in s and "ls -" not in s','return "ls" in s and "ls -" not in s','return s == "ls" or (s.startswith("ls ") and "ls -" not in s)'],
 ['numbers.py','The number parser breaks on an integer.','Adapted from BugsInPy · youtube-dl/11','def parse(s):\n    if s is None: return None\n    return int(s.replace(",",""))','if s is None: return None','if not isinstance(s,str): return s']
]
function step(n,title){
 set('phase',title)
 Array.from(el('steps').children).forEach((li,i)=>li.className=i<n?'done':i===n?'active':'')
}
function reset(){
 const row=examples[+el('example').value]
 set('filename',row[0]);set('issue',row[1]);set('details',row[2]);set('code',row[3]);step(-1,'READY')
 set('output','Start a run to compare the original and patched code.')
}
el('example').onchange=reset
reset()
function busy(b){el('go').disabled=b;el('example').disabled=b;el('saved').disabled=b}
function finish(msg){clearTimeout(timeout);worker?.terminate();busy(false);if(msg){set('output',msg);step(-1,'BLOCKED')}}
function replay(){
 reset();busy(true);step(0,'LOADING PYTHON');set('output','Downloading the Python runtime from jsDelivr. The first run can take a moment.')
 const i=+el('example').value,row=examples[i]
 worker=new Worker('assets/engine.js')
 timeout=setTimeout(()=>finish('Runtime timed out. Check access to jsDelivr.'),90000)
 worker.onerror=()=>finish('Worker unavailable. Check access to jsDelivr.')
 worker.onmessage=({data:d})=>{
  if(d.error)return finish(d.error)
  step(d.n,d.title);set('output',d.log)
  if(d.n>=2)set('code','--- original/'+row[0]+'\n+++ candidate/'+row[0]+'\n\n- '+row[4]+'\n+ '+row[5])
  if(d.n===4)finish()
 }
 worker.postMessage({i,src:row[3],patch:row[3].replace(row[4],row[5])})
}
async function api(path,body,headers={}){
 const res=await fetch(path,{method:body?'POST':'GET',headers:{'X-Pilot':'local','Content-Type':'application/json',...headers},body:body?JSON.stringify(body):undefined})
 const json=await res.json();if(!res.ok)throw Error(JSON.stringify(json.detail));return json
}
async function historyList(){
 const items=await api('/history')
 el('saved').replaceChildren(new Option('Previous reports',''),...items.map(r=>new Option(r.repo+' · '+r.status+' · '+r.id.slice(0,6),r.id)))
 el('history').hidden=!items.length
}
function render(r,live=false){
 current=r;el('approval').hidden=!live||r.status!=='review';set('filename',r.repo+' · '+r.sha.slice(0,8))
 step(r.status==='review'?4:-1,r.status.toUpperCase())
 set('code',r.diff||r.context.join('\n')||'No source available')
 set('output',[r.issue_url,r.issue,r.sha,r.model,r.diagnosis,r.retrieval,...r.plan,...(r.attempts||[]).map((a,i)=>"Attempt "+(i+1)+"\n"+(a.error||[a.diff,JSON.stringify(a.analysis,null,2)].join("\n"))),r.generated_test,...[[r.original,'BASELINE'],[r.before,r.generated_test?'REPRODUCTION':'BEFORE'],[r.after,'AFTER']].filter(([t])=>t).map(([t,label])=>label+' · '+t.seconds+'s · exit '+t.code+'\n'+t.log)].filter(Boolean).join('\n\n'))
 const a=document.createElement('a');a.textContent='Download report';a.download=r.id+'.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:'application/json'}))
 el('output').prepend(a,'\n\n')
}
el('saved').onchange=async e=>{if(e.target.value)render(await api('/history/'+e.target.value))}
async function live(form){
 busy(true);el('approval').hidden=true;step(0,'FETCHING');set('code','Fetching repository snapshot…');set('output','Waiting for the first event.')
 try{
 const job=await api('/jobs',Object.fromEntries(new FormData(form)))
 for(;;){
 const data=await api('/jobs/'+job.id)
 if(data.state==='error')throw Error(data.error)
 if(data.state==='done'){render(data.report,true);await historyList();break}
 if(data.events.length){
 const stages={load:1,baseline:1,generate:1,plan:2,repair:3,verify:3}
 const n=stages[data.events.at(-1).node];step(n,['LOAD','REPRODUCE','REPAIR','VERIFY'][n])
 set('code',data.events.map(e=>e.elapsed+'s    '+e.node+'  ·  '+e.status).join('\n'))
 set('output','Working locally. No branch has been created.')}
 await new Promise(r=>setTimeout(r,700))
 }
 }catch(e){finish(e.message)}finally{busy(false)}
}
el('job').onsubmit=e=>{e.preventDefault();if(local)live(e.target);else replay()}
el('approve').onclick=async()=>{
 if(!confirm('Open a draft pull request on '+current.repo+' for '+current.digest+'?'))return
 try{const r=await api('/runs/'+current.id+'/approve',{digest:current.digest,approve:true},{'X-Review-Key':el('key').value});el('approval').hidden=true;set('output',r.pr)}catch(e){set('output',e.message)}finally{el('key').value=''}
}
if(local){
 el('local').hidden=false;el('sample').hidden=true;set('mode','LOCAL');set('runtime','OLLAMA · DOCKER')
 set('filename','Repository');set('code','Paste a public GitHub issue URL, or a repository with a description. Include file.py:42 for a known location.')
 set('note','Local review only. Inspect the entire patch and test logs before publishing. Previous runs are read-only.')
 el('local').querySelector('input').required=true
 historyList().catch(()=>set('output','Start FastAPI to load local runs.'))
}
function node(tag,value){let x=document.createElement(tag);x.textContent=value;return x}
function link(url,value){let a=node('a',value);a.href=url;return a}
async function dataset(path){
 const res=await fetch('assets/'+path+'.json')
 if(!res.ok)throw Error('Missing '+path)
 return res.json()
}
async function benchmark(){
 const base=await dataset('metrics')
 const round=await dataset('comparison').catch(()=>null)
 const scale=await dataset('scale').catch(()=>null)
 const small='qwen2.5-coder:3b'
 const strong=await dataset('strong').catch(()=>null)
 const extended=m=>!base.summary.some(x=>x.model===m)
 if(strong&&round)for(const key of ['summary','model_only','rows'])round[key]=[...round[key],...strong[key]]
 if(scale&&round){
  for(const key of ['summary','model_only','rows'])round[key]=[...scale.fallback[key],...scale[key],...round[key]]
 }
 const paired=new Map((round?.rows||[]).filter(r=>r.model===small).map(r=>[r.case,r]))
 const baseline=new Map(base.rows.map(r=>[r.model+' '+r.case,r]))
 const modes={
  base:'Original prompt with a single attempt and no regression example.',
  raw:'The same test excerpt and one retry were available to all four models. No repair rules are included in this view.',
  hybrid:'The agent can substitute an edit based on test evidence. The model-only tab separates the effect of those rules.'
 }
 let rows=[],activeMode=''
 function change(mode){
  activeMode=mode
  const summary=mode==='base'?base.summary:mode==='raw'?round.model_only:round.summary
  rows=mode==='base'?base.rows:mode==='raw'?round.rows.map(r=>({...r,prediction:r.raw,outcome:r.raw_outcome,method:'model'})):round.rows
  set('protocol',modes[mode])
  document.querySelectorAll('[data-version]').forEach(b=>{
   b.setAttribute('aria-pressed',String(b.dataset.version===mode))
   b.disabled=!round&&b.dataset.version!=='base'
  })
  const filter=el('modelFilter'), selected=filter.value
  filter.replaceChildren(new Option('All models',''),...summary.map(s=>new Option(s.model,s.model)))
  if(summary.some(s=>s.model===selected))filter.value=selected
  el('summary').replaceChildren()
  for(const s of summary){
   const card=node('div','')
   const hits=s.outcomes['reference AST']||0
   card.append(node('h3',s.model),node('b',hits+' / '+s.n),node('span','Reference AST matches · '+s.median+'s median · '+s.p95+'s p95'))
   if(mode!=='base'){
    const original=extended(s.model)?summary.find(b=>b.model===small):base.summary.find(b=>b.model===s.model)
    const delta=hits-(original.outcomes['reference AST']||0)
    card.append(node('small',(delta>0?'+':'')+delta+(extended(s.model)?' vs Qwen 3B, same protocol':' vs original prompt')))
   }
   el('summary').append(card)
  }
  const prev=el('outcome').value
  el('outcome').replaceChildren(new Option('All outcomes',''))
  const outcomes=new Set(rows.map(r=>r.outcome))
  for(const o of outcomes)el('outcome').add(new Option(o,o))
  if(outcomes.has(prev))el('outcome').value=prev
  draw()
 }
 function draw(){
  const filtered=rows.filter(r=>(!el('modelFilter').value||r.model===el('modelFilter').value)&&(r.case+' '+r.file+' '+r.model).toLowerCase().includes(el('query').value.toLowerCase())&&(!el('outcome').value||r.outcome===el('outcome').value))
  set('count',filtered.length+' results');el('rows').replaceChildren()
  for(const r of filtered){
   const tr=node('tr',''),id=node('td',''),src=node('td','')
   id.append(link(r.dataset,r.case));id.title=r.file;src.append(link(r.source,'Commit ↗'))
   const peek=node('details',''),button=node('summary','View prediction')
   const baseRow=baseline.get(r.model+' '+r.case)
   const comparison=extended(r.model)?'Qwen 3B: '+(activeMode==='raw'?paired.get(r.case).raw_outcome:paired.get(r.case).outcome):'Original result: '+baseRow.outcome
   const header=r.calls?('Selected by '+r.method+' · '+r.calls+' model call'+(r.calls===1?'':'s')+'\n'+comparison+'\n'):''
   peek.append(button,node('pre',header+r.file+'\n'+(r.prediction||'No usable replacement')))
   if(r.method&&r.method!=='model')peek.append(node('pre','Model output before rules\n'+(r.raw||'Empty')))
   src.append(peek)
   if(r.outcome==='reference AST')tr.className='match'
   tr.append(id,node('td',r.model),node('td',r.outcome),node('td',r.seconds+'s'),src)
   el('rows').append(tr)
  }
 }
 el('modelFilter').onchange=draw;el('query').oninput=draw;el('outcome').onchange=draw
 document.querySelectorAll('[data-version]').forEach(b=>b.onclick=()=>change(b.dataset.version))
 change(round?'hybrid':'base')
}
benchmark().catch(()=>set('count','Evidence file unavailable'))

async function showTrials(){
 const data=await dataset('repository'),cases=Object.entries(data.cases)
 const n=cases.length,ok=data.counts.verified||0,miss=data.counts.unresolved||0
 if(n!==105||!/^\d+$/.test(data.run))throw Error('Incomplete trial')
 set('trialScore',ok+' / '+n+' passed ('+(100*ok/n).toFixed(1)+'%) · '+miss+' unresolved · '+(n-ok-miss)+' blocked')
 el('trialRun').href='https://github.com/charanneelam123-dot/RepoPilot/actions/runs/'+data.run
 function drawTrials(){
  const list=el('trialList'),filter=el('trialFilter').value
  set('trialSources',data.localized+' first proposals matched the maintainer file. '+data.first+' passed on the first tested patch. Model retries added '+data.retries+' passes.')
  list.replaceChildren()
  for(const [id,r] of cases){
   const status=['verified','unresolved'].includes(r.status)?r.status:'blocked'
   if(filter&&filter!==status)continue
   const row=node('details','')
   const steps=r.attempts.map((a,i)=>a.path+' · Attempt '+(i+1)+' · '+a.status)
   const patch=r.edit?JSON.parse(r.edit).flatMap(e=>['','Before',e.before,'After',e.after]):[]
   row.append(node('summary',id+' · '+(status==='verified'?'passed · '+r.winner:status)),
    node('pre',['Maintainer file · '+r.reference_file,'Indexed Python files · '+r.files,...r.selectors,'Original · '+(r.baseline||r.status),'Maintainer · '+(r.maintainer||'not run'),...steps,...patch].join('\n')))
   list.append(row)
  }
 }
 el('trialFilter').onchange=drawTrials
 drawTrials()
 el('trialPanel').hidden=false
}
showTrials().catch(()=>console.warn('Regression evidence unavailable'))
