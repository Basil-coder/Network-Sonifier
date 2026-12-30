"use strict";
const $ = id => document.getElementById(id);
const fmt = number => Math.round(number).toLocaleString();
const throughput = n => n >= 1e9 ? (n/1e9).toFixed(2)+" Gbps" : n >= 1e6 ? (n/1e6).toFixed(2)+" Mbps" : n >= 1e3 ? (n/1e3).toFixed(1)+" Kbps" : fmt(n)+" bps";
const timeLabel = s => new Date(s).toLocaleTimeString([], {hour12:false});
let state=null, ctx=null, oscillator=null, gain=null, enabled=false, lastEvent=0, sequence=-1;
const bars=[];
for(let i=0;i<42;i++){const bar=document.createElement("i");$("wave").append(bar);bars.push(bar);}
const volume=()=>Number($("volume").value)/100;
function silence(){if(gain && ctx) gain.gain.setTargetAtTime(0,ctx.currentTime,.03);}
function updateAudio(sample){
  if(!enabled || !ctx || !sample || state.status!=="running"){silence();return;}
  oscillator.frequency.setTargetAtTime(sample.sound.frequency,ctx.currentTime,.08);
  gain.gain.setTargetAtTime(sample.sound.intensity*volume()*.10,ctx.currentTime,.06);
}
function pulse(){
  if(!enabled || !ctx || ctx.state!=="running") return;
  for(let i=0;i<2;i++){
    const tone=ctx.createOscillator(), envelope=ctx.createGain(), t=ctx.currentTime+i*.20;
    tone.type="sine";tone.frequency.value=680;
    envelope.gain.setValueAtTime(0,t);
    envelope.gain.linearRampToValueAtTime(volume()*.12,t+.025);
    envelope.gain.linearRampToValueAtTime(0,t+.14);
    tone.connect(envelope).connect(ctx.destination);tone.start(t);tone.stop(t+.15);
    tone.onended=()=>{tone.disconnect();envelope.disconnect();};
  }
}
$("audio-toggle").addEventListener("click",async()=>{
  try{
    if(enabled){enabled=false;silence();await ctx.suspend();}
    else{
      const AudioContext=window.AudioContext||window.webkitAudioContext;
      if(!AudioContext) throw new Error("Web Audio isn't available in this browser.");
      if(!ctx){
        ctx=new AudioContext();oscillator=ctx.createOscillator();gain=ctx.createGain();
        oscillator.type="sine";oscillator.frequency.value=200;gain.gain.value=0;
        oscillator.connect(gain).connect(ctx.destination);oscillator.start();
      }
      await ctx.resume();enabled=true;lastEvent=state?.event_count||0;updateAudio(state?.latest);
    }
    $("audio-state").textContent=enabled?"Enabled":"Muted";
    $("audio-toggle").textContent=enabled?"Mute audio":"Enable audio";
    $("audio-message").textContent="";
  }catch(error){enabled=false;silence();$("audio-message").textContent=error.message;}
});
$("volume").addEventListener("input",()=>{$("volume-value").textContent=$("volume").value+"%";updateAudio(state?.latest);});
$("event-filter").addEventListener("change",renderEvents);
function renderEvents(){
  if(!state)return;
  const filter=$("event-filter").value;
  const events=state.events.filter(e=>filter==="all"||e.code===filter);
  const rows=$("event-rows");rows.replaceChildren();
  for(const e of events){
    const row=document.createElement("tr");
    const values=[timeLabel(e.timestamp),e.message,fmt(e.observed)+" / "+fmt(e.threshold)];
    for(const value of values){const td=document.createElement("td");td.textContent=value;row.append(td);}
    const severity=document.createElement("td"),badge=document.createElement("span");
    badge.className="event-badge";badge.textContent=e.severity;severity.append(badge);row.append(severity);rows.append(row);
  }
  $("empty-events").hidden=events.length>0;
  $("empty-events").textContent=filter==="all"?"No anomalies recorded.":"No events match this filter.";
}
function renderChart(){
  const canvas=$("chart"), w=canvas.clientWidth,h=canvas.clientHeight;
  if(!w||!h)return;
  const dpr=window.devicePixelRatio||1;canvas.width=w*dpr;canvas.height=h*dpr;
  const c=canvas.getContext("2d");c.scale(dpr,dpr);
  const history=state?.history||[], p={l:54,t:16,r:14,b:32},gw=Math.max(1,w-p.l-p.r),gh=Math.max(1,h-p.t-p.b);
  const max=Math.max(100,...history.flatMap(s=>[s.pps,s.rx_pps,s.tx_pps,s.baseline_threshold||0]));
  const raw=max/4, power=10**Math.floor(Math.log10(raw)), step=Math.ceil(raw/power)*power, ceiling=step*4;
  const x=i=>p.l+gw*i/Math.max(1,history.length-1),y=v=>p.t+gh-gh*v/ceiling;
  c.font="11px ui-monospace, monospace";c.textAlign="right";c.textBaseline="middle";
  for(let i=0;i<=4;i++){const v=i*step,yy=y(v);c.strokeStyle="#263344";c.lineWidth=1;c.beginPath();c.moveTo(p.l,yy);c.lineTo(w-p.r,yy);c.stroke();c.fillStyle="#99a8b9";c.fillText(fmt(v),p.l-7,yy);}
  for(const [key,color,dashed] of [["baseline_threshold","#ffd082",true],["rx_pps","#4ee2bb",false],["tx_pps","#75a6ff",false],["pps","#e6edf4",false]]){
    c.strokeStyle=color;c.lineWidth=dashed?1.25:2;c.setLineDash(dashed?[5,5]:[]);c.beginPath();let drawing=false;
    history.forEach((s,i)=>{if(s[key]==null){drawing=false;return;}if(drawing)c.lineTo(x(i),y(s[key]));else{c.moveTo(x(i),y(s[key]));drawing=true;}});
    c.stroke();c.setLineDash([]);
    if(history.length===1 && history[0][key]!=null){c.fillStyle=color;c.beginPath();c.arc(x(0),y(history[0][key]),2.5,0,Math.PI*2);c.fill();}
  }
  if(history.length){c.fillStyle="#99a8b9";c.textBaseline="bottom";c.textAlign="left";c.fillText(timeLabel(history[0].timestamp),p.l,h-4);c.textAlign="right";c.fillText(timeLabel(history.at(-1).timestamp),w-p.r,h-4);}
  else {c.textAlign="center";c.fillStyle="#99a8b9";c.fillText("Waiting for telemetry",p.l+gw/2,p.t+gh/2);}
}
function render(data){
  state=data;
  $("source").textContent=data.mode.toUpperCase()+(data.mode==="live"?" · "+data.interface:"");
  $("status").className="status "+data.status;
  $("status").replaceChildren(document.createElement("i"),document.createTextNode(" "+data.status));
  $("event-total").textContent=fmt(data.event_count);
  $("history").textContent=fmt(data.history.length)+" samples";
  $("chart-limit").textContent="Alert limit "+fmt(data.pps_limit)+" pps";
  const s=data.latest,notice=$("notice"); notice.className="notice"; 
  if(data.error){notice.classList.add("error");notice.textContent="Sampler error: "+data.error;}
  else if(data.status==="finished"){notice.textContent="Session finished. Historical data is still available.";}
  else if(!s){notice.textContent="Waiting for telemetry.";}
  else if(s.reset){notice.classList.add("warning");notice.textContent="Interface counters reset. Baseline restarted.";}
  else if(s.active_codes.length){notice.classList.add("warning");notice.textContent="Active anomalies: "+s.active_codes.map(x=>x.replaceAll("_"," ")).join(", ")+". Review the event stream.";}
  else if(data.mode==="demo"){notice.textContent="Simulation mode · Synthetic data — no live network traffic is being collected.";}
  else if(!s.baseline_ready){notice.textContent="Learning normal traffic · baseline requires "+data.warmup+" normal samples.";}
  else{notice.textContent="No active anomalies · aggregate network telemetry.";}
  if(s){
    $("pps").textContent=fmt(s.pps);$("bps").textContent=throughput(s.bps);
    $("errors").textContent=fmt(s.errors);$("drops").textContent=fmt(s.drops);
    $("pps-detail").textContent="RX "+fmt(s.rx_pps)+" · TX "+fmt(s.tx_pps);
    $("bps-detail").textContent="RX "+throughput(s.rx_bps)+" · TX "+throughput(s.tx_bps);
    $("last").textContent="Updated "+timeLabel(s.timestamp);
    $("frequency").textContent=fmt(s.sound.frequency);const percent=Math.round(s.sound.intensity*100);
    $("intensity").textContent=percent+"%";$("intensity-meter").value=percent;
    bars.forEach((bar,i)=>{
      const height=4+28*s.sound.intensity*Math.abs(Math.sin(i*.65+s.sequence*.55)*(0.7+0.3*Math.cos(i*.21)));
      // Inline styles are disallowed by CSP; use Web Animations for visual bar heights.
      if(bar.animate){bar.getAnimations().forEach(a=>a.cancel());bar.animate([{height:height+"px"},{height:height+"px"}],{duration:1000,fill:"forwards"});}
    });
    if(s.sequence!==sequence){sequence=s.sequence;updateAudio(s);}
    if(data.event_count>lastEvent && data.status==="running")pulse();
  }
  lastEvent=data.event_count;
  if(data.status!=="running")silence();
  renderChart();renderEvents();
}
async function poll(){
  try{
    const response=await fetch("/api/state",{cache:"no-store",signal:AbortSignal.timeout(4000)});
    if(!response.ok)throw new Error("HTTP "+response.status);
    render(await response.json());
  }catch(error){
    silence();sequence=-1;$("status").className="status error";
    $("status").textContent="Disconnected";$("notice").className="notice error";
    $("notice").textContent="Dashboard disconnected. Reconnecting…";
  }finally{setTimeout(poll,750);}
}
window.addEventListener("resize",renderChart);
window.addEventListener("pagehide",()=>{silence();if(ctx)ctx.close().catch(()=>{});});
renderChart();poll();
