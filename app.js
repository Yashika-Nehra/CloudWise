const $=id=>document.getElementById(id);
let cfg, last, saved=[];
const profiles={campus:[10,8,8,8,10,20,45,90,140,180,200,190,160,180,210,200,160,120,80,55,40,25,18,12],steady:Array(24).fill(70),burst:[15,15,15,15,15,15,20,20,25,25,30,30,40,40,45,50,65,100,180,250,220,150,60,25]};
const money=n=>"â‚¹"+n.toLocaleString("en-IN",{maximumFractionDigits:2});
function hours(values){$("hours").replaceChildren();values.forEach((v,i)=>{let l=document.createElement("label");l.textContent=String(i).padStart(2,"0")+":00";let x=document.createElement("input");x.type="number";x.min=0;x.max=1000000;x.value=v;x.required=true;x.addEventListener("input",()=>{$("profile").value="custom"});l.append(x);$("hours").append(l)})}
function read(){return {workload:$("workload").value,sensitivity:$("sensitivity").value,control:$("control").value,location:$("location").value,users:+$("users").value,storage:+$("storage").value,transfer:+$("transfer").value,traffic:[...$("hours").querySelectorAll("input")].map(x=>+x.value)}}
function simulate(t,capacity){let current=cfg.min,pending=0,rows=[];for(let h=0;h<24;h++){current=Math.max(cfg.min,current+pending);let need=Math.max(cfg.min,Math.ceil(t[h]/(capacity*cfg.target)));rows.push({n:current,traffic:t[h],util:t[h]/(current*capacity)});pending=need>current?need-current:need-current;}return rows}
function calculate(d){let peak=Math.max(...d.traffic),storage=d.storage*cfg.storage,transfer=d.transfer*cfg.transfer;
let vm=cfg.iaas.find(v=>v.capacity*cfg.target>=peak)||cfg.iaas.at(-1);
let ir=simulate(d.traffic,vm.capacity),pr=simulate(d.traffic,cfg.paas.capacity);
let sum=r=>r.reduce((a,b)=>a+b.n,0)*cfg.hours/24;
let ic=sum(ir)*vm.price,pc=sum(pr)*cfg.paas.price;
let costs=[["IaaS Â· "+vm.name,ic,storage,transfer],["Reserved IaaS",vm.price*cfg.hours*cfg.min*(1-cfg.discount)+ir.reduce((a,b)=>a+Math.max(0,b.n-cfg.min),0)*cfg.hours/24*vm.price,storage,transfer],["PaaS",pc,storage,transfer],["SaaS",d.users*cfg.saas,0,0],["On-premise",cfg.onPrem*Math.max(1,Math.ceil(peak/(cfg.onPremCapacity*cfg.target))),0,0]];
let service=d.control==="full"?"IaaS":d.control==="managed"&&d.workload==="business"?"SaaS":"PaaS";
let deployment=d.location==="community"?"Community":d.location==="campus"?"Private":d.location==="shared"?"Hybrid":d.sensitivity==="high"?"Private":d.sensitivity==="medium"?"Hybrid":"Public";
let reason=(service==="IaaS"?"Full control favors virtual machines.":service==="SaaS"?"Managed business software favors a subscription.":"Managed application hosting balances control and operations.")+" "+(deployment==="Community"?"A shared college consortium favors community deployment.":deployment==="Private"?"Campus placement or high sensitivity favors private deployment.":deployment==="Hybrid"?"Shared placement or medium sensitivity favors hybrid deployment.":"Flexible placement and low sensitivity favor public deployment.");
return {costs,service,deployment,reason,rows:service==="IaaS"?ir:pr,capacity:service==="IaaS"?vm.capacity:cfg.paas.capacity}}
function el(tag,cls,txt){let e=document.createElement(tag);e.className=cls;e.textContent=txt;return e}
function render(){let d=read();last=d;let r=calculate(d);$("rec").textContent=r.service;$("reason").textContent=r.reason;$("deploy").textContent=r.deployment+" deployment";let c=$("costs");c.replaceChildren();let totals=r.costs.map(x=>x[1]+x[2]+x[3]),max=Math.max(...totals,1);r.costs.forEach((x,i)=>{let box=el("div","cost",""),line=el("div","line","");line.append(el("strong","",x[0]),el("strong","",money(totals[i])));let bar=el("div","bar",""),fill=el("i","","");fill.style.width=100*totals[i]/max+"%";bar.append(fill);box.append(line,bar,el("small","muted","Compute "+money(x[1])+" Â· Storage "+money(x[2])+" Â· Transfer "+money(x[3])));c.append(box)});
let fixed=Math.max(1,Math.ceil(Math.max(...d.traffic)/(r.capacity*cfg.target)));let chart=el("div","chart",""),maxT=Math.max(1,fixed*r.capacity,...d.traffic,...r.rows.map(x=>x.n*r.capacity));r.rows.forEach((x,i)=>{let col=el("div","col","");col.style.height=Math.max(2,100*x.n*r.capacity/maxT)+"%";col.title=i+":00 Â· "+x.traffic+" req/s Â· "+x.n+" instances";let bar=el("i","","");bar.style.height=Math.min(100,100*x.traffic/(x.n*r.capacity))+"%";col.append(bar);chart.append(col)});$("chart").replaceChildren(el("small","muted","Pale bars: provisioned capacity. Teal: traffic. Fixed peak: "+fixed+" instances."),chart,el("div","ticks","00:00                         06:00                         12:00                         18:00                         23:00"));$("stats").textContent="Peak instances: "+Math.max(...r.rows.map(x=>x.n))+" Â· Hours above target: "+r.rows.filter(x=>x.util>cfg.target).length+" Â· Instance-hours: "+r.rows.reduce((a,b)=>a+b.n,0)}
async function request(url,options){let res=await fetch(url,options),body=await res.json();if(!res.ok)throw Error(body.error||"Request failed");return body}
function message(s){$("message").textContent=s}
$("form").onsubmit=e=>{e.preventDefault();render();message("Recommendation updated.")};
$("profile").onchange=()=>{if(profiles[$("profile").value])hours(profiles[$("profile").value])};
$("save").onclick=async()=>{try{if(!$("form").reportValidity())return;render();let s=await request("/scenario",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(last)});saved.push(s);$("sid").value=s.id;message("Saved ID: "+s.id);let link=document.createElement("a");link.href="/scenario/"+s.id;link.textContent=" Open shareable scenario";$("message").append(link)}catch(e){message(e.message)}};
$("load").onclick=async()=>{try{let s=await request("/scenario/"+encodeURIComponent($("sid").value.trim()));for(let k of ["workload","sensitivity","control","location","users","storage","transfer"])$(k).value=s.data[k];$("profile").value="custom";hours(s.data.traffic);saved.push(s);render();message("Scenario loaded.")}catch(e){message(e.message)}};
$("compare").onclick=()=>{
  const box=$("comparison");box.replaceChildren();
  if(saved.length<2){message("Save or load two scenarios first.");return}
  const pair=saved.slice(-2),table=document.createElement("table");
  const head=table.insertRow();for(const text of ["Metric",...pair.map(s=>s.id.slice(0,8))]){let th=document.createElement("th");th.textContent=text;head.append(th)}
  const results=pair.map(s=>calculate(s.data));
  const lines=[["Service",...results.map(r=>r.service)],["Deployment",...results.map(r=>r.deployment)],...results[0].costs.map((c,i)=>[c[0],...results.map(r=>money(r.costs[i][1]+r.costs[i][2]+r.costs[i][3]))])];
  for(const line of lines){const row=table.insertRow();for(const v of line){const cell=row.insertCell();cell.textContent=v}}
  box.append(table);
};
function page(r){$("workspace").hidden=r;$("rulepage").hidden=!r;history.pushState({}, "",r?"/rules":"/")}
$("rules").onclick=()=>page(true);$("planner").onclick=$("back").onclick=()=>page(false);window.onpopstate=()=>showPage();
function showPage(){$("workspace").hidden=location.pathname==="/rules";$("rulepage").hidden=location.pathname!=="/rules"}
async function start(){try{cfg=await request("/config");hours(profiles.campus);render();if(location.pathname.startsWith("/scenario/")){let id=location.pathname.split("/").pop();$("sid").value=id;$("load").click()}$("ruletext").textContent="Service model: full control selects IaaS. Managed business workloads select SaaS. All other combinations select PaaS. Deployment: campus-only selects private, shared selects hybrid. With flexible location, high sensitivity selects private, medium selects hybrid, and low selects public. A shared college consortium selects community deployment. Location takes priority. Costs use the fictional rate card in config.json. Hourly scaling targets 70% capacity with at least one instance. Changes calculated in one hour apply in the next hour. The monthly estimate repeats the 24-hour profile 30 times. Reserved IaaS charges the minimum reserved capacity for 720 hours at 40% off; additional instances are excluded from this base reservation estimate. SaaS assumes unlimited capacity. On-premise capacity is rounded up to whole servers." ;showPage()}catch(e){$("reason").textContent="Unable to load configuration: "+e.message}}start();

$("print").onclick=()=>{if($("form").reportValidity()){render();window.print()}};

const renderPlanner=render;
render=function(){
  renderPlanner();
  const d=read(), peak=Math.max(...d.traffic);
  const vm=cfg.iaas.find(v=>v.capacity*cfg.target>=peak)||cfg.iaas.at(-1);
  const rows=simulate(d.traffic,vm.capacity);
  const candidates=[0,...new Set(rows.map(r=>r.n))];
  const options=candidates.map(k=>({k,cost:k*cfg.hours*vm.price*(1-cfg.discount)+rows.reduce((a,r)=>a+Math.max(0,r.n-k),0)*cfg.hours/24*vm.price}));
  const best=options.reduce((a,b)=>a.cost<b.cost?a:b);
  const servers=Math.max(1,Math.ceil(peak/(cfg.onPremCapacity*cfg.target)));
  const cloud=best.cost+d.storage*cfg.storage+d.transfer*cfg.transfer;
  const upfront=cfg.onPremPurchase*servers, upkeep=cfg.onPremUpkeep*servers;
  const crossing=cloud>upkeep?Math.ceil(upfront/(cloud-upkeep)):null;
  const box=$("insights");box.replaceChildren();
  box.append(el("p","","Cheapest mixed IaaS plan: reserve "+best.k+" "+vm.name+" VM(s), use on-demand for remaining peaks. Monthly compute "+money(best.cost)+"."));
  box.append(el("p","","On-premise break-even versus mixed IaaS: "+(crossing?"month "+crossing:"no break-even at this workload")+"."));
  const chart=el("div","","");
  for(const month of [1,12,24,36]){
    const cloudTotal=cloud*month, localTotal=upfront+upkeep*month, max=Math.max(cloudTotal,localTotal,1);
    chart.append(el("small","muted","Month "+month+" · Cloud "+money(cloudTotal)+" · On-prem "+money(localTotal)));
    for(const [v,color] of [[cloudTotal,"#17857d"],[localTotal,"#64758a"]]){
      const track=el("div","bar",""),fill=el("i","","");fill.style.width=100*v/max+"%";fill.style.background=color;track.append(fill);chart.append(track);
    }
  }
  box.append(chart);
};
