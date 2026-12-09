#!/usr/bin/env bash
set -euo pipefail
version=${TERRAFORM_VERSION:-1.10.5}
work=${RUNNER_TEMP:-$(mktemp -d)}
mkdir -p "$work/terraform-bin"
archive="$work/terraform_${version}_linux_amd64.zip"
base="https://releases.hashicorp.com/terraform/${version}"
curl --fail --silent --show-error --location "$base/terraform_${version}_linux_amd64.zip" -o "$archive"
curl --fail --silent --show-error --location "$base/terraform_${version}_SHA256SUMS" -o "$work/SHA256SUMS"
expected=$(awk '$2 == "terraform_'"${version}"'_linux_amd64.zip" {print $1}' "$work/SHA256SUMS")
test -n "$expected"
printf '%s  %s\n' "$expected" "$archive" | sha256sum --check --status
unzip -oq "$archive" -d "$work/terraform-bin"
echo "$work/terraform-bin" >> "${GITHUB_PATH:-/dev/null}"
export PATH="$work/terraform-bin:$PATH"
terraform version
