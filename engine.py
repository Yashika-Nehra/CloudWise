"""CloudWise rate-card calculations."""
import json
import math
from pathlib import Path

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf8"))

def validate(d):
    if not isinstance(d, dict):
        raise ValueError("Expected a workload object.")
    choices = {"workload": ("web","business","collaboration"), "sensitivity": ("low","medium","high"),
               "control": ("managed","balanced","full"), "location": ("flexible","campus","shared","community")}
    for key, allowed in choices.items():
        if d.get(key) not in allowed:
            raise ValueError("Choose a valid " + key + ".")
    if d.get("simulation_model", "PaaS") not in ("IaaS", "PaaS"):
        raise ValueError("Choose IaaS or PaaS for simulation.")
    for key in ("users","storage","transfer"):
        v = d.get(key)
        if type(v) not in (int,float) or not math.isfinite(v) or not 0 <= v <= 1000000:
            raise ValueError(key.capitalize() + " must be between 0 and 1,000,000.")
    if d["users"] < 1 or int(d["users"]) != d["users"]:
        raise ValueError("Users must be a positive whole number.")
    t = d.get("traffic")
    if not isinstance(t, list) or len(t) != 24 or any(
        type(v) not in (int,float) or not math.isfinite(v) or not 0 <= v <= 1000000 for v in t
    ):
        raise ValueError("Provide 24 hourly traffic values between 0 and 1,000,000.")
    return d

def recommend(d):
    if d["control"] == "full":
        service, reason = "IaaS", "OS-level control requires virtual machines."
    elif d["control"] == "managed" and d["workload"] == "business":
        service, reason = "SaaS", "A managed business subscription suits standard software."
    else:
        service, reason = "PaaS", "Managed application hosting reduces infrastructure management."
    placements = {
        "campus": ("Private", "Campus-only data calls for private deployment."),
        "shared": ("Hybrid", "Campus and cloud resources call for hybrid deployment."),
        "community": ("Community", "A college consortium can share a community deployment.")
    }
    deployment, explanation = placements.get(d["location"], {
        "high": ("Private", "High sensitivity favors private deployment."),
        "medium": ("Hybrid", "Medium sensitivity favors hybrid deployment."),
        "low": ("Public", "Flexible placement and low sensitivity favor public deployment.")
    }[d["sensitivity"]])
    return {"service":service, "deployment":deployment, "reason":reason + " " + explanation}

def simulate(traffic, capacity):
    c = CONFIG
    active = c["min"]
    pending = {}
    rows = []
    for hour, demand in enumerate(traffic):
        active = pending.pop(hour, active)
        required = max(c["min"], math.ceil(demand / (capacity * c["target"])))
        rows.append({"hour":hour, "traffic":demand, "instances":active, "required":required,
                     "utilisation":demand/(active*capacity), "sla_breach":demand > active*capacity})
        effective = hour + (c["delay"] if required > active else 1)
        pending[effective] = required
    fixed = max(r["required"] for r in rows)
    used = sum(r["instances"] for r in rows)
    return {"rows":rows, "capacity":capacity, "fixed_instances":fixed, "instance_hours":used,
            "fixed_waste_percent":100*(1-sum(traffic)/(fixed*capacity*24)),
            "scaling_savings_percent":100*(fixed*24-used)/(fixed*24),
            "sla_breach_hours":[r["hour"] for r in rows if r["sla_breach"]]}

def estimate(d):
    validate(d)
    c = CONFIG
    peak = max(d["traffic"])
    vm = next((v for v in c["iaas"] if v["capacity"]*c["target"] >= peak), c["iaas"][-1])
    iaas = simulate(d["traffic"], vm["capacity"])
    paas = simulate(d["traffic"], c["paas"]["capacity"])
    rec = recommend(d)
    model = d.get("simulation_model", "IaaS" if rec["service"] == "IaaS" else "PaaS")
    sim = iaas if model == "IaaS" else paas
    sim["model"] = model
    factor = c["hours"]/24
    rate = vm["price"] if model == "IaaS" else c["paas"]["price"]
    sim["monthly_scaling_savings"] = (sim["fixed_instances"]*24-sim["instance_hours"])*factor*rate
    storage, transfer = d["storage"]*c["storage"], d["transfer"]*c["transfer"]
    def compute(s, price):
        return s["instance_hours"]*factor*price
    reserved = vm["price"]*c["hours"]*c["min"]*(1-c["discount"])
    reserved += sum(max(0,r["instances"]-c["min"]) for r in iaas["rows"])*factor*vm["price"]
    servers = max(1,math.ceil(peak/(c["onPremCapacity"]*c["target"])))
    entries = [("On-demand IaaS",compute(iaas,vm["price"]),storage,transfer),
               ("Reserved IaaS",reserved,storage,transfer),
               ("PaaS",compute(paas,c["paas"]["price"]),storage,transfer),
               ("SaaS",d["users"]*c["saas"],0,0),
               ("On-premise",c["onPrem"]*servers,0,0)]
    candidates = {0, *(r["instances"] for r in iaas["rows"])}
    mixes = []
    for k in candidates:
        cost = k*c["hours"]*vm["price"]*(1-c["discount"])
        cost += sum(max(0,r["instances"]-k) for r in iaas["rows"])*factor*vm["price"]
        mixes.append((cost,k))
    mixed, count = min(mixes)
    cloud = mixed+storage+transfer
    upfront, upkeep = servers*c["onPremPurchase"], servers*c["onPremUpkeep"]
    return {**rec, "iaas_size":vm["name"],
            "costs":[{"model":n,"compute":a,"storage":b,"transfer":z,"total":a+b+z} for n,a,b,z in entries],
            "simulation":sim, "mixed_plan":{"reserved_instances":count,"compute":mixed,"monthly_total":cloud,
            "on_prem_upfront":upfront,"on_prem_upkeep":upkeep,
            "break_even_month":math.ceil(upfront/(cloud-upkeep)) if cloud > upkeep else None}}
