# CI/CD security notes

GitHub Actions deployment roles require the matching `dev`, `staging`, or `prod` GitHub Environment. Pull request workflows use the repository-scoped `plan` role with `ReadOnlyAccess` and read-only access to the Terraform state bucket.

Run pull request plans with `-lock=false`. The plan role has no DynamoDB permissions, so it cannot acquire, modify, or release a state lock. State read access can expose values stored in Terraform state; never store secrets or passwords in Terraform-managed resources or state.
