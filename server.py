"""Portable RSVP server; place behind HTTPS reverse proxy in production."""
import base64, csv, datetime as dt, hmac, html, io, json, os, re, sqlite3, threading, time
from collections import defaultdict, deque
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
DB = Path(os.environ.get("RSVP_DB", str(ROOT / "data" / "rsvp.sqlite3")))
ADMIN_USER = os.environ.get("ADMIN_USER", "couple")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ORIGINS = {s.strip().rstrip("/") for s in os.environ.get("RSVP_ALLOWED_ORIGINS", "").split(",") if s.strip()}
FIELDS = ["version","lang","guest_key","guest_name","attendance","guest_count","accompanying_names","events","optional","invited_modules","per_event_counts","needs_accommodation","rooms","check_in","check_out","dietary","dietary_detail","dietary_guest","notes"]
EVENTS = {"morning","afternoon","evening","shoot","afterparty"}
rate = defaultdict(deque)
rate_lock = threading.Lock()
def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB, timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS responses(id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL, payload TEXT NOT NULL)")
    return c
def clean(v):
    if not isinstance(v,dict): raise ValueError("Expected an object.")
    out = {}
    for field in FIELDS:
        val = v.get(field, "")
        if field in {"guest_count","rooms"}:
            if isinstance(val,bool) or not isinstance(val,int) or not 0 <= val <= 100: raise ValueError(field)
        elif field in {"events","optional","invited_modules"}:
            if not isinstance(val,list) or len(val)>5 or any(x not in EVENTS for x in val): raise ValueError(field)
            val=list(dict.fromkeys(val))
        elif field == "per_event_counts":
            if not isinstance(val,dict) or any(k not in EVENTS or not isinstance(n,int) or isinstance(n,bool) or not 1<=n<=100 for k,n in val.items()): raise ValueError(field)
        else:
            if not isinstance(val,str) or len(val)>2000: raise ValueError(field)
            val=val.strip()
        out[field]=val
    if not out["guest_name"] or len(out["guest_name"])>150 or out["attendance"] not in ("yes","maybe","no"): raise ValueError("Name and attendance required.")
    if out["attendance"]=="no":
        for k in ["guest_count","rooms"]: out[k]=0
        for k in ["events","optional"]: out[k]=[]
        out["per_event_counts"]={}
        for k in ["accompanying_names","needs_accommodation","check_in","check_out","dietary_detail","dietary_guest"]: out[k]=""
    elif out["guest_count"]<1: raise ValueError("Guest count required.")
    return out
def latest():
    c=db()
    try:
        return [dict(id=i,created=t,**json.loads(p)) for i,t,p in c.execute("SELECT id,created,payload FROM responses ORDER BY id DESC")]
    finally: c.close()
def esc(v):
    if isinstance(v,(dict,list)): v=json.dumps(v,ensure_ascii=False)
    return html.escape(str(v),quote=True)
def csvcell(v):
    if isinstance(v,(dict,list)): v=json.dumps(v,ensure_ascii=False)
    if isinstance(v,str) and re.match(r"^[\s]*[=+\-@]",v): return "'"+v
    return v
class Handler(SimpleHTTPRequestHandler):
    server_version="WeddingRSVP/1"
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(DOCS),**kwargs)
    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Robots-Tag","noindex, nofollow, noarchive")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        super().end_headers()
    def log_message(self, fmt, *args):
        # Don't log personalized query parameters or submitted names.
        print(f"{self.command} {urlsplit(self.path).path}",flush=True)
    def cors(self):
        origin=self.headers.get("Origin","")
        if origin in ORIGINS:
            self.send_header("Access-Control-Allow-Origin",origin)
            self.send_header("Vary","Origin")
            self.send_header("Access-Control-Allow-Headers","Content-Type")
            self.send_header("Access-Control-Allow-Methods","POST, OPTIONS")
    def response(self,status,data,content_type="application/json; charset=utf-8",cors=False,extra=None):
        if isinstance(data,dict): data=json.dumps(data,ensure_ascii=False).encode()
        elif isinstance(data,str):data=data.encode()
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        if cors:self.cors()
        for k,v in (extra or {}).items():self.send_header(k,v)
        self.end_headers()
        if self.command!="HEAD":self.wfile.write(data)
    def do_OPTIONS(self):
        if urlsplit(self.path).path!="/api/rsvp":return self.response(404,{"error":"Not found"})
        if self.headers.get("Origin") not in ORIGINS:return self.response(403,{"error":"Origin not allowed"})
        self.response(204,b"",cors=True)
    def do_POST(self):
        if urlsplit(self.path).path!="/api/rsvp":return self.response(404,{"error":"Not found"})
        origin=self.headers.get("Origin")
        host=self.headers.get("Host","")
        if origin and origin not in ORIGINS and origin not in {f"https://{host}",f"http://{host}"}:
            return self.response(403,{"error":"Origin not allowed"},cors=True)
        try:
            if not self.headers.get("Content-Type","").lower().startswith("application/json"):raise ValueError()
            n=int(self.headers.get("Content-Length","0"))
            if not 1<=n<=24000:raise ValueError()
            p=clean(json.loads(self.rfile.read(n)))
        except (ValueError,TypeError,UnicodeError,KeyError):
            return self.response(400,{"error":"Invalid RSVP"},cors=True)
        with rate_lock:
            now=time.monotonic()
            for k in list(rate):
                q=rate[k]
                while q and now-q[0]>60:q.popleft()
                if not q:del rate[k]
            q=rate[self.client_address[0]]
            if len(q)>=30:return self.response(429,{"error":"Please retry later"},cors=True)
            q.append(now)
        c=db()
        try:
            with c:
                result=c.execute("INSERT INTO responses(created,payload) VALUES (?,?)",(dt.datetime.now(dt.timezone.utc).isoformat(),json.dumps(p,ensure_ascii=False)))
                record_id=result.lastrowid
        finally:c.close()
        return self.response(201,{"id":record_id},cors=True)
    def authorize(self):
        if not ADMIN_PASSWORD or len(ADMIN_PASSWORD)<16:
            self.response(503,{"error":"Set a private ADMIN_PASSWORD of at least 16 characters."});return False
        try:
            supplied=self.headers.get("Authorization","")
            valid=supplied.startswith("Basic ") and hmac.compare_digest(base64.b64decode(supplied[6:],validate=True),f"{ADMIN_USER}:{ADMIN_PASSWORD}".encode())
        except (ValueError,TypeError):valid=False
        if not valid:self.response(401,{"error":"Private couple access only"},extra={"WWW-Authenticate":'Basic realm="Wedding RSVP", charset="UTF-8"'});return False
        return True
    def do_GET(self):
        path=urlsplit(self.path).path
        if path in ("/admin","/admin/","/admin.csv"):
            if not self.authorize():return
            rows=latest()
            if path=="/admin.csv":
                buffer=io.StringIO();w=csv.DictWriter(buffer,fieldnames=["id","created"]+FIELDS);w.writeheader()
                for row in rows:w.writerow({k:csvcell(v) for k,v in row.items()})
                return self.response(200,b"\xef\xbb\xbf"+buffer.getvalue().encode(),"text/csv; charset=utf-8",extra={"Content-Disposition":'attachment; filename="wedding-rsvp.csv"'})
            accepted=[r for r in rows if r["attendance"]=="yes"]
            display_fields=["guest_name","attendance","guest_count","events","optional","accompanying_names","needs_accommodation","rooms","check_in","check_out","dietary_detail","notes","created"]
            headings=["姓名","出席","人数","主要活动","可选活动","同行人","住宿","房间","入住","退房","忌口","备注","提交时间"]
            table="".join("<tr>"+"".join("<td>"+esc(row.get(k,""))+"</td>" for k in display_fields)+"</tr>" for row in rows)
            page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>婚礼 RSVP 私人后台</title><style>body{font:16px system-ui,sans-serif;background:#f4efe6;color:#342b28;margin:24px}a{color:#a42d32}.cards{display:flex;gap:12px;flex-wrap:wrap;margin:22px 0}.cards div{background:white;border-radius:15px;padding:18px;min-width:120px}.cards b{display:block;font-size:30px}.table{overflow:auto}table{border-collapse:collapse;background:white;width:100%;min-width:900px}td,th{padding:12px;border-bottom:1px solid #ddd;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#a42d32;color:white}</style><h1>杨俊杰 &amp; 龚媛 · 私人 RSVP 后台</h1><p>每次提交均保留记录。请核对重复姓名及最新回复后确定最终人数。</p><div class="cards">'''
            for x,n in [("全部回执",len(rows)),("确认出席回执",len(accepted)),("确认总人数（未去重）",sum(r["guest_count"] for r in accepted)),("待确认",sum(r["attendance"]=="maybe" for r in rows)),("不出席",sum(r["attendance"]=="no" for r in rows))]:page+=f"<div><b>{n}</b>{x}</div>"
            page+='</div><p><a href="/admin.csv">下载 CSV / Excel</a></p><div class="table"><table><thead><tr>'+''.join(f"<th>{h}</th>" for h in headings)+'</tr></thead><tbody>'+table+'</tbody></table></div></html>'
            return self.response(200,page,"text/html; charset=utf-8")
        if path.startswith("/api/"):return self.response(404,{"error":"Not found"})
        return super().do_GET()
    def do_HEAD(self):
        # Never expose admin metadata via unprotected static handling.
        if urlsplit(self.path).path.startswith("/admin"): return self.response(405,{"error":"Method not allowed"})
        return super().do_HEAD()
    def list_directory(self,path):return self.response(403,{"error":"Directory listing disabled"})
if __name__=="__main__":
    c=db();c.close()
    host=os.environ.get("HOST","127.0.0.1");port=int(os.environ.get("PORT","8000"))
    print(f"Wedding RSVP listening on {host}:{port}",flush=True)
    ThreadingHTTPServer((host,port),Handler).serve_forever()
