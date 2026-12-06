data "tls_certificate" "github" {
  url = "https://token.actions.githubusercontent.com"
}

resource "aws_iam_openid_connect_provider" "github" {
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = [data.tls_certificate.github.certificates[0].sha1_fingerprint]
}

locals {
  environment_roles = toset(["dev", "staging", "prod"])
  oidc_subject = {
    for environment in local.environment_roles : environment => environment == "prod" ? "repo:${var.github_owner}/${var.github_repo}:environment:prod" : "repo:${var.github_owner}/${var.github_repo}:ref:refs/heads/${environment}"
  }
}

resource "aws_iam_role" "github_environment" {
  for_each = local.environment_roles
  name     = "${var.project_name}-${each.key}-github-actions"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = local.oidc_subject[each.key]
        }
      }
    }]
  })
  tags = {
    Project     = var.project_name
    Environment = each.key
    ManagedBy   = "terraform"
  }
}

# TODO: Replace this intentionally empty placeholder with narrowly scoped deployment permissions after deployment modules exist.
resource "aws_iam_role_policy" "github_placeholder" {
  for_each = local.environment_roles
  name     = "deployment-placeholder"
  role     = aws_iam_role.github_environment[each.key].id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = []
  })
}

output "github_role_arns" {
  description = "IAM role ARNs assumed by GitHub Actions for each environment."
  value       = { for environment, role in aws_iam_role.github_environment : environment => role.arn }
}
