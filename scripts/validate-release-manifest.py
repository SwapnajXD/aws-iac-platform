#!/usr/bin/env python3
"""Validate a release manifest and emit non-secret Terraform tfvars."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def validate(data: object) -> dict[str, str | int]:
    if not isinstance(data, dict):
        raise ValueError("manifest must be a JSON object")
    expected = {"schema_version", "source_commit", "ansible_source_commit", "image_digest", "ansible_artifact_key", "ansible_artifact_sha256"}
    if set(data) != expected:
        raise ValueError(f"manifest keys must be exactly: {', '.join(sorted(expected))}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported schema_version")
    checks = {
        "source_commit": r"^[0-9a-f]{40}$",
        "ansible_source_commit": r"^[0-9a-f]{40}$",
        "image_digest": r"^[0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/.+@sha256:[a-f0-9]{64}$",
        "ansible_artifact_key": r"^releases/ansible/v[0-9]+([.-][A-Za-z0-9]+)*/ansible\.tar\.gz$",
        "ansible_artifact_sha256": r"^[a-fA-F0-9]{64}$",
    }
    for key, pattern in checks.items():
        if not isinstance(data[key], str) or not re.fullmatch(pattern, data[key]):
            raise ValueError(f"invalid {key}")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--tfvars", type=Path)
    parser.add_argument("--checksum", type=Path)
    args = parser.parse_args()
    try:
        raw = args.manifest.read_bytes()
        manifest = validate(json.loads(raw))
        if args.checksum:
            args.checksum.write_text(hashlib.sha256(raw).hexdigest() + "\n")
        if args.tfvars:
            # App image is immutable digest, and the artifact key/digest are fed to Terraform.
            image = manifest["image_digest"]
            registry, image_ref = image.split("/", 1)
            account = registry.split(".", 1)[0]
            region = registry.split(".ecr.", 1)[1].split(".amazonaws.com", 1)[0]
            repository = image_ref.split("@", 1)[0]
            vals = {
                "app_image": image,
                "release_source_commit": manifest["source_commit"],
                "ansible_artifact_key": manifest["ansible_artifact_key"],
                "ansible_artifact_sha256": manifest["ansible_artifact_sha256"],
                "ecr_registry": registry,
                "ecr_repository_arn": f"arn:aws:ecr:{region}:{account}:repository/{repository}",
            }
            args.tfvars.write_text(json.dumps(vals, sort_keys=True) + "\n")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"release manifest invalid: {exc}", file=sys.stderr)
        return 1
    print("release manifest valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
