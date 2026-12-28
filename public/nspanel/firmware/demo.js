const canvas = document.querySelector('canvas'), ctx = canvas.getContext('2d');
const status = document.querySelector('output');
const names = ['Arc','Globe','Neon','Bloom','Halo','Muse'];
const lamps = names.map((name,i)=>({
  name, entity:'light.demo_'+i, icon:['floor_lamp','table_lamp','palette','local_florist','wall_lamp','music_note'][i]
}));
const button = (i,scene)=>({
  label:names[i], entity:lamps[i].entity, hint:'Hold: '+scene,
  press:{action:'light.toggle',entity:lamps[i].entity},
  hold:{action:'scene.turn_on',entity:'scene.demo_'+scene.toLowerCase()}
});
export const layout = {
  version:1, weather:'weather.demo_sky',
  pages:[
    {type:'lights', title:'Lights', icon:'lightbulb', tiles:lamps},
    {type:'climate', title:'Climate', icon:'thermostat',entity:'climate.demo_air'},
    {type:'list', title:'Scenes', icon:'wb_twilight',rows:['Dusk','Sunrise'].map((name,i)=>({
      name,entity:'scene.demo_'+name.toLowerCase(),icon:i?'lightbulb':'wb_twilight',button:'Start',
      detail:i?'All lights up':'A soft glow'
    }))}
  ], buttons:{left:button(0,'Dusk'),right:button(1,'Sunrise')}
};
let ui, active, until=0, last=0, frameId;
let current=layout, mode='heat', target='70';
const miss=document.querySelector('#miss');
let dropNext=false, missedId='', deadline=0;
function arm(on){
  dropNext=on;
  miss.setAttribute('aria-pressed',String(on));
  miss.textContent=on?'Cancel test':'Miss a reply';
  status.value=on?'Tap a light to simulate no reply':'Tap a tile or drag the slider';
}
miss.onclick=()=>arm(!dropNext);
document.querySelector('#test-miss').onclick=async()=>{
  await startOnce();
  const page=current.pages.findIndex(p=>p.type==='lights' && p.tiles?.length);
  if(missedId)return;
  if(page<0){status.value='Add a light in the editor first'}
  else {ui.rest(false);ui.page(page);animate();arm(true)}
  document.querySelector('#panel').scrollIntoView({block:'center'});
};
let levels=[75,0,40,0,0,55], memory=[75,60,40,85,50,55];
function setLight(i,n) {
  levels[i]=n;
  if(n) memory[i]=n;
  const id=lamps[i].entity;
  ui.state(id,'',n?'on':'off');
  if(n) ui.state(id,'brightness',String(Math.round(n*2.55)));
  document.documentElement.style.setProperty('--power',Math.min(1,.14+levels.reduce((a,b)=>a+b)/355));
}
function handle({name,data}) {
  const id=data.entity_id, i=lamps.findIndex(l=>l.entity===id);
  if(i>=0) {
    if(dropNext && !missedId && name.startsWith('homeassistant.turn_')){
      arm(false);
      missedId=id;
      miss.disabled=true;
      deadline=performance.now()+8000;
      return;
    }
    if(id===missedId){missedId='';miss.disabled=false}
    setLight(i,name.endsWith('turn_off')||name.endsWith('toggle')&&levels[i]?0:+data.brightness_pct||memory[i]);
    const tile=current.pages.flatMap(p=>p.tiles||[]).find(t=>t.entity===id);
    status.value=(tile?.name||names[i])+(levels[i]?' · '+levels[i]+'%':' off');
  } else if(name==='scene.turn_on' && layout.pages[2].rows.some(row=>row.entity===id)) {
    const dusk=id.endsWith('dusk');
    (dusk?[25,0,12,0,0,0]:[100,100,100,100,100,100]).forEach((n,i)=>setLight(i,n));
    status.value=dusk?'Dusk':'Sunrise';
  } else if(id==='climate.demo_air' && (data.temperature||data.hvac_mode)) {
    if(data.temperature) target=data.temperature;
    else mode=data.hvac_mode;
    ui.state(id,data.temperature?'temperature':'',data.temperature||data.hvac_mode);
    status.value=data.temperature?data.temperature+'°':data.hvac_mode;
  } else status.value='Custom action · preview only';
}
function draw(t) {
  frameId=0;
  ui.frame(ctx,Math.min(missedId?9000:50,Math.max(1,Math.floor(t)-Math.floor(last))));
  last=t;
  for(const action of ui.actions()) handle(action);
  if(missedId){
    // Run the firmware's confirmation timer. Only the missing reply is simulated.
    ui.clock(1118,3);
    status.value='No reply · '+Math.max(0,Math.ceil((deadline-t)/1000))+'s';
    if(t>=deadline+180){
      missedId='';
      miss.disabled=false;
      status.value='Back to the last confirmed state';
      until=t+500;
    }
  }
  if(t<until||missedId) frameId=requestAnimationFrame(draw);
}
function animate(){
  until=performance.now()+650;
  if(!frameId) frameId=requestAnimationFrame(draw);
}
function point(e,down){
  const r=canvas.getBoundingClientRect();
  ui.pointer(Math.round((e.clientX-r.x)*320/r.width),Math.round((e.clientY-r.y)*480/r.height),down);
  animate();
}
function applyLayout(next){
  const error=ui.layout(JSON.stringify(next));
  if(error)return error;
  missedId='';
  miss.disabled=false;
  arm(false);
  current=next;
  ui.rest(false);
  ui.page(0);
  ui.clock(1118,3);
  canvas.style.filter='brightness('+Math.min(1,ui.brightness()/80)+')';
  levels.forEach((n,i)=>setLight(i,n));
  for(const row of layout.pages[2].rows) ui.state(row.entity,'','unknown');
  ui.state(layout.weather,'','partlycloudy');
  ui.state(layout.weather,'temperature','61');
  ui.state('climate.demo_air','',mode);
  ui.state('climate.demo_air','temperature',target);
  ui.state('climate.demo_air','current_temperature','68');
  document.querySelectorAll('.key').forEach((b,i)=>{
    const side=i?'right':'left', key=next.buttons?.[side];
    b.setAttribute('aria-label',[side+' button',key?.label,key?.hint].filter(Boolean).join(', '));
  });
  animate();
  return '';
}
async function start(){
  const {openPreview}=await import('./preview.js');
  ui=await openPreview();
  const error=applyLayout(layout);
  if(error)throw Error(error);
  canvas.onpointerdown=e=>{
    if(active!=null)return;
    active=e.pointerId;
    canvas.setPointerCapture(active);
    point(e,true);
  };
  canvas.onpointermove=e=>{if(e.pointerId===active)point(e,true)};
  canvas.onpointercancel=canvas.onpointerup=e=>{
    if(e.pointerId===active){active=null;point(e,false)}
  };
  document.querySelectorAll('.key').forEach((b,i)=>{
    let timer,held;
    function press(long){ui.press(i,long);animate()}
    b.onpointerdown=e=>{
      b.setPointerCapture(e.pointerId);
      held=false;
      timer=setTimeout(()=>{held=true;press(true)},550);
    };
    b.onpointercancel=b.onpointerup=()=>clearTimeout(timer);
    b.oncontextmenu=e=>e.preventDefault();
    b.onclick=e=>{if(!held||!e.detail)press(e.shiftKey)};
  });
  document.querySelector('#clock').onclick=()=>{ui.rest(!ui.resting());animate()};
  animate();
  canvas.classList.add('ready');
}
let boot;
function startOnce(){return boot??=start()}
new IntersectionObserver(([entry],observer)=>{
  if(!entry.isIntersecting)return;
  observer.disconnect();
  startOnce().catch(e=>{status.value='Live demo unavailable';console.error(e)});
}).observe(canvas);

const motion=matchMedia('(prefers-reduced-motion: reduce)');
for(const film of document.querySelectorAll('video')){
  const control=film.parentNode.querySelector('button');
  let visible=false,manual;
  function sync(){
    if(visible && (manual??!motion.matches))film.play().catch(()=>{});
    else film.pause();
  }
  control.onclick=()=>{manual=film.paused;sync()};
  film.onplay=()=>control.textContent='Pause';
  film.onpause=()=>control.textContent='Play';
  motion.addEventListener('change',()=>{manual=undefined;sync()});
  new IntersectionObserver(([e])=>{visible=e.isIntersecting;sync()},{threshold:.2}).observe(film);
}



// A local substitute for Home Assistant. No device or storage APIs are used.
let editor, revision=0, historyData={};
const studio=document.querySelector('#studio');
function demoHome(){
  const states={};
  function add(id,name,state,attributes={}){
    states[id]={entity_id:id,state,attributes:{friendly_name:name,...attributes}};
  }
  lamps.forEach(({name,entity},i)=>add(entity,name,levels[i]?'on':'off',{
    supported_color_modes:['brightness'],brightness:Math.round(memory[i]*2.55)
  }));
  for(const row of layout.pages[2].rows)add(row.entity,row.name,'unknown');
  add(layout.weather,'Demo weather','partlycloudy',{temperature:61});
  add('climate.demo_air','Air',mode,{temperature:Number(target),current_temperature:68});
  return {
    states,entities:{},areas:{},devices:{},services:{esphome:{demo_set_layout:{},demo_get_layout:{}}},
    async callService(domain,service,data){
      if(service==='demo_get_layout')return {response:{layout:JSON.stringify(current),version:String(revision)}};
      if(service!=='demo_set_layout')throw Error('Unsupported demo action');
      const error=applyLayout(JSON.parse(data.layout));
      if(!error){
        revision++;
        status.value='Your layout · Try a control';
      }
      return {response:{error,version:String(revision)}};
    },
    async callWS(message){
      if(message.type==='frontend/set_system_data')historyData=structuredClone(message.value);
      return {value:structuredClone(historyData)};
    }
  };
}
for(const trigger of document.querySelectorAll('[data-edit]')){
  trigger.onclick=async()=>{
    studio.showModal();
    try{
      await Promise.all([startOnce(),import('./editor.js')]);
      if(!studio.open)return;
      editor??=document.createElement('nspanel-editor');
      studio.append(editor);
      editor.tab=trigger.dataset.edit;
      editor.hass=demoHome();
      if(editor.draft) editor.render();
      editor.scrollTop=0;
    }catch{
      studio.querySelector('span').textContent='Editor unavailable. Reload to retry.';
    }
  };
}
studio.onclose=()=>editor?.remove();
studio.querySelector('button').onclick=()=>{
  studio.close();
  document.querySelector('#panel').scrollIntoView({block:'center'});
};
