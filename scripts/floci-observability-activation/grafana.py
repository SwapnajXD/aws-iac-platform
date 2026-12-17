"""Existing Grafana API; check is GET-only, activation creates only new paused resources."""
import argparse,base64,getpass,hashlib,json,os,re,sys,urllib.error,urllib.request
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("mode",choices=["check","activate","rollback"]);p.add_argument("profile");p.add_argument("--execute",action="store_true");p.add_argument("--approved-profile");p.add_argument("--approved-kit");a=p.parse_args()
os.umask(0o077);profile=Path(a.profile).resolve();c=json.loads(profile.read_text());assert profile.stat().st_mode & 0o077 == 0
# Execute on Athena over SSH: credential traffic never leaves loopback.
assert c["url"]=="http://127.0.0.1:3001"
if a.mode!="check":
 assert a.execute and a.approved_profile==hashlib.sha256(profile.read_bytes()).hexdigest()
 assert a.approved_kit==hashlib.sha256(Path(__file__).with_name("SHA256SUMS").read_bytes()).hexdigest()
 assert c["prerequisites_reviewed"] is True
 for name,digest in c["pins"].items():assert hashlib.sha256((profile.parent/name).read_bytes()).hexdigest()==digest
user=input("Grafana user: ");password=getpass.getpass("Grafana password (not stored): ")
auth="Basic "+base64.b64encode((user+":"+password).encode()).decode();password=None
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def api(method,path,body=None,missing=False):
 data=None if body is None else json.dumps(body).encode()
 req=urllib.request.Request(c["url"]+path,data=data,method=method,headers={"Authorization":auth,"Content-Type":"application/json","X-Disable-Provenance":"true"})
 try:
  with opener.open(req,timeout=15) as r:
   raw=r.read(4194305);assert len(raw)<=4194304;return json.loads(raw) if raw else None
 except urllib.error.HTTPError as e:
  if missing and e.code==404:return None
  raise RuntimeError("Grafana HTTP "+str(e.code)) from None
def write(name,value):
 (backup/name).write_text(json.dumps(value,sort_keys=True,indent=2)+"\n")
def canon(value):return json.dumps(value,sort_keys=True,separators=(",",":"))
try:
 if a.mode=="check":
  for path,fields in [("/api/datasources",("uid","name","type")),("/api/search?type=dash-db",("uid","title")),("/api/v1/provisioning/contact-points",("uid","name","type"))]:
   rows=api("GET",path);print(path,[{k:r.get(k) for k in fields} for r in rows])
  rules=api("GET","/api/v1/provisioning/alert-rules");print("Existing alert count",len(rules))
  policy=api("GET","/api/v1/provisioning/policies")
  def route(x):return {"receiver":x.get("receiver"),"matchers":x.get("object_matchers"),"routes":[route(y) for y in x.get("routes",[])]}
  print("Routing",route(policy));raise SystemExit(0)
 backup=Path(c["backup"]);assert backup.is_absolute() and backup.parent==Path("/var/lib/floci-observability-activation")
 assert re.fullmatch(r"[A-Za-z0-9_-]{1,40}",c["folder_uid"])
 dashboard=json.loads((profile.parent/"dashboard.request.json").read_text());group=json.loads((profile.parent/"alerts.request.json").read_text())
 uid=dashboard["dashboard"]["uid"];folder=c["folder_uid"];group_path="/api/v1/provisioning/folder/"+folder+"/rule-groups/floci-deploylab"
 assert uid=="floci-deploylab" and group["title"]=="floci-deploylab"
 assert all(r["uid"].startswith("floci-") and r["isPaused"] is True for r in group["rules"])
 if a.mode=="activate":
  assert not backup.exists();backup.mkdir(mode=0o700,parents=True)
  write("profile.json",c)
  sources=api("GET","/api/datasources");assert any(d["uid"]==c["prometheus_uid"] and d["type"]=="prometheus" for d in sources);assert any(d["uid"]==c["loki_uid"] and d["type"]=="loki" for d in sources)
  points=api("GET","/api/v1/provisioning/contact-points");assert any(d["name"]==c["receiver"] for d in points)
  write("notification-policy.before.json",api("GET","/api/v1/provisioning/policies"))
  assert api("GET","/api/dashboards/uid/"+uid,missing=True) is None,"Dashboard UID collision"
  assert api("GET",group_path,missing=True) is None,"Rule group collision"
  for rule in group["rules"]:assert api("GET","/api/v1/provisioning/alert-rules/"+rule["uid"],missing=True) is None,"Rule UID collision"
  if api("GET","/api/folders/"+folder,missing=True) is None:
   api("POST","/api/folders",{"uid":folder,"title":"Floci"});write("folder.created.json",{"uid":folder})
  api("POST","/api/dashboards/db",dashboard);write("dashboard.installed.json",api("GET","/api/dashboards/uid/"+uid))
  api("PUT",group_path,group);write("alerts.installed.json",api("GET",group_path))
  for rule in group["rules"]:write(rule["uid"]+".installed.json",api("GET","/api/v1/provisioning/alert-rules/"+rule["uid"]))
  assert canon(api("GET","/api/v1/provisioning/policies"))==canon(json.loads((backup/"notification-policy.before.json").read_text()))
  print("Dedicated dashboard and paused alerts created; existing notification tree unchanged.")
 else:
  assert json.loads((backup/"profile.json").read_text())==c
  for rule in group["rules"]:
   receipt=backup/(rule["uid"]+".installed.json")
   if not receipt.exists():continue
   path="/api/v1/provisioning/alert-rules/"+rule["uid"]
   assert canon(api("GET",path))==canon(json.loads(receipt.read_text())),"Rule changed; stop"
   api("DELETE",path)
  if (backup/"dashboard.installed.json").exists():
   assert canon(api("GET","/api/dashboards/uid/"+uid))==canon(json.loads((backup/"dashboard.installed.json").read_text())),"Dashboard changed; stop"
   api("DELETE","/api/dashboards/uid/"+uid)
  print("Only receipt-matched Floci rules/dashboard removed; folder, notification tree and shared data preserved.")
except Exception as error:
 print("Stopped. Retain private backup; inspect API support, auth, ownership/collisions or partial receipts.",file=sys.stderr);sys.exit(1)
