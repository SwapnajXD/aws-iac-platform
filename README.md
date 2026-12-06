# AWS Infrastructure as Code & Deployment Automation

Terraform infrastructure and deployment automation for a multi-environment AWS platform.

## Architecture

Placeholder: see [network architecture](docs/network-architecture.md).

## What this demonstrates

- Reusable Terraform modules and isolated environment state.
- Private EC2 networking behind a public load balancer.
- OIDC-based GitHub Actions access and secure Terraform state foundations.
- GitHub Environment-scoped deployment roles and a pull-request-only plan role.
- Partial S3 backend configuration with per-environment bucket values supplied through ignored `backend.hcl` files.
- Blue/green traffic shifting through weighted ALB target groups.

## Project phases

| Phase | Scope | Status |
|---|---|---|
| 0 | State and GitHub OIDC bootstrap | Scaffolded |
| 1 | Network and security foundations | Implemented for dev |
| 2 | ALB, compute, and instance IAM | Implemented for dev |
| 3 | Deployment automation and blue/green rollout | Planned |
