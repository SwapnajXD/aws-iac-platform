"""Artemis only. Render reviewed private candidates; no network or activation."""
import argparse,copy,hashlib,json,os,re
from pathlib import Path
import yaml
p=argparse.ArgumentParser();p.add_argument("plan");p.add_argument("output");a=p.parse_args()
os.umask(0o077);planpath=Path(a.plan);assert planpath.stat().st_mode & 0o077 == 0
c=json.loads(planpath.read_text())
def complete(v):
 if isinstance(v,dict):return all(complete(x) for x in v.values())
 if isinstance(v,list):return all(complete(x) for x in v)
 return v is not None and not (isinstance(v,str) and ("REPLACE" in v or "/PRIVATE/" in v))
assert complete(c),"Unfilled private plan; no output created"
for key in ("alloy_snapshot","prometheus_snapshot","receiver_public_key"):
 q=Path(c[key]);assert q.is_file() and not q.is_symlink(),"Exact snapshots/public key required"
out=Path(a.output).resolve();out.mkdir(mode=0o700,parents=True,exist_ok=False)
kit=Path(__file__).resolve().parent;assets=kit/"source/observability/floci"
def put(name,body):
 q=out/name;q.write_text(body if isinstance(body,str) else json.dumps(body,indent=2)+"\n");return q
put("collector.json",c["collector"])
for role,file in [("hermes","hermes-firewall.nft.tmpl"),("athena","athena-firewall.nft.tmpl")]:
 text=(assets/file).read_text()
 for key,value in c["firewall_replacements"][role].items():
  assert re.fullmatch(r"__[A-Z0-9_]+__",key);assert re.fullmatch(r"[0-9a-fA-F:., _a-zA-Z/-]*",value);text=text.replace(key,value)
 assert not re.search(r"__[A-Z0-9_]+__",text),"Unfilled firewall template"
 # nft rejects an empty elements literal; omit the clause, retaining the empty set.
 text=re.sub(r"elements\s*=\s*\{\s*\}\s*;", "", text)
 put(role+".nft",text)
alloy=Path(c["alloy_snapshot"]).read_text();assert '"floci_sanitized"' not in alloy
put("alloy.candidate",alloy+"\n"+(assets/"alloy.fragment.alloy").read_text())
prom=yaml.safe_load(Path(c["prometheus_snapshot"]).read_text());before=copy.deepcopy(prom)
assert not any(j["job_name"]=="floci_deploylab" for j in prom["scrape_configs"])
job=yaml.safe_load((assets/"prometheus-scrape.yml").read_text())["scrape_configs"][0]
job["static_configs"][0]["targets"]=[c["collector_scrape_endpoint"]];prom["scrape_configs"].append(job)
put("prometheus.candidate",yaml.safe_dump(prom,sort_keys=False))
assert prom["scrape_configs"][:-1]==before["scrape_configs"]
for key in before:
 if key!="scrape_configs":assert before[key]==prom[key]
put("receiver.pub",Path(c["receiver_public_key"]).read_text())
for role in ("hermes","athena"):
 profile=c[role];profile["role"]=role;profile["prerequisites_reviewed"]=False
 if role=="hermes":
  profile.update(collector_config="collector.json",firewall="hermes.nft",alloy_candidate="alloy.candidate",receiver_public_key="receiver.pub",alloy_expected_sha256=hashlib.sha256(Path(c["alloy_snapshot"]).read_bytes()).hexdigest())
 else:
  profile.update(firewall="athena.nft",prometheus_candidate="prometheus.candidate",prometheus_expected_sha256=hashlib.sha256(Path(c["prometheus_snapshot"]).read_bytes()).hexdigest())
 files=(["collector.json","hermes.nft","alloy.candidate","receiver.pub"] if role=="hermes" else ["athena.nft","prometheus.candidate"])
 profile["pins"]={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in files}
 put(role+".json",profile)
# Grafana requests use existing private datasource/contact-point identities.
g=c["grafana"];dashboard=json.loads((assets/"grafana-dashboard.json").read_text())
text=json.dumps(dashboard).replace("${DS_PROMETHEUS}",g["prometheus_uid"]).replace("${DS_LOKI}",g["loki_uid"])
dashboard=json.loads(text);dashboard.pop("__inputs",None)
put("dashboard.request.json",{"dashboard":dashboard,"folderUid":g["folder_uid"],"overwrite":False})
group=yaml.safe_load((assets/"grafana-alerts.yaml").read_text())["groups"][0]
rules=[]
for r in group["rules"]:
 r.update(orgID=g["org_id"],folderUID=g["folder_uid"],ruleGroup=group["name"],isPaused=True)
 for d in r["data"]:
  if d["datasourceUid"]=="__PROMETHEUS_UID__":d["datasourceUid"]=g["prometheus_uid"]
 r["notification_settings"]={"receiver":g["receiver"]};rules.append(r)
put("alerts.request.json",{"title":group["name"],"folderUid":g["folder_uid"],"interval":30,"rules":rules})
g["prerequisites_reviewed"]=False;g["pins"]={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ["dashboard.request.json","alerts.request.json"]}
put("grafana.json",g)
print("Private candidates prepared; review full diffs, run native checks, then set prerequisites_reviewed=true and pin profile hashes.")
