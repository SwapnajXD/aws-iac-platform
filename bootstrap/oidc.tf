resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

locals {
  environment_roles  = toset(["dev", "staging", "prod"])
  repository_subject = "repo:${var.github_owner}/${var.github_repo}"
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
          "token.actions.githubusercontent.com:sub" = "${local.repository_subject}:environment:${each.key}"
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

resource "aws_iam_role" "github_plan" {
  name = "${var.project_name}-plan-github-actions"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${local.repository_subject}:pull_request"
        }
      }
    }]
  })
  tags = {
    Project     = var.project_name
    Environment = "plan"
    ManagedBy   = "terraform"
  }
}

resource "aws_iam_role_policy_attachment" "github_plan_readonly" {
  role       = aws_iam_role.github_plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

resource "aws_iam_role_policy" "github_plan_state_access" {
  name = "terraform-state-plan-access"
  role = aws_iam_role.github_plan.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        # Listing the bucket is required by S3 backend workspace/state discovery; object reads are limited to this bootstrap bucket.
        Action = ["s3:GetObject", "s3:ListBucket"]
        Resource = [
          aws_s3_bucket.terraform_state.arn,
          "${aws_s3_bucket.terraform_state.arn}/*"
        ]
      },
    ]
  })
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
  description = "IAM role ARNs assumed by GitHub Actions for each environment and pull request plans."
  value = merge(
    { for environment, role in aws_iam_role.github_environment : environment => role.arn },
    { plan = aws_iam_role.github_plan.arn }
  )
}
