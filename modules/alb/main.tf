data "aws_caller_identity" "current" {}
data "aws_elb_service_account" "regional" {}

locals {
  access_log_bucket_name = "${lower(var.project_name)}-${lower(var.environment)}-alb-logs-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket" "access_logs" {
  bucket        = local.access_log_bucket_name
  force_destroy = var.force_destroy_logs
  tags          = merge(var.tags, { Name = "${var.name}-alb-access-logs" })

  #checkov:skip=CKV2_AWS_62: ALB log objects have no downstream S3 event consumer.
  #checkov:skip=CKV_AWS_18: This bucket is the access-log destination; logging it to another S3 bucket would create an unnecessary recursive audit path.
  #checkov:skip=CKV_AWS_21: ALB logs are write-once and expire after the configured retention; versioning would retain deleted/expired copies and add cost.
  #checkov:skip=CKV_AWS_144: Cross-region replication is an optional paid DR feature outside this deployment's scope.
  #checkov:skip=CKV_AWS_145: SSE-S3 provides at-rest encryption; customer-managed KMS keys are not required and add cost.
  #checkov:skip=CKV2_AWS_61: This bucket has a separate 90-day lifecycle configuration; Checkov does not associate that resource across the reference.
}

resource "aws_s3_bucket_server_side_encryption_configuration" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "access_logs" {
  bucket                  = aws_s3_bucket.access_logs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  rule {
    id     = "expire-alb-access-logs"
    status = "Enabled"
    filter {}
    expiration {
      days = var.access_log_expiration_days
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

resource "aws_s3_bucket_policy" "access_logs" {
  bucket = aws_s3_bucket.access_logs.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AllowRegionalELBLogDelivery"
        Effect    = "Allow"
        Principal = { AWS = data.aws_elb_service_account.regional.arn }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.access_logs.arn}/${var.access_log_prefix}/AWSLogs/${data.aws_caller_identity.current.account_id}/*"
        Condition = {
          StringEquals = {
            "s3:x-amz-acl" = "bucket-owner-full-control"
          }
        }
      },
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"    # Required to deny every request made without TLS.
        Action    = "s3:*" # Required to enforce TLS for every S3 operation.
        Resource  = [aws_s3_bucket.access_logs.arn, "${aws_s3_bucket.access_logs.arn}/*"]
        Condition = {
          Bool = { "aws:SecureTransport" = "false" }
        }
      }
    ]
  })
}

resource "aws_lb" "this" {
  name                       = substr("${var.project_name}-${var.environment}-alb", 0, 32)
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [var.security_group_id]
  subnets                    = var.public_subnet_ids
  drop_invalid_header_fields = true
  enable_deletion_protection = var.enable_deletion_protection
  tags                       = merge(var.tags, { Name = "${var.name}-alb" })

  #checkov:skip=CKV_AWS_150: Dev and staging intentionally keep deletion protection off for approved disposable cleanup; prod enables it.
  #checkov:skip=CKV2_AWS_28: AWS WAF is an optional paid service and is not part of the approved minimal deployment architecture.
  #checkov:skip=CKV2_AWS_20: With a certificate, the HTTP listener redirects to HTTPS; without one, HTTP is the documented temporary/demo behavior.

  access_logs {
    bucket  = aws_s3_bucket.access_logs.bucket
    prefix  = var.access_log_prefix
    enabled = true
  }
}

resource "aws_lb_target_group" "blue" {
  name        = substr("${var.project_name}-${var.environment}-blue", 0, 32)
  port        = var.app_port
  protocol    = "HTTP"
  target_type = "instance"
  vpc_id      = var.vpc_id
  #checkov:skip=CKV_AWS_378: TLS terminates at the public ALB; targets are private and accept traffic only from the ALB security group.
  health_check {
    enabled             = true
    path                = var.health_check_path
    protocol            = "HTTP"
    matcher             = "200-399"
    healthy_threshold   = var.healthy_threshold
    unhealthy_threshold = var.unhealthy_threshold
    interval            = var.health_check_interval
    timeout             = var.health_check_timeout
  }
  tags = merge(var.tags, { Name = "${var.name}-blue" })
}

resource "aws_lb_target_group" "green" {
  name        = substr("${var.project_name}-${var.environment}-green", 0, 32)
  port        = var.app_port
  protocol    = "HTTP"
  target_type = "instance"
  vpc_id      = var.vpc_id
  #checkov:skip=CKV_AWS_378: TLS terminates at the public ALB; targets are private and accept traffic only from the ALB security group.
  health_check {
    enabled             = true
    path                = var.health_check_path
    protocol            = "HTTP"
    matcher             = "200-399"
    healthy_threshold   = var.healthy_threshold
    unhealthy_threshold = var.unhealthy_threshold
    interval            = var.health_check_interval
    timeout             = var.health_check_timeout
  }
  tags = merge(var.tags, { Name = "${var.name}-green" })
}

resource "aws_lb_listener" "http_forward" {
  count             = var.certificate_arn == "" ? 1 : 0
  load_balancer_arn = aws_lb.this.arn
  port              = 80
  protocol          = "HTTP"
  #checkov:skip=CKV_AWS_2: HTTP forwarding is used only when no ACM certificate is configured; HTTPS and HTTP-to-HTTPS redirect are enabled when a certificate is supplied.
  #checkov:skip=CKV_AWS_103: This listener is HTTP-only when no certificate exists, so a TLS policy is inapplicable.
  default_action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.blue.arn
        weight = var.blue_weight
      }
      target_group {
        arn    = aws_lb_target_group.green.arn
        weight = var.green_weight
      }
    }
  }
}

resource "aws_lb_listener" "http_redirect" {
  count             = var.certificate_arn != "" ? 1 : 0
  load_balancer_arn = aws_lb.this.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

resource "aws_lb_listener" "https" {
  count             = var.certificate_arn != "" ? 1 : 0
  load_balancer_arn = aws_lb.this.arn
  port              = 443
  protocol          = "HTTPS"
  certificate_arn   = var.certificate_arn
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  default_action {
    type = "forward"
    forward {
      target_group {
        arn    = aws_lb_target_group.blue.arn
        weight = var.blue_weight
      }
      target_group {
        arn    = aws_lb_target_group.green.arn
        weight = var.green_weight
      }
    }
  }
}
