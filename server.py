import json, os, sqlite3, uuid, subprocess
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT/"config.json").read_text(encoding="utf8"))
DATABASE_URL = os.getenv("DATABASE_URL", "")

DB_PATH = ROOT / "scenarios.db"

@contextmanager
def connect():
    if DATABASE_URL:
        import psycopg
        db = psycopg.connect(DATABASE_URL)
    else:
        db = sqlite3.connect(DB_PATH, timeout=10)
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    if os.getenv('RENDER') and not DATABASE_URL:
        raise RuntimeError('Set DATABASE_URL to your Neon PostgreSQL connection string on Render.')
    with connect() as db:
        db.execute("CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, data TEXT NOT NULL, created TEXT NOT NULL)")

from engine import validate as valid, estimate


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
                mark = "%s" if DATABASE_URL else "?"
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
            mark = "%s" if DATABASE_URL else "?"
            with connect() as db:
                db.execute("INSERT INTO scenarios (id,data,created) VALUES ("+ ",".join([mark]*3)+")",(ident,json.dumps(data),created))
            return self.send(201,{"id":ident,"data":data,"created":created})
        except (ValueError, TypeError) as e:
            return self.send(400,{"error":str(e)})
        except Exception:
            return self.send(500,{"error":"Could not save scenario"})

if __name__ == "__main__":
    initialize()
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8000"))),Handler).serve_forever()
