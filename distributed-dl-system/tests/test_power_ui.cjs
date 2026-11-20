/* Execute actual browser scripts with a DOM/fetch harness; no hardware/network. */
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path');
async function run(){
  const elements=new Map(),documentEvents={},windowEvents={},links=[];
  function element(id){
    if(!elements.has(id))elements.set(id,{id,value:'all',hidden:true,innerHTML:'',textContent:'',checked:false,disabled:false,open:false,attrs:{},events:{},
      setAttribute(k,v){this.attrs[k]=v;},removeAttribute(k){delete this.attrs[k];},focus(){document.activeElement=this;},
      addEventListener(k,v){this.events[k]=v;},querySelectorAll(selector){return id==='navigation'&&selector==='a'?links:[];},querySelector(){return null;},
      showModal(){this.open=true;},close(){this.open=false;}});
    return elements.get(id);
  }
  const document={activeElement:null,getElementById:element,querySelectorAll:()=>links,addEventListener:(k,v)=>{documentEvents[k]=v;}};
  for(const page of ['dashboard','remote-recovery','pi-metrics']){const link=element(page+'-link');link.dataset={page};links.push(link);}
  const context=vm.createContext({document,window:{addEventListener:(k,v)=>{windowEvents[k]=v;}},location:{hash:''},
    setInterval(){},URLSearchParams,FormData:class{},fetch:async()=>({ok:true,status:200,json:async()=>({owner:null,csrf:'test'})})});
  for(const file of ['portal.js','power.js'])new vm.Script(fs.readFileSync(path.join(__dirname,'../controller/portal_static',file),'utf8')).runInContext(context);
  await new Promise(resolve=>setImmediate(resolve));const evaluate=code=>vm.runInContext(code,context);
  evaluate("owner='operator';isAdmin=true;csrf='test';updateNavigation()");
  assert.equal(element('navigation').hidden,true);assert.equal(element('workspace').hidden,false);
  element('menu-toggle').onclick();assert.equal(element('navigation').hidden,false);assert.equal(element('menu-toggle').attrs['aria-expanded'],'true');
  assert.equal(document.activeElement.id,'menu-close');
  let prevented=false;document.activeElement=links.at(-1);
  documentEvents.keydown({key:'Tab',shiftKey:false,preventDefault(){prevented=true;}});assert.ok(prevented);assert.equal(document.activeElement.id,'menu-toggle');
  documentEvents.keydown({key:'Escape',preventDefault(){}});assert.equal(element('navigation').hidden,true);
  element('menu-toggle').onclick();element('menu-toggle').onclick();assert.equal(element('navigation').hidden,true);
  element('menu-toggle').onclick();element('nav-backdrop').onclick();assert.equal(element('navigation').hidden,true);
  evaluate("navigatePower('pi-metrics')");assert.equal(element('metrics-screen').hidden,false);assert.equal(element('workspace').hidden,true);
  evaluate("navigatePower('dashboard')");assert.equal(element('workspace').hidden,false);
  const node={id:'pi02',agent_status:'OFFLINE',esp32:{status:'CONNECTED',device_id:'mock-pi02',last_heartbeat_at:1},
    last_node_heartbeat:null,ip:'127.0.0.2',current_job:null,last_recovery:null,can_wake:true,blocked_reason:null};
  const view={simulated:true,mode:'mock',pulse_ms:350,nodes:[node,{...node,id:'pi03',agent_status:'ONLINE',can_wake:false}]};
  context.view=view;
  let html=evaluate('powerCards(view)');for(const text of ['MOCK DEVICE','Unknown · no sensor','Simulate Power ON','Offline','Online','disabled'])assert.ok(html.includes(text),text);
  context.malicious={...view,nodes:[{...node,id:'<img src=x onerror=alert(1)>',current_job:'<script>evil</script>'}]};
  html=evaluate('powerCards(malicious)');assert.ok(html.includes('&lt;img'));assert.ok(!html.includes('<img'));assert.ok(!html.includes('<script>'));
  context.fetch=async url=>({ok:true,status:200,json:async()=>url.startsWith('/api/power/history')?{items:[],has_more:false}:view});
  evaluate("navigatePower('remote-recovery')");await new Promise(resolve=>setImmediate(resolve));
  assert.equal(element('power-screen').hidden,false);assert.ok(element('power-mode').textContent.includes('MOCK MODE'));
  evaluate("openPowerConfirmation('pi03')");assert.equal(element('power-dialog').open,false);
  evaluate("openPowerConfirmation('pi02')");assert.equal(element('power-dialog').open,true);assert.equal(element('power-send').disabled,true);
  element('power-confirm').checked=true;element('power-confirm').onchange();assert.equal(element('power-send').disabled,false);
  let command;context.fetch=async(url,options)=>{command={url,...options};return {ok:true,status:202,json:async()=>({status:'DISPATCHED'})};};
  evaluate("powerPage='dashboard'");await element('power-form').events.submit({preventDefault(){}});
  assert.equal(command.url,'/api/power/nodes/pi02/wake');assert.equal(command.headers['X-CSRF-Token'],'test');assert.deepEqual(JSON.parse(command.body),{confirmed_shutdown:true,expected_mode:'mock'});
  let release;context.fetch=async url=>new Promise(resolve=>{if(url.includes('/nodes'))release=()=>resolve({ok:true,json:async()=>view});else resolve({ok:true,json:async()=>({items:[],has_more:false})});});
  evaluate("powerPage='remote-recovery'");const pending=evaluate('loadPower()');evaluate('showLogin()');release();await pending;
  assert.equal(element('power-screen').hidden,true);assert.equal(element('power-nodes').innerHTML,'');assert.equal(element('menu-toggle').hidden,true);
  evaluate("owner='student';isAdmin=false;powerPage='remote-recovery'");await evaluate('loadPower()');assert.ok(element('power-mode').textContent.includes('administrators'));
  return 'PASS: navigation toggle, Escape/outside-click/focus, routes, mock labels, escaping, confirmation, CSRF and logout race';
}
module.exports={run};if(require.main===module)run().then(console.log).catch(error=>{console.error(error);process.exitCode=1;});
