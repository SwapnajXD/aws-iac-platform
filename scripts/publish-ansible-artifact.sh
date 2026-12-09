#!/usr/bin/env bash
set -euo pipefail
bucket=${1:?usage: publish-ansible-artifact.sh BUCKET VERSION ARTIFACT SHA256}
version=${2:?usage: publish-ansible-artifact.sh BUCKET VERSION ARTIFACT SHA256}
artifact=${3:?usage: publish-ansible-artifact.sh BUCKET VERSION ARTIFACT SHA256}
expected=${4:?usage: publish-ansible-artifact.sh BUCKET VERSION ARTIFACT SHA256}
[[ "$version" =~ ^v[0-9]+([.-][A-Za-z0-9]+)*$ ]] || { echo "invalid immutable version" >&2; exit 2; }
actual=$(sha256sum "$artifact" | cut -d' ' -f1)
[[ "$actual" == "$expected" ]] || { echo "checksum mismatch" >&2; exit 1; }
key="releases/ansible/${version}/ansible.tar.gz"
aws s3 cp "$artifact" "s3://${bucket}/${key}" --sse AES256 --metadata "sha256=${actual}" --only-show-errors
printf 'bucket=%s\nkey=%s\nsha256=%s\n' "$bucket" "$key" "$actual"
