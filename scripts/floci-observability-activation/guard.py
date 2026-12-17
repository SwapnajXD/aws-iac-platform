import hashlib,json,os,sys
from pathlib import Path
mode,source,*rest=sys.argv[1:];p=Path(source).resolve();c=json.loads(p.read_text())
assert p.stat().st_mode & 0o077 == 0, "Profile must be 0600"
def path(v):
 q=Path(v);return q if q.is_absolute() else p.parent/q
if mode=="get":
 v=c[rest[0]];assert v is not None and isinstance(v,(str,int)), "Unfilled profile";print(v)
elif mode=="file":
 v=c[rest[0]];assert isinstance(v,str);q=path(v);assert q.is_file() and not q.is_symlink();print(q)
elif mode=="pins":
 assert c["pins"] and c.get("prerequisites_reviewed") is True, "Prerequisite gate pending"
 for name,digest in c["pins"].items():
  q=path(name);assert q.is_file() and not q.is_symlink();assert hashlib.sha256(q.read_bytes()).hexdigest()==digest, "Private input changed"
else:raise SystemExit(1)
