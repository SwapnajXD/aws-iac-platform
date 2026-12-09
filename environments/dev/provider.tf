provider "aws" {
  region = var.aws_region
  dynamic "endpoints" {
    for_each = var.target == "floci" ? [1] : []
    content {
      autoscaling = var.floci_endpoint
      cloudwatch  = var.floci_endpoint
      dynamodb    = var.floci_endpoint
      ec2         = var.floci_endpoint
      elbv2       = var.floci_endpoint
      iam         = var.floci_endpoint
      logs        = var.floci_endpoint
      s3          = var.floci_endpoint
      ssm         = var.floci_endpoint
      sts         = var.floci_endpoint
    }
  }

  access_key                  = var.target == "floci" ? "test" : null
  secret_key                  = var.target == "floci" ? "test" : null
  skip_credentials_validation = var.target == "floci"
  skip_metadata_api_check     = var.target == "floci"
  skip_requesting_account_id  = var.target == "floci"
  s3_use_path_style           = var.target == "floci"

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
      TTL         = var.ttl
    }
  }
}
