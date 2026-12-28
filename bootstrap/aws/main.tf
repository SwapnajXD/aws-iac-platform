provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.expected_account_id]

  default_tags {
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
      TTL         = var.ttl
    }
  }
}

locals {
  prefix = "aws-iac-platform-demo-${var.expected_account_id}-${var.aws_region}"
  buckets = {
    state    = "${local.prefix}-state"
    artifact = "${local.prefix}-artifact"
    transfer = "${local.prefix}-transfer"
  }
}

resource "aws_s3_bucket" "demo" {
  for_each = local.buckets
  bucket   = each.value

  #checkov:skip=CKV2_AWS_62: The disposable buckets have no event consumers.
  #checkov:skip=CKV_AWS_18: The short-lived demonstration does not provision another access-log bucket.
  #checkov:skip=CKV2_AWS_61: State and release versions require operator-controlled retention; transfer objects have a separate lifecycle.
  #checkov:skip=CKV_AWS_144: Cross-region replication is outside the disposable demonstration scope.
  #checkov:skip=CKV_AWS_145: SSE-S3 meets the state encryption requirement; a separate KMS key is unnecessary for this local-operator demonstration.

  # Explicitly empty versioned buckets after auditing and backing up their contents.
  force_destroy = false
}

resource "aws_s3_bucket_ownership_controls" "demo" {
  for_each = aws_s3_bucket.demo
  bucket   = each.value.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_versioning" "demo" {
  for_each = aws_s3_bucket.demo
  bucket   = each.value.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "demo" {
  for_each = aws_s3_bucket.demo
  bucket   = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "demo" {
  for_each                = aws_s3_bucket.demo
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "tls_only" {
  for_each = aws_s3_bucket.demo
  bucket   = each.value.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"                                     # Required to deny insecure access by every principal.
      Action    = "s3:*"                                  # Required to enforce TLS across S3 operations.
      Resource  = [each.value.arn, "${each.value.arn}/*"] # Applies to every object in this bucket.
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}

resource "aws_s3_bucket_lifecycle_configuration" "transfer" {
  bucket     = aws_s3_bucket.demo["transfer"].id
  depends_on = [aws_s3_bucket_versioning.demo]
  rule {
    id     = "expire-ssm-transfer-data"
    status = "Enabled"
    filter {}
    expiration {
      days = 1
    }
    noncurrent_version_expiration {
      noncurrent_days = 1
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }
}

resource "aws_ecr_repository" "demo" {
  #checkov:skip=CKV_AWS_136: ECR AES256 encryption is sufficient for the disposable public-source application image.
  name                 = "aws-iac-platform-demo/deploylab"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "AES256"
  }
}
