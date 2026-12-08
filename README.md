# Floci AWS Infrastructure as Code & Deployment Automation

Terraform models an AWS-style multi-environment platform and targets the Floci emulator running on Hermes in the Olympus homelab. Terraform keeps using HashiCorp's AWS provider; provider and backend requests go to `http://hermes:4566` from Artemis.

## Connect to homelab Floci

From Artemis, the verified endpoint is `http://hermes:4566`. Override it only if the homelab hostname changes:

```sh
export TF_VAR_floci_endpoint="http://hermes:4566"
```

Set the same endpoint in the ignored environment `backend.hcl` for S3 state and DynamoDB locks. The provider/backend use dummy `test` values, not AWS credentials. Keep Floci reachable only through the trusted homelab path. See [Floci setup](bootstrap/README.md) for backend initialization.

Floci emulates the AWS APIs used here while Terraform retains AWS resource types and the HashiCorp AWS provider. See the [Floci Terraform guide](https://floci.io/floci/getting-started/terraform/) and its [supported services](https://floci.io/aws/).

## Architecture

See [network architecture](docs/network-architecture.md). These AWS resource APIs are emulated on Hermes; this repository does not provision actual AWS cloud resources.

## What this demonstrates

- Reusable Terraform modules and isolated environment state using Hermes Floci's S3 and DynamoDB APIs.
- Private EC2 networking modeled behind a public load balancer.
- IAM/OIDC policies represented through Floci's local IAM API.
- Blue/green traffic shifting through weighted ALB target groups.

## Project phases

| Phase | Scope | Status |
|---|---|---|
| 0 | State and IAM/OIDC bootstrap | Scaffolded for Floci |
| 1 | Network and security foundations | Implemented for dev |
| 2 | ALB, compute, and instance IAM | Implemented for dev |
| 3 | Deployment automation and blue/green rollout | Planned |
