# Floci bootstrap and state

This directory configures local bootstrap resources in Floci. Bootstrap itself uses local Terraform state. Real AWS state infrastructure must be provisioned separately through an approved process; this milestone does not create or migrate live infrastructure.

## Start and bootstrap

1. From Artemis, target Floci at `http://hermes:4566`; provider variables in this bootstrap root are Floci-specific.
2. Run `terraform init` and `terraform validate` locally. Do not use this bootstrap root against real AWS.
3. Keep bootstrap's own Terraform state local. For a Floci environment, copy `backend.floci.hcl.example` to the ignored `backend.hcl`, set the bucket, and run `terraform init -backend-config=backend.hcl`.
4. For real AWS, first obtain an approved state bucket with versioning enabled, default encryption, all S3 public access blocks, a TLS-only bucket policy, and access scoped to the operator/CI roles. Copy `backend.aws.hcl.example` to ignored `backend.hcl`, set bucket and region, select `target = "aws"`, and initialize with Terraform >= 1.10.
5. Dev, staging and prod use distinct keys. Never reuse a key across environments. Keep backend config files containing dummy credentials out of Git; AWS credentials are obtained from the approved short-lived identity chain.

Floci backend examples set Hermes S3 and DynamoDB endpoints, path-style access, and dummy credentials. Real AWS examples contain no endpoints or credentials and use `use_lockfile = true` with `dynamodb_table = ""` to clear the Floci-only table inherited from the backend block. The state bucket must retain versions and deny non-TLS requests. The bootstrap state bucket is separate from environment state; do not destroy it as part of application teardown.

IAM/OIDC resources in this root are local emulation scaffolding only and do not authorize real AWS actions. The current plan role's broad `ReadOnlyAccess` attachment is not suitable for real AWS. For real AWS, define separate plan/apply permissions: read only the selected environment state and lock object(s), and grant resource-specific planning/actions plus narrowly scoped `iam:PassRole` only when required. The wildcard principal/action in the bucket TLS-deny policy is necessary to reject insecure requests from every caller; it grants no access. Do not use `-lock=false` for a shared state backend.

## State operations and recovery

- **Locking:** Floci initialization reads the DynamoDB table name from the backend block. Real AWS native locking uses the `.tflock` S3 object and requires read/write/delete permission on that lock object. Do not bypass locking for shared state.
- **Migration:** No state migration is part of setup. Before any approved migration, stop concurrent Terraform runs, make and verify a secure state backup, record source and destination keys, then use `terraform init -migrate-state` with both backends configured. Review the resulting state metadata without printing state contents. Never copy a live state by hand or run migration until explicitly approved.
- **Lock recovery:** Confirm the matching Terraform process/workflow is no longer active before `terraform force-unlock <LOCK_ID>`. Record the incident and lock ID. Force unlock can permit concurrent writes if an operation is still running.
- **State recovery:** Restore the required object version to a separate recovery key first, verify its version and encryption metadata, then follow a reviewed recovery procedure. Do not overwrite the active state until the restore has been checked and approved.
- **Import:** Use reviewed `terraform import` commands only after resource ownership and environment are confirmed; do not edit state JSON by hand.
