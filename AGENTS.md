# Project rules

- Default AWS region: `ap-south-1`.
- Compute runs on EC2 Auto Scaling Groups in private subnets behind a public ALB. Do not use ECS.
- Access instances only with AWS Systems Manager Session Manager. Do not add SSH, key pairs, port 22, or bastions.
- GitHub Actions assumes AWS IAM roles through OIDC, with a separate role per environment. Never use static AWS keys.
- Terraform state uses an S3 backend with versioning, encryption, and public access blocked, plus a DynamoDB lock table.
- Environments are `dev`, `staging`, and `prod`, with separate state keys and shared modules.
- Blue/green deployments use two ALB target groups and a weighted listener. Rollback means flipping the weights.
- The application image is built in the separate `demo-web-app` repository and published to ECR. This repository only references its image tag.
- Terraform version must be >= 1.9 and the AWS provider constraint is `~> 5.0`; pin tool/provider versions.
- Every module contains `main.tf`, `variables.tf`, `outputs.tf`, and `README.md`. Variables have descriptions and sensible validation.
- Tag all resources with `Project`, `Environment`, and `ManagedBy = "terraform"`; add `TTL` in dev.
- Use least-privilege IAM. Any wildcard action or resource needs a code comment explaining why it is necessary.
- Never hardcode account IDs, ARNs, or secrets.
- Run `terraform fmt` and `terraform validate` before finishing each task.
- Never run `terraform apply` or `terraform destroy`. Run plans only when explicitly asked.
