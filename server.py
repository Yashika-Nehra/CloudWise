import json, os, sqlite3, uuid, subprocess
from pathlib import Path
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT/"config.json").read_text(encoding="utf8"))
URL = os.getenv("DATABASE_URL", "")

def connect():
    if URL:
        import psycopg
        return psycopg.connect(URL)
    return sqlite3.connect(ROOT / "scenarios.db", timeout=10)

def init():
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, data TEXT NOT NULL, created TEXT NOT NULL)")

def valid(d):
    if not isinstance(d, dict): raise ValueError("Expected a scenario object")
    for key, choices in {"workload": ["web","business","collaboration"], "sensitivity":["low","medium","high"], "control":["managed","balanced","full"], "location":["flexible","campus","shared","community"]}.items():
        if d.get(key) not in choices: raise ValueError("Invalid " + key)
    for key in ["users","storage","transfer"]:
        if type(d.get(key)) not in (int,float) or not 0 <= d[key] <= 1000000: raise ValueError("Invalid " + key)
    if d["users"] < 1 or int(d["users"]) != d["users"]: raise ValueError("Users must be a positive integer")
    t = d.get("traffic")
    if not isinstance(t,list) or len(t) != 24 or any(type(x) not in (int,float) or not 0 <= x <= 1000000 for x in t):
        raise ValueError("Provide 24 non-negative hourly traffic values")
    return d

def estimate(d):
    valid(d)
    c = CFG
    peak = max(d["traffic"])
    vm = next((v for v in c["iaas"] if v["capacity"]*c["target"] >= peak),c["iaas"][-1])
    def simulate(cap):
        n=c["min"]; rows=[]
        for t in d["traffic"]:
            rows.append({"instances":n,"traffic":t,"utilisation":t/(n*cap),"sla_breach":t>n*cap})
            n=max(c["min"],__import__("math").ceil(t/(cap*c["target"])))
        return rows
    ir=simulate(vm["capacity"]); pr=simulate(c["paas"]["capacity"])
    def compute(rows,rate): return sum(r["instances"] for r in rows)*c["hours"]/24*rate
    st=d["storage"]*c["storage"]; tr=d["transfer"]*c["transfer"]
    entries=[("IaaS",compute(ir,vm["price"]),st,tr),("Reserved IaaS",vm["price"]*c["hours"]*c["min"]*(1-c["discount"])+sum(max(0,r["instances"]-c["min"]) for r in ir)*c["hours"]/24*vm["price"],st,tr),("PaaS",compute(pr,c["paas"]["price"]),st,tr),("SaaS",d["users"]*c["saas"],0,0),("On-premise",c["onPrem"]*max(1,__import__("math").ceil(peak/(c["onPremCapacity"]*c["target"]))),0,0)]
    service="IaaS" if d["control"]=="full" else "SaaS" if d["control"]=="managed" and d["workload"]=="business" else "PaaS"
    deployment="Community" if d["location"]=="community" else "Private" if d["location"]=="campus" else "Hybrid" if d["location"]=="shared" else "Private" if d["sensitivity"]=="high" else "Hybrid" if d["sensitivity"]=="medium" else "Public"
    rows=ir if service=="IaaS" else pr
    cap=vm["capacity"] if service=="IaaS" else c["paas"]["capacity"]
    fixed=max(c["min"],__import__("math").ceil(peak/(cap*c["target"])))
    used=sum(r["instances"] for r in rows)
    rate=vm["price"] if service=="IaaS" else c["paas"]["price"]
    return {"service":service,"deployment":deployment,"costs":[{"model":n,"compute":a,"storage":b,"transfer":z,"total":a+b+z} for n,a,b,z in entries],"simulation":rows,"fixed_instances":fixed,"waste_percent":100*(fixed*24-used)/(fixed*24),"monthly_scaling_savings":(fixed*24-used)*c["hours"]/24*rate,"sla_breach_hours":[i for i,r in enumerate(rows) if r["sla_breach"]],"iaas_size":vm["name"]}

def deployment_commit():
    sha = os.getenv("RENDER_GIT_COMMIT") or os.getenv("APP_COMMIT")
    if not sha:
        try:
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent, stderr=subprocess.DEVNULL, text=True, timeout=3).strip()
        except (OSError, subprocess.SubprocessError):
            sha = "unknown"
    return sha


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, mime="application/json"):
        b = json.dumps(body).encode() if mime == "application/json" else body
        self.send_response(status)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        path = urlparse(self.path).path
        try:
            if path == "/health":
                with connect() as db: db.execute("SELECT 1")
                return self.send(200, {"status":"ok","service":"CloudWise","roll_no":os.getenv("ROLL_NO",""),"problem":2,"commit":deployment_commit()})
            if path == "/config":
                return self.send(200,json.loads((ROOT/"config.json").read_text(encoding="utf8")))
            if path.startswith("/scenario/") and "text/html" in self.headers.get("Accept",""):
                return self.send(200,(ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
            if path.startswith("/scenario/"):
                mark = "%s" if URL else "?"
                with connect() as db:
                    row = db.execute("SELECT data,created FROM scenarios WHERE id="+mark,(path.split("/")[-1],)).fetchone()
                if not row: return self.send(404,{"error":"Scenario not found"})
                return self.send(200,{"id":path.split("/")[-1],"data":json.loads(row[0]),"created":row[1]})
            files = {"/":("index.html","text/html; charset=utf-8"),"/app.js":("app.js","text/javascript; charset=utf-8"),"/style.css":("style.css","text/css; charset=utf-8"),"/rules":("index.html","text/html; charset=utf-8")}
            if path in files:
                name, mime = files[path]
                return self.send(200,(ROOT/name).read_bytes(),mime)
            return self.send(404,{"error":"Not found"})
        except Exception:
            return self.send(500,{"error":"Service unavailable"})

    def do_POST(self):
        if urlparse(self.path).path not in ("/scenario","/api/estimate"): return self.send(404,{"error":"Not found"})
        try:
            size = int(self.headers.get("Content-Length","0"))
            if not 0 < size <= 20000: raise ValueError("Invalid request size")
            data = valid(json.loads(self.rfile.read(size)))
            if urlparse(self.path).path == "/api/estimate": return self.send(200,estimate(data))
            ident = str(uuid.uuid4())
            created = datetime.now(timezone.utc).isoformat()
            mark = "%s" if URL else "?"
            with connect() as db:
                db.execute("INSERT INTO scenarios (id,data,created) VALUES ("+ ",".join([mark]*3)+")",(ident,json.dumps(data),created))
            return self.send(201,{"id":ident,"data":data,"created":created})
        except (ValueError, TypeError) as e:
            return self.send(400,{"error":str(e)})
        except Exception:
            return self.send(500,{"error":"Could not save scenario"})

if __name__ == "__main__":
    init()
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8000"))),Handler).serve_forever()
