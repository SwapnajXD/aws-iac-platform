# Floci bootstrap and state

This directory creates the S3-compatible state bucket, DynamoDB-compatible lock table, and IAM/OIDC resources inside the Floci service running on Hermes. Bootstrap uses local Terraform state. These resources exist only in the homelab emulator; they do not create AWS cloud resources.

## Start and bootstrap

1. From Artemis, use `http://hermes:4566` (verified reachable) or set `TF_VAR_floci_endpoint` if Hermes's hostname changes.
2. Run `terraform init` and `terraform validate` in this directory. The AWS provider is configured with Hermes Floci endpoints and dummy `test` credentials.
3. Keep bootstrap's own Terraform state local. Create the state bucket and lock table in Floci before initializing environment backends.
4. Record the bucket/table outputs. In each environment directory, copy `backend.hcl.example` to the ignored `backend.hcl`, set `bucket` to the Floci state bucket name, then initialize with `terraform init -backend-config=backend.hcl`.
5. Each environment has its own state key and uses Hermes Floci's shared DynamoDB lock table.

The environment backend examples set the Hermes Floci S3 and DynamoDB endpoints, path-style S3 access, and dummy credentials. Do not replace these with real AWS credentials. Floci supports the S3 backend and DynamoDB locking used here. Terraform 1.10+ can also lock natively in S3, but this project keeps the DynamoDB table for compatibility with the backend design.

The IAM roles and OIDC provider are local emulated resources. They do not let GitHub Actions assume roles in a real AWS account. PR plan workflows use `-lock=false`; the plan role has no DynamoDB lock-table permissions.
