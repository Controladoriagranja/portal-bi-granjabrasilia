const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../integrations/frigorifico/frontend/assets/js/alcance-scrollbar.js'), 'utf8');
const nodes = {}, frames = [], mutations = [], resizes = [];
function element() {
  return {style:{},children:[],events:{},attrs:{},scrollLeft:0,
    append(e){this.children.push(e);if(e.id)nodes[e.id]=e;},
    setAttribute(k,v){this.attrs[k]=v;},addEventListener(k,v){this.events[k]=v;},
    get clientWidth(){return parseFloat(this.style.width)||0;}};
}
let rect={left:20,top:250,bottom:1500};
const table=element();
Object.defineProperty(table,'clientWidth',{value:900,writable:true});
Object.assign(table,{scrollWidth:2200,clientLeft:1,getBoundingClientRect:()=>rect,firstElementChild:element()});
nodes.alcanceTabela=table;
const win=element();win.innerHeight=800;
const document={getElementById:k=>nodes[k],createElement:element,head:element(),body:element(),documentElement:{clientWidth:1000}};
const sandbox={window:win,document,requestAnimationFrame:fn=>{frames.push(fn);return frames.length;},
  ResizeObserver:class{constructor(fn){resizes.push(fn);}observe(){}disconnect(){}},
  MutationObserver:class{constructor(fn){mutations.push(fn);}observe(){}}};
function flush(){while(frames.length)frames.shift()();}
vm.runInNewContext(source,sandbox);flush();
let count=0;function check(a,b){assert.equal(a,b);count++;}
const bar=nodes.alcanceBottomScroll;
check(bar.hidden,false);check(bar.style.left,'21px');check(bar.style.width,'900px');
check(bar.children[0].style.width,'2200px');
bar.scrollLeft=420;bar.events.scroll();check(table.scrollLeft,420);
table.scrollLeft=880;table.events.scroll();check(bar.scrollLeft,880);
rect.bottom=760;win.events.scroll();flush();check(bar.hidden,true);
rect.bottom=1500;rect.top=900;win.events.scroll();flush();check(bar.hidden,true);
rect.top=250;table.scrollWidth=900;resizes[0]();flush();check(bar.hidden,true);
table.scrollWidth=2600;mutations[0]();flush();check(bar.hidden,false);check(bar.children[0].style.width,'2600px');
table.clientWidth=340;rect.left=12;resizes[0]();flush();check(bar.style.width,'340px');
check(bar.children[0].style.width,'2600px');
win.visualViewport={height:500,offsetTop:0};win.events.resize();flush();check(bar.style.bottom,'300px');
check(bar.attrs['aria-controls'],'alcanceTabela');
vm.runInNewContext(source,sandbox);check(document.body.children.length,1);
console.log(`${count} checks passed: scroll sync, viewport position, resize, updates, no overflow, idempotence (DOM simulated).`);
