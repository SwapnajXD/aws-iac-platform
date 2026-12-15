#!/usr/bin/env bash
# Explicit operator-run smoke test only. Never run from PR CI. No Terraform or real AWS.
set -euo pipefail
if [[ "${1:-}" != --execute || $# != 2 ]]; then
  echo "Usage (after separate runtime approval): FLOCI_IMAGE=sha256:... FLOCI_NETWORK_HELPER_IMAGE=sha256:... bash $0 --execute /absolute/reviewed-bundle" >&2
  exit 2
fi
: "${FLOCI_IMAGE:?Set the installed Floci 2.6.0 image ID}"
: "${FLOCI_NETWORK_HELPER_IMAGE:?Set the installed compatible network-helper image ID}"
[[ "$FLOCI_IMAGE" =~ ^sha256:[a-f0-9]{64}$ && "$FLOCI_NETWORK_HELPER_IMAGE" =~ ^sha256:[a-f0-9]{64}$ ]]
bundle=$(realpath "$2")
(cd "$bundle" && sha256sum --check SHA256SUMS)
docker image inspect "$FLOCI_IMAGE" "$FLOCI_NETWORK_HELPER_IMAGE" >/dev/null
image=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["image_digest"])' "$bundle/release.json")
ami=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["ami_id"])' "$bundle/release.json")
docker image inspect "$image" > /tmp/deploylab-smoke-image-inspect.json
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
manifest_args=()
if [[ -f "$bundle/image-manifest.json" ]]; then manifest_args+=("$bundle/image-manifest.json"); fi
engine_image_id=$(python3 "$script_dir/floci_image_evidence.py" "$bundle/release.json" /tmp/deploylab-smoke-image-inspect.json "${manifest_args[@]}")
# Fixed isolated names deliberately fail on collision; never reuse an existing emulator/network.
if docker container inspect floci-deploylab-smoke >/dev/null 2>&1; then
  echo 'Refusing to reuse existing smoke emulator' >&2; exit 1
fi
if docker network inspect floci-deploylab-smoke >/dev/null 2>&1; then
  echo 'Refusing to reuse existing smoke network' >&2; exit 1
fi
results=$(mktemp -d /tmp/deploylab-smoke-results.XXXXXX)
echo "Evidence directory: $results"
smoke_namespace=$(python3 -c 'import uuid; print("deploylab-smoke-" + str(uuid.uuid4()))')
printf '%s\n' "$smoke_namespace" > "$results/namespace"
existing_children=$(docker ps -aq --filter "label=floci_namespace=$smoke_namespace")
existing_networks=$(docker network ls -q --filter "label=floci_namespace=$smoke_namespace")
[[ -z "$existing_children" && -z "$existing_networks" ]]
cp "$bundle/release.json" "$results/release.json"
docker network create --driver bridge \
  --opt com.docker.network.bridge.host_binding_ipv4=127.0.0.1 \
  --label "io.floci.smoke.namespace=$smoke_namespace" \
  floci-deploylab-smoke > "$results/network-id"
docker run --pull=never -d --name floci-deploylab-smoke --network floci-deploylab-smoke \
  -p 127.0.0.1:14566:4566 \
  --mount "type=bind,src=$bundle/image-catalog.yaml,dst=/config/image-catalog.yaml,readonly" \
  --mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock \
  --label "io.floci.smoke.namespace=$smoke_namespace" \
  -e FLOCI_STORAGE_MODE=memory \
  -e "FLOCI_DOCKER_RESOURCE_NAMESPACE=$smoke_namespace" \
  -e FLOCI_SERVICES_DOCKER_NETWORK=floci-deploylab-smoke \
  -e FLOCI_SERVICES_EC2_IMAGE_CATALOG_PATH=/config/image-catalog.yaml \
  -e FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true \
  -e "FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_HELPER_IMAGE=$FLOCI_NETWORK_HELPER_IMAGE" \
  "$FLOCI_IMAGE" > "$results/emulator-id"
python3 "$script_dir/floci_smoke_isolation.py" control "$results" > "$results/verified-control.json"
floci_aws() {
  AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_SESSION_TOKEN=test \
  AWS_EC2_METADATA_DISABLED=true AWS_PAGER='' HTTP_PROXY='' HTTPS_PROXY='' ALL_PROXY='' \
  aws --endpoint-url http://127.0.0.1:14566 --region ap-south-1 "$@"
}
ready=false
for attempt in $(seq 1 30); do
  if floci_aws ec2 describe-images --image-ids "$ami" > "$results/catalog-selection.json" 2>/dev/null; then ready=true; break; fi
  sleep 1
done
[[ "$ready" == true ]]
python3 - "$results/catalog-selection.json" "$bundle/release.json" <<'PY'
import json, sys
response, release = [json.load(open(path)) for path in sys.argv[1:]]
assert len(response['Images']) == 1 and response['Images'][0]['ImageId'] == release['ami_id']
PY
vpc=$(floci_aws ec2 create-vpc --cidr-block 10.88.0.0/16 --tag-specifications "ResourceType=vpc,Tags=[{Key=SmokeNamespace,Value=$smoke_namespace}]" --query Vpc.VpcId --output text)
printf '%s\n' "$vpc" > "$results/vpc-id"
subnet=$(floci_aws ec2 create-subnet --vpc-id "$vpc" --cidr-block 10.88.1.0/24 --availability-zone ap-south-1a --tag-specifications "ResourceType=subnet,Tags=[{Key=SmokeNamespace,Value=$smoke_namespace}]" --query Subnet.SubnetId --output text)
printf '%s\n' "$subnet" > "$results/subnet-id"
sg=$(floci_aws ec2 create-security-group --vpc-id "$vpc" --group-name deploylab-smoke --description 'Isolated Floci smoke; no ingress' --tag-specifications "ResourceType=security-group,Tags=[{Key=SmokeNamespace,Value=$smoke_namespace}]" --query GroupId --output text)
printf '%s\n' "$sg" > "$results/security-group-id"
# No SSH, inbound rule, public IP, IAM profile, ASG, ALB or existing state is used.
iid=$(floci_aws ec2 run-instances --image-id "$ami" --instance-type t3.micro \
  --network-interfaces "DeviceIndex=0,SubnetId=$subnet,Groups=$sg,AssociatePublicIpAddress=false" \
  --metadata-options HttpTokens=required,HttpPutResponseHopLimit=1 \
  --tag-specifications "ResourceType=instance,Tags=[{Key=SmokeNamespace,Value=$smoke_namespace}]" \
  --user-data "file://$bundle/user-data.py" --query 'Instances[0].InstanceId' --output text)
printf '%s\n' "$iid" > "$results/instance-id"
guest=''
for attempt in $(seq 1 120); do
  mapfile -t candidates < <(docker ps -q --no-trunc --filter "label=floci_namespace=$smoke_namespace" --filter "label=io.floci.owner=$smoke_namespace/4566" --filter "label=io.floci.resource-id=$iid" --filter label=io.floci.service=ec2 --filter label=io.floci.security-group.workload=true)
  if [[ ${#candidates[@]} == 1 ]]; then guest=${candidates[0]}; break; fi
  sleep 2
done
[[ -n "$guest" ]]
printf '%s\n' "$guest" > "$results/guest-id"
python3 "$script_dir/floci_smoke_isolation.py" runtime "$results" > "$results/verified-isolation.json"
docker inspect "$guest" > "$results/guest-inspect.json"
python3 - "$results/guest-inspect.json" "$engine_image_id" <<'PY'
import json, sys
guest = json.load(open(sys.argv[1]))[0]
assert guest['Image'] == sys.argv[2]
assert guest['Config']['User'] == '10001:10001'
assert guest['Config']['Cmd'] == ['tail', '-f', '/dev/null'] and not guest['Config'].get('Entrypoint')
assert guest['HostConfig']['Privileged'] is False
assert not guest['HostConfig'].get('CapAdd')
assert {'NET_ADMIN', 'NET_RAW'} <= set(guest['HostConfig']['CapDrop'])
assert guest['HostConfig']['NetworkMode'].startswith('container:')
assert not guest['Mounts'], 'Application guest must not receive host mounts or Docker socket'
PY
healthy=false
for attempt in $(seq 1 120); do
  if docker exec --user 10001:10001 "$guest" python -c 'import urllib.request; urllib.request.urlopen("http://127.0.0.1:8080/readyz",timeout=2)' >/dev/null 2>&1; then healthy=true; break; fi
  sleep 2
done
[[ "$healthy" == true ]]
floci_aws ec2 describe-instances --instance-ids "$iid" > "$results/instance.json"
docker exec -i --user 10001:10001 "$guest" python - "$iid" <<'PY' > "$results/runtime-checks.json"
import json, os, pathlib, socket, sys, urllib.request, urllib.error
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(path):
    with opener.open('http://127.0.0.1:8080' + path, timeout=2) as response:
        assert response.status == 200
        return response.read(8192)
assert os.getuid() == 10001 and os.getgid() == 10001
try:
    with socket.create_connection(('127.0.0.1', 22), timeout=1):
        raise AssertionError('Unexpected SSH listener')
except OSError:
    pass
for path in ('/', '/healthz', '/readyz'): get(path)
state = json.loads(pathlib.Path('/tmp/deploylab/process.json').read_text())
release = state['release']
version = json.loads(get('/version'))
assert version['version'] == release['version'] and version['gitSha'] == release['source_commit']
assert version['imageDigest'] == release['image_digest'].split('@')[1] and version['environment'] == 'dev'
runtime = json.loads(get('/api/runtime'))
assert runtime['instanceId'] == sys.argv[1] and runtime['region'] == release['region']
assert runtime['availabilityZone'] in (None, 'ap-south-1a')
child = dict(item.split('=', 1) for item in pathlib.Path('/proc/' + str(state['pid']) + '/environ').read_text().split('\0') if '=' in item)
assert {key for key in child if key.startswith('AWS_')} == {'AWS_REGION'}
assert child['ENABLE_EXPERIMENTS'] == 'false' and 'EXPERIMENT_TOKEN' not in child
metadata = 'unreachable'
try:
    request = urllib.request.Request('http://169.254.169.254/latest/api/token', method='PUT', headers={'X-aws-ec2-metadata-token-ttl-seconds': '60'})
    with opener.open(request, timeout=2) as response: token = response.read(2048).decode('ascii')
    request = urllib.request.Request('http://169.254.169.254/latest/meta-data/iam/security-credentials/', headers={'X-aws-ec2-metadata-token': token})
    try:
        with opener.open(request, timeout=2) as response:
            raise AssertionError('Guest unexpectedly receives instance-profile credentials')
    except urllib.error.HTTPError as error:
        assert error.code in (403, 404)
        metadata = 'reachable; credential endpoint denied/absent (not AWS isolation proof)'
except urllib.error.HTTPError as error:
    assert error.code in (401, 403, 404, 405)
    metadata = 'IMDS token endpoint denied: ' + str(error.code)
except urllib.error.URLError:
    pass
print(json.dumps({'version': version, 'runtime': runtime, 'metadata_boundary': metadata}, sort_keys=True))
PY
python3 - "$results/instance.json" <<'PY'
import json, sys
instance = json.load(open(sys.argv[1]))['Reservations'][0]['Instances'][0]
assert not instance.get('IamInstanceProfile')
PY
before=$(docker exec --user 10001:10001 "$guest" python -c 'import json; print(json.load(open("/tmp/deploylab/process.json"))["pid"])')
docker exec --user 10001:10001 "$guest" /var/lib/user-data.sh > "$results/repeated-startup.log"
after=$(docker exec --user 10001:10001 "$guest" python -c 'import json; print(json.load(open("/tmp/deploylab/process.json"))["pid"])')
[[ "$before" == "$after" ]]
python3 "$script_dir/floci_smoke_isolation.py" runtime "$results" > "$results/verified-isolation-final.json"
docker logs "$(cat "$results/emulator-id")" > "$results/emulator.log" 2>&1
printf 'Smoke passed. Evidence: %s\nInstance: %s\nGuest: %s\n' "$results" "$iid" "$guest"
echo 'Resources intentionally retained. Use scripts/floci-deploylab-cleanup.sh --execute EVIDENCE_DIRECTORY after review; ownership checks precede every cleanup. No existing ASG is changed.'
