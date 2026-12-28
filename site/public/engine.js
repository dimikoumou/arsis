/* The app's engine in a web worker: Python and numpy from Pyodide, our own files from engine.json. Songs stay here. */
const CDN='https://cdn.jsdelivr.net/pyodide/v314.0.8/full/';let web;
const boot=(async()=>{const [{loadPyodide},files]=await Promise.all([import(CDN+'pyodide.mjs'),fetch('engine.json').then(r=>{if(!r.ok)throw Error('engine');return r.json()})]);
 const py=await loadPyodide({indexURL:CDN});await py.loadPackage('numpy',{messageCallback(){}});
 for(const [f,s] of Object.entries(files)){const p='/engine/'+f;py.FS.mkdirTree(p.slice(0,p.lastIndexOf('/')));py.FS.writeFile(p,s)}
 py.runPython("import sys; sys.path.insert(0, '/engine')");web=py.pyimport('web')})();
let line=boot;boot.then(()=>postMessage({ready:1}),e=>postMessage({ready:0,error:String(e)}));
onmessage=({data:{id,f,a}})=>{line=line.catch(()=>{}).then(async()=>{await boot;try{postMessage({id,r:JSON.parse(web[f](...a))})}catch(e){console.error(e);postMessage({id,error:String(e)})}}).catch(e=>postMessage({id,error:String(e)}))};
