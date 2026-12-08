# Project rules

- Use Floci as the local target for all AWS-compatible Terraform APIs. Do not target a real AWS account or endpoint.
- Terraform uses the standard HashiCorp AWS provider because Floci emulates AWS APIs. Use the Floci service running on Hermes at `http://hermes:4566` from Artemis; override `floci_endpoint` only when needed for the same homelab service.
- The default AWS-compatible region is `ap-south-1`.
- Floci's local provider/backend authentication may use the literal dummy credentials `test`; never use real or static AWS credentials.
- Compute is modeled as an EC2 Auto Scaling Group in private subnets behind a public ALB. Do not use ECS.
- Model access with SSM Session Manager only. Do not add SSH, key pairs, port 22, or bastions.
- IAM/OIDC resources are emulated locally; do not configure GitHub Actions to assume roles in a real AWS account.
- State uses Floci's S3-compatible API with versioning, encryption, and public access blocked, plus its DynamoDB-compatible lock table.
- Environments are `dev`, `staging`, and `prod`, with separate state keys and shared modules.
- Blue/green deployments use two ALB target groups and a weighted listener. Rollback means flipping the weights.
- The application image is built in the separate `demo-web-app` repository and published to ECR. This repository only references the image tag.
- Terraform version must be >= 1.9 and the AWS provider constraint is `~> 5.0`; pin tool/provider versions.
- Every module contains `main.tf`, `variables.tf`, `outputs.tf`, and `README.md`. Variables have descriptions and sensible validation.
- Tag all resources with `Project`, `Environment`, and `ManagedBy = "terraform"`; add `TTL` in dev.
- Use least-privilege IAM. Any wildcard action or resource needs a code comment explaining why it is necessary.
- Never hardcode account IDs, ARNs, or real secrets.
- Run `terraform fmt` and `terraform validate` before finishing each task. Validation must not require real AWS credentials.
- Never run `terraform apply` or `terraform destroy`. Run plans only when explicitly asked.
