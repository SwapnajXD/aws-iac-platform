# Terraform state bootstrap

This directory creates the shared S3 state bucket, DynamoDB lock table, GitHub Actions OIDC provider, and per-environment deployment roles. Bootstrap itself uses local state; preserve that state securely and back it up.

## One-time run order

1. Set `github_owner`, `github_repo`, and a globally unique `state_bucket_name` in a local, untracked tfvars file.
2. Run `terraform init`, `terraform fmt`, and `terraform validate` here.
3. Review `terraform plan`, then apply this bootstrap once from an authorized operator workstation.
4. Record the bucket/table outputs, then configure each environment's backend with its own state key and the shared lock table.
5. Migrate each environment state only after confirming the bucket and lock table exist.

Terraform 1.10+ can also use native S3 state locking (`use_lockfile = true`). This project currently provisions DynamoDB locking for compatibility with the stated backend requirements.
