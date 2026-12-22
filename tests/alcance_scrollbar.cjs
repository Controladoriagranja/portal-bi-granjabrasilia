const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../integrations/frigorifico/frontend/assets/js/alcance-scrollbar.js'),'utf8');
let top=300;const frames=[],observers=[],events={};
const card={paddingBottom:'12px',borderBottomWidth:'1px'},shell={paddingBottom:'16px',marginBottom:'0px'};
const table={dataset:{},style:{},scrollLeft:350,getBoundingClientRect:()=>({top}),closest:s=>s==='.app-shell'?shell:card};
const win={innerHeight:900,addEventListener:(k,fn)=>events[k]=fn};
const sandbox={document:{getElementById:id=>id==='alcanceTabela'?table:null,querySelector:()=>({})},window:win,
getComputedStyle:el=>el,requestAnimationFrame:fn=>{frames.push(fn);return frames.length;},ResizeObserver:class{constructor(fn){observers.push(fn);}observe(){}}};
function flush(){while(frames.length)frames.shift()();}
vm.runInNewContext(source,sandbox);flush();
let count=0;function check(a,b){assert.equal(a,b);count++;}
check(table.style.maxHeight,'569px');check(table.style.overflow,'auto');check(table.scrollLeft,350);
win.innerHeight=700;events.resize();flush();check(table.style.maxHeight,'369px');
top=180;observers[0]();flush();check(table.style.maxHeight,'489px');
win.innerHeight=200;events.resize();flush();check(table.style.maxHeight,'80px');
win.visualViewport={offsetTop:0,height:500};events.resize();flush();check(table.style.maxHeight,'289px');
vm.runInNewContext(source,sandbox);check(observers.length,1);
check(source.includes('createElement'),false);check(source.includes('alcanceBottomScroll'),false);
console.log(`${count} checks passed: only native scrolling, viewport fit, resize, short screens, no horizontal reset (DOM simulated).`);
