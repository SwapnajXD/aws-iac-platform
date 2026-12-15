#!/usr/bin/env bash
# Explicit cleanup of one complete smoke execution. No prune, discovery-based deletion or AWS.
set -euo pipefail
if [[ "${1:-}" != --execute || $# != 2 ]]; then
  echo "Usage: bash $0 --execute /absolute/smoke-evidence-directory" >&2
  exit 2
fi
results=$(realpath "$2")
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
# Establish that the loopback endpoint still belongs to the recorded namespaced emulator.
python3 "$script_dir/floci_smoke_isolation.py" control "$results" > "$results/cleanup-control.json"
python3 "$script_dir/floci_smoke_isolation.py" ids "$results" > "$results/cleanup-recorded-ids.json"
mapfile -t ids < <(python3 - "$results/cleanup-recorded-ids.json" <<'PY'
import json, sys
ids = json.load(open(sys.argv[1]))
for key in ('instance-id', 'vpc-id', 'subnet-id', 'security-group-id'):
    print(ids[key])
PY
)
[[ ${#ids[@]} == 4 ]]
floci_aws() {
  AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_SESSION_TOKEN=test \
  AWS_EC2_METADATA_DISABLED=true AWS_PAGER='' HTTP_PROXY='' HTTPS_PROXY='' ALL_PROXY='' \
  aws --endpoint-url http://127.0.0.1:14566 --region ap-south-1 "$@"
}
# Read-only proof of all resource tags and relationships BEFORE the first deletion.
floci_aws ec2 describe-instances --instance-ids "${ids[0]}" > "$results/cleanup-instance.json"
floci_aws ec2 describe-vpcs --vpc-ids "${ids[1]}" > "$results/cleanup-vpc.json"
floci_aws ec2 describe-subnets --subnet-ids "${ids[2]}" > "$results/cleanup-subnet.json"
floci_aws ec2 describe-security-groups --group-ids "${ids[3]}" > "$results/cleanup-security-group.json"
python3 "$script_dir/floci_smoke_isolation.py" cleanup "$results" > "$results/verified-cleanup-plan.json"
mapfile -t plan < <(python3 - "$results/verified-cleanup-plan.json" <<'PY'
import json, sys
plan = json.load(open(sys.argv[1]))
for key in ('instance-id', 'vpc-id', 'subnet-id', 'security-group-id', 'emulator-id', 'network-id', 'namespace'):
    print(plan[key])
PY
)
[[ ${#plan[@]} == 7 ]]
floci_aws ec2 terminate-instances --instance-ids "${plan[0]}" > "$results/cleanup-termination.json"
floci_aws ec2 wait instance-terminated --instance-ids "${plan[0]}"
floci_aws ec2 delete-security-group --group-id "${plan[3]}"
floci_aws ec2 delete-subnet --subnet-id "${plan[2]}"
floci_aws ec2 delete-vpc --vpc-id "${plan[1]}"
remaining=$(docker ps -aq --filter "label=floci_namespace=${plan[6]}")
if [[ -n "$remaining" ]]; then
  echo 'Namespaced children remain; refusing broad Docker cleanup. Preserve evidence for review.' >&2
  exit 1
fi
python3 "$script_dir/floci_smoke_isolation.py" control "$results" > "$results/cleanup-control-final.json"
docker stop "${plan[4]}" > "$results/cleanup-stopped.json"
docker rm "${plan[4]}" > "$results/cleanup-removed.json"
docker network rm "${plan[5]}" > "$results/cleanup-network-removed.json"
printf '%s\n' "${plan[6]}" > "$results/cleanup-complete"
echo 'Only the ownership-verified smoke resources were removed. Evidence is retained.'
