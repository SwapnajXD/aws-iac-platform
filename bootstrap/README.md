# Terraform state bootstrap

This directory creates the shared S3 state bucket, DynamoDB lock table, GitHub Actions OIDC provider, and per-environment deployment roles. Bootstrap itself uses local state; preserve that state securely and back it up.

## One-time run order

1. Set `github_owner`, `github_repo`, and a globally unique `state_bucket_name` in a local, untracked tfvars file.
2. Run `terraform init`, `terraform fmt`, and `terraform validate` here.
3. Review `terraform plan`, then apply this bootstrap once from an authorized operator workstation.
4. Record the bucket/table outputs. In each environment directory, copy `backend.hcl.example` to the ignored `backend.hcl`, set its `bucket`, then initialize with `terraform init -backend-config=backend.hcl`.
5. Each environment's `backend.tf` defines the shared backend settings, while the config file supplies the bucket and its own state key. Migrate existing state only after confirming the bucket and lock table exist.

Terraform 1.10+ can also use native S3 state locking (`use_lockfile = true`). This project currently provisions DynamoDB locking for compatibility with the stated backend requirements.

The GitHub `dev`, `staging`, and `prod` roles each require the matching GitHub Environment subject. The separate `plan` role trusts pull request tokens from this repository and receives AWS `ReadOnlyAccess` plus S3 state read access. PR plans must use `-lock=false`; the plan role has no DynamoDB lock-table permissions.
