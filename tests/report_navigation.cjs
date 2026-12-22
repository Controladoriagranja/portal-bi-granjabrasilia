// Real filtering functions, minimal DOM fixtures, no API or network access.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(require('node:path').join(__dirname, '..', 'index.html'), 'utf8');
for (const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new vm.Script(match[1]);
class Element {
  constructor() { this.children=[]; this.dataset={}; this.value=''; this.hidden=false; this.attrs={}; this.style={setProperty:(k,v)=>{this[k]=v;}}; this.classList={toggle:(k,v)=>{this[k]=v;}}; }
  replaceChildren() { this.children=[]; }
  append(...els) { this.children.push(...els); }
  querySelector() { return this.children[0]; }
  getAttribute(k) { return this.attrs[k]; }
  add(el) { this.append(el); }
  addEventListener(name, fn) { this[name]=fn; }
  setAttribute(key, value) { this.attrs[key]=value; }
  focus() { this.focused=true; }
}
const elements = Object.fromEntries(['reportTabs','reportSectorToggle','reportSearch','reportSearchClear','reportResultsTitle','reportResultsCount','reportEmpty','allReportGrid'].map(id=>[id,new Element()]));
const menuEvents={};
const context=vm.createContext({
  window:{},
  document:{addEventListener:(key,fn)=>menuEvents[key]=fn,getElementById:id=>elements[id],createElement:()=>new Element(),querySelectorAll:()=>elements.reportTabs.children},
  Option:function(text,value){this.text=text;this.value=value;},
});
let source=html.slice(html.indexOf('function getUserReports()'),html.indexOf('function canOpenReportPage'));
source+=html.slice(html.indexOf("let activeSectorTab = 'all';"),html.indexOf('\nfunction accessCard(item)'));
vm.runInContext(`
 let currentUser={role:'admin'};
 let SECTORS=['b','a','private'];
 const db={reports:[
  {id:1,title:'Produ\u00e7\u00e3o',desc:'Ra\u00e7\u00e3o e aves',sector:'a'},
  {id:2,title:'Custos',desc:'Produ\u00e7\u00e3o mensal',sector:'b'},
  {id:3,title:'Confidencial',desc:'Privado',sector:'private'}]};
 function isUserManagementOnly(){return false;}
 function reportRoleAllowed(){return true;}
 function canAccessGeneralView(u){return u.role==='admin';}
 function sectorLabel(s){return s;}
 function sectorColor(s){return s==='a'?'#34d399':'#78152b';}
 function accessCard(x){return '['+x.report.id+']';}
 ${source}
 renderReportTabs();`,context);
let count=0;
function check(actual,expected){assert.deepEqual(actual,expected);count++;}
function run(code){return vm.runInContext(code,context);}
check(elements.allReportGrid.innerHTML,'[1][2][3]');
check(elements.reportTabs.children.map(b=>b.dataset.sector),['all','b','a','private']);
elements.reportTabs.children[2].children[0].change();
check(elements.allReportGrid.innerHTML,'[1]');
check(elements.reportTabs.children.filter(b=>b.children[0].checked).length,1);
elements.reportSearch.value='PRODUCAO';run("filterReportTab('all')");
check(elements.allReportGrid.innerHTML,'[1][2]');
run("filterReportTab('b')");check(elements.allReportGrid.innerHTML,'[2]');
elements.reportSearch.value='RACAO';run("filterReportTab('all')");check(elements.allReportGrid.innerHTML,'[1]');
elements.reportSearch.value='not found';run("filterReportTab('a')");check(elements.reportEmpty.hidden,false);
run('resetReportFilters()');check(elements.allReportGrid.innerHTML,'[1][2][3]');
run("currentUser={role:'sector',sectors:['a']};renderReportTabs()");
check(elements.allReportGrid.innerHTML,'[1]');check(elements.reportTabs.children.map(b=>b.dataset.sector),['all','a']);
run("filterReportTab('private')");check(elements.allReportGrid.innerHTML,'[1]');
elements.reportSearch.value='Confidencial';run("filterReportTab('all')");check(elements.allReportGrid.innerHTML,'');
run('clearReportSearch()');check(elements.reportSearch.focused,true);
run("currentUser={role:'sector',reportAccessMode:'specific',reportIds:[2]};renderReportTabs()");check(elements.allReportGrid.innerHTML,'[2]');
run("currentUser={role:'director'};renderReportTabs()");check(elements.allReportGrid.innerHTML,'[1][2][3]');
run("SECTORS.unshift('new');db.reports.push({id:4,title:'Novo',desc:'',sector:'new'});renderReportTabs()");
check(elements.reportTabs.children[1].dataset.sector,'new');
run("db.reports[0].sector='new';renderReportTabs();filterReportTab('new')");check(elements.allReportGrid.innerHTML,'[1][4]');
check(elements.reportTabs.children.some(b=>b.dataset.sector==='a'),false);
run("renderReportTabs();filterReportTab('new');filterReportTab('b')");
check(elements.allReportGrid.innerHTML,'[1][2][4]');
check(elements.reportTabs.children.filter(b=>b.children[0].checked).length,2);
run("filterReportTab('private')");
check(run('selectedReportSectors.size'),0);
check(elements.reportTabs.children[0].children[0].checked,true);
check(elements.allReportGrid.innerHTML,'[1][2][3][4]');
run("filterReportTab('new');filterReportTab('new')");check(run('selectedReportSectors.size'),0);
run("toggleReportSectorPicker()");check(elements.reportSectorToggle.attrs['aria-expanded'],'true');
run("toggleReportSectorPicker()");check(elements.reportSectorToggle.attrs['aria-expanded'],'false');
check(elements.reportTabs.children[1]['--chip-color'],undefined);
check(elements.reportTabs.children[1]['--chip-ink'],undefined);
assert(html.includes('class="nav-item sidebar-install" data-pwa-install'));
assert(!html.includes('<button type="button" class="pwa-install-button" data-pwa-install hidden>Instalar aplicativo</button>\n      <div class="topbar-actions"'));
console.log(`${count} checks passed; all inline scripts parsed. DOM and permission fixtures simulated.`);

// Desktop carousel geometry and reduced-motion behavior, without a browser.
const carouselTabs={scrollWidth:1800,clientWidth:900,scrollLeft:0,scrollTo(args){this.lastScroll=args;},getBoundingClientRect:()=>({left:0}),querySelectorAll(){return [0,90,230,420,650,920].map(left=>({hidden:false,getBoundingClientRect:()=>({left:left-this.scrollLeft+3})}));}};
const prev={},next={};let desktop=true,reduced=false;
const carousel=vm.createContext({
  document:{getElementById:id=>({reportTabs:carouselTabs,reportSectorPrev:prev,reportSectorNext:next})[id]},
  window:{matchMedia:query=>({matches:query.includes('min-width')?desktop:reduced})}
});
vm.runInContext(html.slice(html.indexOf('function updateReportSectorArrows()'),html.indexOf('function setupReportSectorCarousel()')),carousel);
const update=()=>vm.runInContext('updateReportSectorArrows()',carousel);
update();check(prev.hidden,true);check(next.hidden,false);
carouselTabs.scrollLeft=400;update();check(prev.hidden,false);check(next.hidden,false);
carouselTabs.scrollLeft=900;update();check(prev.hidden,false);check(next.hidden,true);
carouselTabs.scrollWidth=900;carouselTabs.scrollLeft=0;update();check(prev.hidden,true);check(next.hidden,true);
carouselTabs.scrollWidth=1800;desktop=false;update();check(prev.hidden,true);check(next.hidden,true);
desktop=true;vm.runInContext('scrollReportSectors(1)',carousel);check(carouselTabs.lastScroll.left,90);check(carouselTabs.lastScroll.behavior,'smooth');
carouselTabs.scrollLeft=230;reduced=true;vm.runInContext('scrollReportSectors(-1)',carousel);check(carouselTabs.lastScroll.left,90);check(carouselTabs.lastScroll.behavior,'instant');
console.log('14 carousel checks passed (simulated dimensions).');

run('toggleReportSectorPicker()');
elements.reportTabs.children[0].textContent='Todos';
elements.reportTabs.children[1].textContent='Matrizes';
run("searchReportSectors('MATRIZES')");check(elements.reportTabs.children[0].hidden,true);check(elements.reportTabs.children[1].hidden,false);
elements.reportSectorToggle.contains=()=>false;
menuEvents.pointerdown({target:{}});check(elements.reportSectorToggle.attrs['aria-expanded'],'false');
check(elements.reportTabs.children[0].hidden,false);
run('toggleReportSectorPicker()');
menuEvents.keydown({key:'Escape'});check(elements.reportSectorToggle.attrs['aria-expanded'],'false');check(elements.reportSectorToggle.focused,true);
console.log('6 mobile list checks passed (simulated DOM).');

carouselTabs.scrollLeft=90;vm.runInContext('scrollReportSectors(1)',carousel);check(carouselTabs.lastScroll.left,230);
carouselTabs.scrollLeft=120;vm.runInContext('scrollReportSectors(-1)',carousel);check(carouselTabs.lastScroll.left,90);
carouselTabs.scrollLeft=900;vm.runInContext('scrollReportSectors(1)',carousel);check(carouselTabs.lastScroll.left,900);
carouselTabs.scrollLeft=0;vm.runInContext('scrollReportSectors(-1)',carousel);check(carouselTabs.lastScroll.left,0);
console.log('4 additional single-sector boundary checks passed.');
