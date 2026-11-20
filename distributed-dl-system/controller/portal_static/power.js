/* Shared portal login, escaping and API helpers; no browser MQTT or credentials. */
let powerPage='dashboard', powerOffset=0, powerView=null, powerTarget=null, powerBusy=false, powerRevision=0;
const powerLabels={REQUESTED:'Request submitted',VALIDATED:'Safety checks passed',DISPATCHED:'Command dispatched',
  DEVICE_ACKNOWLEDGED:'ESP32 acknowledged',PULSE_REPORTED:'Relay pulse reported',WAITING_FOR_NODE:'Waiting for worker',
  RECOVERED:'Worker recovered',SIMULATED_RECOVERY:'Simulated recovery · worker not verified',FAILED:'Failed',TIMED_OUT:'Timed out'};
const powerState=value=>({ONLINE:'Online',OFFLINE:'Offline',UNKNOWN:'Unknown',CONNECTED:'Connected',DISCONNECTED:'Disconnected',NOT_CONFIGURED:'Not configured'}[value]||'Unknown');
function closeNavigation(restore=true){
  $('navigation').hidden=true;$('nav-backdrop').hidden=true;
  $('menu-toggle').setAttribute('aria-expanded','false');$('menu-toggle').setAttribute('aria-label','Open navigation');
  if(restore&&!$('menu-toggle').hidden)$('menu-toggle').focus();
}
function toggleNavigation(){
  if(!$('navigation').hidden){closeNavigation();return;}
  $('navigation').hidden=false;$('nav-backdrop').hidden=false;
  $('menu-toggle').setAttribute('aria-expanded','true');$('menu-toggle').setAttribute('aria-label','Close navigation');
  $('menu-close').focus();
}
function resetPowerUI(){
  powerRevision++;powerView=null;powerTarget=null;powerOffset=0;powerPage='dashboard';
  $('menu-toggle').hidden=true;closeNavigation(false);
  $('power-screen').hidden=true;$('metrics-screen').hidden=true;
  $('power-nodes').innerHTML='';$('power-history').innerHTML='';
  if($('power-dialog').open)$('power-dialog').close();
}
function updateNavigation(){
  resetPowerUI();$('menu-toggle').hidden=!owner;
  if(owner)navigatePower(location.hash.slice(1)||'dashboard',false);
}
function navigatePower(page,focus=true){
  if(!owner)return;
  powerPage=['dashboard','remote-recovery','pi-metrics'].includes(page)?page:'dashboard';
  powerRevision++;closeNavigation(false);
  $('workspace').hidden=powerPage!=='dashboard';$('power-screen').hidden=powerPage!=='remote-recovery';$('metrics-screen').hidden=powerPage!=='pi-metrics';
  document.querySelectorAll('[data-page]').forEach(link=>{
    if(link.dataset.page===powerPage)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');
  });
  if(focus){if(powerPage==='remote-recovery')$('power-title').focus();else if(powerPage==='pi-metrics')$('metrics-title').focus();else $('new-job').focus();}
  if(powerPage==='remote-recovery'){
    $('power-nodes').innerHTML='<p class="power-empty">Loading worker observations…</p>';
    loadPower();
  }
}
$('menu-toggle').onclick=toggleNavigation;$('menu-close').onclick=()=>closeNavigation();$('nav-backdrop').onclick=()=>closeNavigation();
document.addEventListener('keydown',event=>{
  if($('navigation').hidden)return;
  if(event.key==='Escape'){event.preventDefault();closeNavigation();}
  if(event.key==='Tab'){
    const focusable=[$('menu-toggle'),$('menu-close'),...$('navigation').querySelectorAll('a')];
    const index=focusable.indexOf(document.activeElement);
    if(event.shiftKey&&index<=0){event.preventDefault();focusable.at(-1).focus();}
    else if(!event.shiftKey&&index===focusable.length-1){event.preventDefault();focusable[0].focus();}
  }
});
document.querySelectorAll('[data-page]').forEach(link=>link.addEventListener('click',()=>{
  if(location.hash==='#'+link.dataset.page)navigatePower(link.dataset.page);
}));
window.addEventListener('hashchange',()=>navigatePower(location.hash.slice(1)));
function operationHTML(operation){
  if(!operation)return '<p class="muted small">No recovery requests recorded.</p>';
  return `<div class="power-operation"><strong>${operation.simulated?'SIMULATION · ':''}${esc(powerLabels[operation.status]||operation.status)}</strong><ol>${operation.events.map(event=>`<li>${esc(powerLabels[event.status]||event.status)} · ${esc(stamp(event.recorded_at))}</li>`).join('')}</ol>${operation.error_message?`<p>${esc(operation.error_message)}</p>`:''}</div>`;
}
function powerCards(view){
  return view.nodes.length?view.nodes.map(node=>`<article class="panel power-card"><div class="section-title"><h2>${esc(node.id)}</h2><span class="badge">${view.simulated?'MOCK DEVICE':'ESP32'}</span></div>
    <dl><dt>Node agent</dt><dd class="power-status ${esc(node.agent_status)}">${powerState(node.agent_status)}</dd><dt>ESP32${view.simulated?' (simulated)':''}</dt><dd class="power-status ${esc(node.esp32.status)}">${powerState(node.esp32.status)}</dd>
    <dt>Last node heartbeat</dt><dd>${esc(stamp(node.last_node_heartbeat))}</dd><dt>Last ESP32 heartbeat${view.simulated?' (simulated)':''}</dt><dd>${esc(stamp(node.esp32.last_heartbeat_at))}</dd><dt>Physical power</dt><dd>Unknown · no sensor</dd><dt>IP address</dt><dd>${esc(node.ip)}</dd><dt>Assigned job</dt><dd>${esc(node.current_job||'None reported')}</dd><dt>Device</dt><dd>${esc(node.esp32.device_id||'Not configured')}</dd></dl>
    <p class="muted small">${esc(node.blocked_reason||'Independent shutdown check and confirmation required.')}</p><button data-wake="${esc(node.id)}" ${node.can_wake?'':'disabled'}>${view.simulated?'Simulate Power ON':'Power ON'}</button>${operationHTML(node.last_recovery)}</article>`).join(''):'<p class="power-empty">No workers are registered in this installation.</p>';
}
async function loadPower(){
  if(!owner||powerPage!=='remote-recovery'||powerBusy)return;
  if(!isAdmin){$('power-mode').textContent='Remote Recovery is available to administrators.';$('power-nodes').innerHTML='';$('power-history').innerHTML='';return;}
  powerBusy=true;const revision=authRevision, generation=powerRevision;
  try{
    const [view,history]=await Promise.all([api('/power/nodes'),api('/power/history?'+new URLSearchParams({limit:20,offset:powerOffset}))]);
    if(!owner||revision!==authRevision||generation!==powerRevision)return;
    powerView=view;$('power-error').hidden=true;
    $('power-mode').textContent=view.simulated?'MOCK MODE · ESP32 heartbeats and relay receipts are simulated. Worker status comes from real agent checks. No physical commands are sent.':'REAL MQTT MODE · Each authorized action can press a physical power button. Unreachable does not mean powered off.';
    $('power-nodes').innerHTML=powerCards(view);
    $('power-nodes').querySelectorAll('[data-wake]').forEach(button=>button.onclick=()=>openPowerConfirmation(button.dataset.wake));
    $('power-history').innerHTML=history.items.length?table(['Request ID','Node / mode','Requested by','Requested at','Command result','Recovery outcome','Duration'],history.items.map(row=>`<tr><td>${esc(row.id)}</td><td>${esc(row.node_id)} / ${esc(row.mode)}</td><td>${esc(row.requested_by)}</td><td>${esc(stamp(row.requested_at))}</td><td>${row.pulse_reported_at?'Pulse reported':row.device_acknowledged_at?'Acknowledged':row.command_dispatched_at?'Dispatch attempted':'Not dispatched'}</td><td>${esc(powerLabels[row.status]||row.status)}${row.error_message?'<br>'+esc(row.error_message):''}</td><td>${Number.isFinite(row.recovery_duration)?esc(row.recovery_duration.toFixed(1))+' s':'—'}</td></tr>`)):'<p class="power-empty">No recovery requests yet.</p>';
    $('power-previous').disabled=powerOffset===0;$('power-next').disabled=!history.has_more;$('power-page').textContent='Page '+(powerOffset/20+1);
  }catch(error){
    if(owner&&revision===authRevision&&generation===powerRevision){powerView=null;$('power-nodes').innerHTML='';$('power-history').innerHTML='';$('power-error').textContent=error.message;$('power-error').hidden=false;}
  }finally{powerBusy=false;}
}
function openPowerConfirmation(nodeId){
  const node=powerView?.nodes.find(node=>node.id===nodeId);if(!isAdmin||!node?.can_wake)return;
  powerTarget=nodeId;$('power-target').textContent=`Target: ${nodeId} · Agent: ${powerState(node.agent_status)} · ESP32: ${powerState(node.esp32.status)}`;
  $('power-confirm-mode').textContent=powerView.simulated?'Simulation only. No hardware pulse will occur.':'Real hardware · one '+powerView.pulse_ms+' ms pulse. Never automatically retried.';
  $('power-confirm').checked=false;$('power-send').disabled=true;$('power-confirm-error').hidden=true;$('power-dialog').showModal();
}
$('power-confirm').onchange=()=>{$('power-send').disabled=!$('power-confirm').checked;};
$('power-cancel').onclick=()=>{$('power-dialog').close();powerTarget=null;};
$('power-form').addEventListener('submit',async event=>{
  event.preventDefault();if(!$('power-confirm').checked||!powerTarget)return;
  const revision=authRevision, target=powerTarget;$('power-send').disabled=true;
  try{
    await api('/power/nodes/'+encodeURIComponent(target)+'/wake',{method:'POST',body:{confirmed_shutdown:true,expected_mode:powerView.mode}});
    if(!owner||revision!==authRevision)return;
    $('power-dialog').close();powerTarget=null;powerOffset=0;await loadPower();
  }catch(error){if(owner&&revision===authRevision){$('power-confirm-error').textContent=error.message;$('power-confirm-error').hidden=false;}}
  finally{if(owner&&revision===authRevision)$('power-send').disabled=!$('power-confirm').checked;}
});
$('power-refresh').onclick=loadPower;
$('power-previous').onclick=()=>{powerOffset=Math.max(0,powerOffset-20);loadPower();};
$('power-next').onclick=()=>{powerOffset+=20;loadPower();};
setInterval(loadPower,3000);
if(owner)updateNavigation();
