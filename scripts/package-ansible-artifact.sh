#!/usr/bin/env bash
set -euo pipefail

version=${1:?usage: package-ansible-artifact.sh VERSION OUTPUT_DIR}
out_dir=${2:?usage: package-ansible-artifact.sh VERSION OUTPUT_DIR}
if [[ ! "$version" =~ ^v[0-9]+([.-][A-Za-z0-9]+)*$ ]]; then
  echo "version must be an immutable value such as v1.2.3" >&2
  exit 2
fi
repo_root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$out_dir"
archive="$out_dir/ansible-${version}.tar.gz"
sha_file="$archive.sha256"
temp_dir=$(mktemp -d)
trap 'rm -rf "$temp_dir"' EXIT
cp -a "$repo_root/ansible/." "$temp_dir/"
ansible-galaxy collection download -r "$repo_root/ansible/requirements.yml" -p "$temp_dir/vendor"
mkdir -p "$temp_dir/.collections/ansible_collections"
for collection_archive in "$temp_dir"/vendor/*.tar.gz; do
  ansible-galaxy collection install "$collection_archive" --collections-path "$temp_dir/.collections"
done
rm -rf "$temp_dir/vendor"
tar -czf "$archive" -C "$temp_dir" --exclude='*.retry' .
sha256sum "$archive" > "$sha_file"
printf 'artifact=%s\nsha256=%s\n' "$archive" "$(cut -d' ' -f1 "$sha_file")"
