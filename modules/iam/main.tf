resource "aws_cloudwatch_log_group" "app" {
  name              = var.app_log_group_name
  retention_in_days = var.log_retention_days
  tags              = var.tags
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
      [
        {
          Effect   = "Allow"
          Action   = ["logs:CreateLogStream", "logs:DescribeLogStreams"]
          Resource = aws_cloudwatch_log_group.app.arn
        },
        {
          Effect   = "Allow"
          Action   = ["logs:PutLogEvents"]
          Resource = "${aws_cloudwatch_log_group.app.arn}:log-stream:*" # PutLogEvents requires a log stream ARN and this wildcard is restricted to streams in the app log group.
        },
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
