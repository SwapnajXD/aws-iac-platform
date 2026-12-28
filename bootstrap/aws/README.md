# Disposable AWS demonstration bootstrap

This separate root uses the standard AWS provider and the operator's approved short-lived AWS identity in Mumbai. It creates a dedicated versioned, encrypted, private TLS-only state bucket, an artifact bucket, an SSM transfer bucket and an immutable private ECR repository for the separately built DeployLab image. It does not provision OIDC trust or roles. The existing `bootstrap/` root remains Floci-only.

Use a new private working directory and local bootstrap state. Review account identity, the cost estimate and the saved plan before the operator applies it. Use Terraform >= 1.10 with the locked provider. Configure the dev environment's S3 backend with the state bucket output and native `use_lockfile = true`. Do not migrate the Floci state.

The state and artifact buckets retain all versions until explicitly emptied after evidence and state-backup review. The SSM transfer bucket expires objects and noncurrent versions after one day. The three buckets and the ECR repository refuse forced deletion. Remove the application environment first, verify the empty remote environment state, preserve a private bootstrap/state backup, and only then review deletion of these dedicated dependencies and their contents. The operator owns apply and destroy operations. See [the AWS demonstration runbook](../../docs/aws-demonstration.md).
