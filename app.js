const $ = id => document.getElementById(id);
const fields = ["workload","sensitivity","control","location","users","storage","transfer","simulation_model"];
const profiles = {
  campus:[10,8,8,8,10,20,45,90,140,180,200,190,160,180,210,200,160,120,80,55,40,25,18,12],
  steady:Array(24).fill(70),
  burst:[15,15,15,15,15,15,20,20,25,25,30,30,40,40,45,50,65,100,180,250,220,150,60,25]
};
const money = n => "₹" + Number(n).toLocaleString("en-IN",{maximumFractionDigits:2});
function el(tag, text = "", cls = "") {
  const e=document.createElement(tag); e.textContent=text; if(cls)e.className=cls; return e;
}
function status(id,text,error=false) {
  $(id).textContent=text; $(id).classList.toggle("error",error);
}
async function api(path,body) {
  const options={headers:{Accept:"application/json"}};
  if(body!==undefined){options.method="POST";options.headers["Content-Type"]="application/json";options.body=JSON.stringify(body);}
  const response=await fetch(path,options), data=await response.json();
  if(!response.ok)throw Error(data.error||"Request failed."); return data;
}
function hours(values) {
  $("hours").replaceChildren();
  values.forEach((v,i)=>{
    const label=el("label",String(i).padStart(2,"0")+":00"), input=document.createElement("input");
    Object.assign(input,{type:"number",min:"0",max:"1000000",step:"any",required:true,value:v});
    input.oninput=()=>{$("profile").value="custom"}; label.append(input); $("hours").append(label);
  });
}
function readForm(){
  const data={}; fields.forEach(k=>{data[k]=["users","storage","transfer"].includes(k)?Number($(k).value):$(k).value});
  data.traffic=[...$("hours").querySelectorAll("input")].map(x=>Number(x.value)); return data;
}
function fill(data){
  fields.forEach(k=>{if(data[k]!==undefined)$(k).value=data[k]});
  $("profile").value="custom"; hours(data.traffic);
}
function chart(s){
  const root=$("chart");root.replaceChildren();
  const max=Math.max(1,s.fixed_instances,...s.rows.map(r=>Math.max(r.instances,r.required)));
  const plot=el("div","","plot"), fixed=el("div","","fixed-line");
  fixed.style.bottom=100*s.fixed_instances/max+"%";plot.append(fixed);
  s.rows.forEach(r=>{
    const col=el("div","","chart-col");col.title=String(r.hour).padStart(2,"0")+":00 · active "+r.instances+" · required "+r.required;
    for(const [v,cls] of [[r.instances,"active-bar"],[r.required,"needed-bar"]]){
      const bar=el("i","",cls);bar.style.height=100*v/max+"%";col.append(bar);
    }plot.append(col);
  });
  root.append(plot,el("div","00:00              06:00              12:00              18:00              23:00","ticks"));
}
function show(r){
  $("service").textContent=r.service+" recommended";$("reason").textContent=r.reason;$("deployment").textContent=r.deployment+" deployment";
  $("costs").replaceChildren();r.costs.forEach(c=>{
    const row=el("tr");[c.model,money(c.compute),money(c.storage),money(c.transfer),money(c.total)].forEach(v=>row.append(el("td",v)));$("costs").append(row);
  });
  const s=r.simulation;$("sim-label").textContent=s.model+" · "+s.capacity+" req/s";chart(s);
  $("metrics").replaceChildren();
  for(const [label,value] of [["Fixed peak",s.fixed_instances+" instances"],["Fixed capacity waste",s.fixed_waste_percent.toFixed(1)+"%"],
      ["Monthly scaling savings",money(s.monthly_scaling_savings)],["Instance-hours / day",s.instance_hours]]){
    const item=el("div","","metric");item.append(el("small",label),el("strong",value));$("metrics").append(item);
  }
  $("breaches").textContent=s.sla_breach_hours.length?"SLA breach hours: "+s.sla_breach_hours.map(h=>String(h).padStart(2,"0")+":00").join(", "):"No SLA breaches in this simulation.";
  const m=r.mixed_plan, box=$("insights");box.replaceChildren(
    el("p","Lowest mixed IaaS compute cost: reserve "+m.reserved_instances+" "+r.iaas_size+" VM(s) and use on-demand capacity for peaks."),
    el("p","Mixed monthly total: "+money(m.monthly_total),"highlight"),
    el("p","On-premise break-even: "+(m.break_even_month?"month "+m.break_even_month:"no break-even at this workload")+"."));
  const plot=el("div","","break-chart");
  for(const month of [1,12,24,36]){
    const cloud=m.monthly_total*month, local=m.on_prem_upfront+m.on_prem_upkeep*month, max=Math.max(cloud,local,1);
    plot.append(el("small","Month "+month+" · Cloud "+money(cloud)+" · On-prem "+money(local)));
    for(const [v,cls] of [[cloud,"cloud-fill"],[local,"local-fill"]]){
      const track=el("div","","track"),fill=el("i","",cls);fill.style.width=100*v/max+"%";track.append(fill);plot.append(track);
    }
  }box.append(plot);
}
let current, revision=0;
async function calculate(){
  if(!$("workload-form").reportValidity())return false;
  const data=readForm(), id=++revision;
  try{const result=await api("/api/estimate",data);if(id!==revision)return false;
    current=data;show(result);status("form-status","Estimate updated.");return true;
  }catch(e){status("form-status",e.message,true);return false;}
}
async function load(id){if(!id.trim())throw Error("Enter a scenario ID.");return api("/scenario/"+encodeURIComponent(id.trim()));}
$("workload-form").onsubmit=e=>{e.preventDefault();calculate()};
$("profile").onchange=()=>{if(profiles[$("profile").value])hours(profiles[$("profile").value])};
$("save").onclick=async()=>{
  if(!await calculate())return;
  try{const s=await api("/scenario",current);$("sid").value=s.id;
    if(!$("compare-a").value)$("compare-a").value=s.id;else $("compare-b").value=s.id;
    status("save-status","Saved "+s.id+" ");const link=el("a","Open shareable link");link.href="/scenario/"+s.id;$("save-status").append(link);
  }catch(e){status("save-status",e.message,true)}
};
$("load").onclick=async()=>{try{const s=await load($("sid").value);fill(s.data);await calculate();status("save-status","Scenario loaded.");}catch(e){status("save-status",e.message,true)}};
$("compare").onclick=async()=>{try{
  const [a,b]=await Promise.all([load($("compare-a").value),load($("compare-b").value)]);
  const [x,y]=await Promise.all([api("/api/estimate",a.data),api("/api/estimate",b.data)]);
  const rows=[["Metric",a.id.slice(0,8),b.id.slice(0,8)],["Service",x.service,y.service],["Deployment",x.deployment,y.deployment],
    ...x.costs.map((c,i)=>[c.model,money(c.total),money(y.costs[i].total)])];
  const table=el("table");rows.forEach(values=>{const row=el("tr");values.forEach(v=>row.append(el("td",v)));table.append(row)});
  $("comparison").replaceChildren(table);status("save-status","Comparison ready.");
}catch(e){status("save-status",e.message,true)}};
$("print").onclick=async()=>{if(await calculate())window.print()};
async function start(){
  if(location.pathname==="/rules"){
    $("planner-page").hidden=true;$("rules-page").hidden=false;
    const c=await api("/config");
    const rules=[["Service models","Full OS control selects IaaS. Managed business software selects SaaS. Other workloads select PaaS."],
      ["Deployment","Campus-only selects private, campus and cloud selects hybrid, and a college consortium selects community. With flexible placement, high sensitivity selects private, medium selects hybrid and low selects public."],
      ["Scaling","Required instances = ceiling(traffic / (capacity × target)). Target "+c.target*100+"%, minimum "+c.min+", scale-up delay "+c.delay+" hour."],
      ["Pricing","A month has "+c.hours+" hours. The daily profile repeats 30 times. Reserved instances are charged for the full month and extra instances use on-demand pricing."],
      ["Assumptions","SaaS includes storage and transfer. On-premise costs include amortisation and upkeep. An SLA breach occurs when traffic exceeds active capacity. Fixed waste is unused fixed capacity as a share of fixed provisioned capacity."]];
    rules.forEach(([title,text])=>{const block=el("div","","rule");block.append(el("h2",title),el("p",text));$("rules-content").append(block)});return;
  }
  hours(profiles.campus);
  if(location.pathname.startsWith("/scenario/")){
    try{const s=await load(location.pathname.split("/").pop());fill(s.data);$("sid").value=s.id;}catch(e){status("save-status",e.message,true)}
  }
  await calculate();
}
start().catch(e=>status("form-status",e.message,true));
