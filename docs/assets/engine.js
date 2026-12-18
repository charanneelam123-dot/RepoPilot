const wait=ms=>new Promise(r=>setTimeout(r,ms))
self.onmessage=async({data:{i,src,patch}})=>{
 try{
 importScripts('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js')
 const py=await loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'})
 const tests=[
 '[(add(2,3),5),(add(-4,2),-2),(add(0,0),0),(add(9,-2),7)]',
 '[(matches("false"),False),(matches("ls"),True),(matches("ls src"),True),(matches("ls -a"),False)]',
 '[(parse(123),123),(parse("1,200"),1200),(parse(None),None),(parse("0"),0)]'
 ]
 function check(code){
 try{const cases=JSON.parse(py.runPython(code+'\nimport json\njson.dumps('+tests[i]+')'))
 return cases.map(([v,t])=>v===t?'PASS   '+v:'FAIL   expected '+t+', got '+v)
 }catch(e){return ['FAIL   '+String(e).trim().split('\n').at(-1)]}}
 const before=check(src)
 if(!before.some(t=>t.startsWith('FAIL')))throw Error('No failure reproduced')
 let log='ORIGINAL\n'+before.join('\n')
 postMessage({n:1,title:'FAILURE REPRODUCED',log});await wait(950)
 postMessage({n:2,title:'APPLYING EDIT',log});await wait(850)
 postMessage({n:3,title:'VERIFYING',log});await wait(600)
 const after=check(patch)
 if(after.some(t=>t.startsWith('FAIL')))throw Error(after.join('\n'))
 postMessage({n:4,title:'READY FOR REVIEW',log:log+'\n\nPATCHED\n'+after.join('\n')})
 }catch(e){postMessage({error:String(e)})}
}
