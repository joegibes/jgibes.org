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
    setLight(i,name.endsWith('turn_off')||name.endsWith('toggle')&&levels[i]?0:+data.brightness_pct||memory[i]);
    status.value=names[i]+(levels[i]?' · '+levels[i]+'%':' off');
  } else if(name==='scene.turn_on') {
    const dusk=id.endsWith('dusk');
    (dusk?[25,0,12,0,0,0]:[100,100,100,100,100,100]).forEach((n,i)=>setLight(i,n));
    status.value=dusk?'Dusk':'Sunrise';
  } else if(id==='climate.demo_air') {
    ui.state(id,data.temperature?'temperature':'',data.temperature||data.hvac_mode);
    status.value=data.temperature?data.temperature+'°':data.hvac_mode;
  }
}
function draw(t) {
  frameId=0;
  ui.frame(ctx,Math.min(50,Math.max(1,Math.round(t-last))));
  last=t;
  for(const action of ui.actions()) handle(action);
  if(t<until) frameId=requestAnimationFrame(draw);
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
async function start(){
  const {openPreview}=await import('./preview.js');
  ui=await openPreview();
  const error=ui.layout(JSON.stringify(layout));
  if(error) throw Error(error);
  ui.clock(1118,3);
  levels.forEach((n,i)=>setLight(i,n));
  for(const row of layout.pages[2].rows) ui.state(row.entity,'','unknown');
  ui.state(layout.weather,'','partlycloudy');
  ui.state(layout.weather,'temperature','61');
  ui.state('climate.demo_air','','heat');
  ui.state('climate.demo_air','temperature','70');
  ui.state('climate.demo_air','current_temperature','68');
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
new IntersectionObserver(([entry],observer)=>{
  if(!entry.isIntersecting)return;
  observer.disconnect();
  start().catch(e=>{status.value='Live demo unavailable';console.error(e)});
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


