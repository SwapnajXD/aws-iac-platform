"""Read one root-owned configuration over existing SSH; password stays in stdin/memory."""
import argparse,getpass,os,re,shlex,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("host");p.add_argument("remote_path");p.add_argument("output");p.add_argument("--ssh-config",required=True);a=p.parse_args()
assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",a.host)
assert a.remote_path.startswith("/") and "\n" not in a.remote_path
password=getpass.getpass("Remote sudo password (not stored): ")
r=subprocess.run(["ssh","-F",a.ssh_config,"-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=8",a.host,"sudo -S -p '' cat -- "+shlex.quote(a.remote_path)],input=(password+"\n").encode(),capture_output=True,timeout=20);password=None
assert r.returncode==0 and len(r.stdout)<1048576,"Read-only snapshot failed; no output written"
os.umask(0o077)
with Path(a.output).open("xb") as f:f.write(r.stdout)
print("Exact private snapshot captured; review without publishing contents.")
