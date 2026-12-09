resource "aws_cloudwatch_log_group" "app" {
  name              = var.app_log_group_name
  retention_in_days = var.log_retention_days
  tags              = var.tags
  #checkov:skip=CKV_AWS_338: Retention is intentionally environment-configurable at dev 7, staging 14, and prod 30 days to control cost.
  #checkov:skip=CKV_AWS_158: CloudWatch Logs encrypts data at rest with its AWS-managed key; a customer-managed key is an optional paid control.
}

resource "aws_cloudwatch_log_group" "bootstrap" {
  name              = var.bootstrap_log_group_name
  retention_in_days = var.log_retention_days
  tags              = var.tags
  #checkov:skip=CKV_AWS_338: Retention is intentionally environment-configurable at dev 7, staging 14, and prod 30 days to control cost.
  #checkov:skip=CKV_AWS_158: CloudWatch Logs encrypts data at rest with its AWS-managed key; a customer-managed key is an optional paid control.
}

resource "aws_cloudwatch_log_group" "deployment" {
  name              = var.deployment_log_group_name
  retention_in_days = var.log_retention_days
  tags              = var.tags
  #checkov:skip=CKV_AWS_338: Retention is intentionally environment-configurable at dev 7, staging 14, and prod 30 days to control cost.
  #checkov:skip=CKV_AWS_158: CloudWatch Logs encrypts data at rest with its AWS-managed key; a customer-managed key is an optional paid control.
}

resource "aws_iam_role" "instance" {
  name = "${var.name}-instance"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.instance.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "observability" {
  name = "${var.name}-observability"
  role = aws_iam_role.instance.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(
      var.enable_cloudwatch_logs ? [
        {
          Effect = "Allow"
          Action = ["logs:DescribeLogStreams"]
          Resource = [
            aws_cloudwatch_log_group.app.arn,
            aws_cloudwatch_log_group.bootstrap.arn,
            aws_cloudwatch_log_group.deployment.arn
          ]
        },
        {
          Effect = "Allow"
          Action = ["logs:CreateLogStream"]
          Resource = [
            "${aws_cloudwatch_log_group.app.arn}:log-stream:*",
            "${aws_cloudwatch_log_group.bootstrap.arn}:log-stream:*",
            "${aws_cloudwatch_log_group.deployment.arn}:log-stream:*"
          ]
        },
        {
          Effect = "Allow"
          Action = ["logs:PutLogEvents"]
          Resource = [
            "${aws_cloudwatch_log_group.app.arn}:log-stream:*",
            "${aws_cloudwatch_log_group.bootstrap.arn}:log-stream:*",
            "${aws_cloudwatch_log_group.deployment.arn}:log-stream:*"
          ] # CloudWatch Logs writes require stream ARNs; these wildcards are restricted to the three Terraform-managed groups.
        }
      ] : [],
      [
        {
          Effect   = "Allow"
          Action   = ["cloudwatch:PutMetricData"]
          Resource = "*" # PutMetricData does not support resource-level permissions; the namespace condition limits publishing.
          Condition = {
            StringEquals = {
              "cloudwatch:namespace" = var.metric_namespace
            }
          }
        }
      ],
      var.ecr_repository_arn == "" ? [] : [
        {
          Effect   = "Allow"
          Action   = ["ecr:GetAuthorizationToken"]
          Resource = "*" # ECR authorization tokens require Resource "*"; repository operations below remain repository-scoped.
        },
        {
          Effect = "Allow"
          Action = [
            "ecr:BatchCheckLayerAvailability",
            "ecr:GetDownloadUrlForLayer",
            "ecr:BatchGetImage"
          ]
          Resource = var.ecr_repository_arn
        }
      ]
      , var.ansible_artifact_bucket_arn == "" ? [] : [
        {
          Effect   = "Allow"
          Action   = ["s3:GetObject"]
          Resource = "${var.ansible_artifact_bucket_arn}/${var.ansible_artifact_prefix}/*"
        }
      ]
      , var.secret_arn == "" ? [] : [
        {
          Effect   = "Allow"
          Action   = ["secretsmanager:GetSecretValue"]
          Resource = var.secret_arn
        }
      ]
    )
  })
}


resource "aws_iam_instance_profile" "instance" {
  name = "${var.name}-instance"
  role = aws_iam_role.instance.name
  tags = var.tags
}
