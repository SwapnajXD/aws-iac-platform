#!/usr/bin/env python3
"""Read-only inventory preview for TTL-tagged Terraform dev resources."""

import argparse
from datetime import date
import json
import os
import subprocess
import sys
from pathlib import Path


def run_json(command: list[str], *, stdin: str | None = None) -> dict:
    result = subprocess.run(
        command,
        input=stdin,
        text=True,
        check=True,
        capture_output=True,
    )
    return json.loads(result.stdout)


def state_resource_addresses(state: dict) -> dict[str, str]:
    """Return ARN/id to Terraform address mapping without exposing attributes."""
    found: dict[str, str] = {}

    # `terraform state pull` emits the versioned raw state schema, whose
    # resource instances are stored at the document root.
    if isinstance(state.get("resources"), list):
        for resource in state["resources"]:
            prefix = resource.get("module", "")
            kind = "data." if resource.get("mode") == "data" else ""
            address = ".".join(part for part in (prefix, kind + resource.get("type", "unknown"), resource.get("name", "unknown")) if part)
            for instance in resource.get("instances", []):
                index_key = instance.get("index_key")
                instance_address = address
                if isinstance(index_key, str):
                    instance_address += f"[{json.dumps(index_key)}]"
                elif isinstance(index_key, int):
                    instance_address += f"[{index_key}]"
                values = instance.get("attributes") or {}
                for key in ("arn", "id"):
                    value = values.get(key)
                    if isinstance(value, str) and value:
                        found[value] = instance_address
        return found

    def visit(module: dict) -> None:
        for resource in module.get("resources", []):
            values = resource.get("values") or {}
            for key in ("arn", "id"):
                value = values.get(key)
                if isinstance(value, str) and value:
                    found[value] = resource.get("address", "unknown")
        for child in module.get("child_modules", []):
            visit(child)

    root = state.get("values", {}).get("root_module", {})
    visit(root)
    return found


def verify_backend_metadata(path: Path) -> None:
    if not path.is_file():
        raise SystemExit("Terraform backend metadata is missing; initialize the dev root for the intended AWS backend first.")
    metadata = json.loads(path.read_text())
    backend = metadata.get("backend", {})
    config = backend.get("config", {})
    if backend.get("type") != "s3":
        raise SystemExit("Refusing preview: Terraform dev root is not initialized with an S3 backend.")
    if any(config.get(key) for key in ("endpoint", "endpoints", "s3_use_path_style")):
        raise SystemExit("Refusing preview: backend metadata contains an endpoint override or S3-compatible setting.")
    if config.get("use_lockfile") is not True:
        raise SystemExit("Refusing preview: AWS S3 native state locking (use_lockfile=true) is not selected.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["aws"], required=True, help="Explicitly confirm the intended target is real AWS.")
    parser.add_argument("--expected-account-id", required=True, help="Expected 12-digit AWS account ID for identity confirmation.")
    parser.add_argument("--region", required=True, help="AWS region for the read-only resource inventory.")
    parser.add_argument("--ttl", required=True, help="Exact YYYY-MM-DD TTL tag value to inventory.")
    parser.add_argument("--project", default="aws-iac-platform", help="Project tag value (default: aws-iac-platform).")
    args = parser.parse_args()
    if len(args.expected_account_id) != 12 or not args.expected_account_id.isdigit() or args.expected_account_id == "000000000000":
        parser.error("--expected-account-id must be 12 digits")
    try:
        date.fromisoformat(args.ttl)
    except ValueError:
        parser.error("--ttl must use YYYY-MM-DD format")

    repo = Path(__file__).resolve().parents[1]
    dev_root = repo / "environments" / "dev"
    verify_backend_metadata(dev_root / ".terraform" / "terraform.tfstate")
    if any(key.startswith("AWS_ENDPOINT_URL") and value for key, value in os.environ.items()):
        raise SystemExit("Refusing preview: AWS endpoint override environment variables are set.")

    try:
        identity = run_json(["aws", "sts", "get-caller-identity", "--region", args.region])
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError):
        raise SystemExit("Unable to verify AWS identity; no inventory was queried.") from None
    if identity.get("Account") != args.expected_account_id:
        raise SystemExit("Refusing preview: active AWS account does not match --expected-account-id.")

    try:
        state = run_json(["terraform", "-chdir=" + str(dev_root), "state", "pull"])
        inventory = run_json(
            [
                "aws",
                "resourcegroupstaggingapi",
                "get-resources",
                "--region",
                args.region,
                "--tag-filters",
                f"Key=Project,Values={args.project}",
                "Key=Environment,Values=dev",
                f"Key=TTL,Values={args.ttl}",
                "Key=ManagedBy,Values=terraform",
                "--output",
                "json",
            ]
        )
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError):
        raise SystemExit("Read-only state/inventory query failed; no resources were changed.") from None

    addresses = state_resource_addresses(state)
    resources = inventory.get("ResourceTagMappingList", [])
    print(f"Read-only AWS cleanup preview | account={args.expected_account_id} region={args.region} environment=dev TTL={args.ttl}")
    if not resources:
        print("No resources match the exact Project, Environment=dev, and TTL filters.")
    else:
        for item in sorted(resources, key=lambda row: row.get("ResourceARN", "")):
            arn = item.get("ResourceARN", "unknown")
            address = addresses.get(arn)
            ownership = f"Terraform state: {address}" if address else "Terraform state: no exact ARN/id match; inspect manually"
            print(f"- {arn} | {ownership}")
    print("Preview only: no plans, state writes, notifications, or resource changes were performed.")
    print("Cleanup remains a separate, manually approved Terraform change after reviewing ownership, dependencies, and retained data.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
