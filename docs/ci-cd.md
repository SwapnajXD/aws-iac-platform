# CI/CD and Floci

This repository targets the Floci service running on Hermes in the homelab. The IAM deployment and plan roles model AWS trust and permissions inside the emulator; they are not usable as GitHub Actions credentials for a real AWS account. Terraform runs from a machine that can reach Hermes on port 4566, and provider/backend authentication uses only the dummy credential values `test`.

If local PR plan automation is added, run Terraform with `-lock=false`. The plan role has no DynamoDB permissions. State read access can expose stored values, so never store secrets or passwords in Terraform-managed resources or state.
