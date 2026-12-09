resource "aws_s3_bucket" "terraform_state" {
  bucket = var.state_bucket_name

  #checkov:skip=CKV2_AWS_62: No event consumer is required for Terraform state object changes.
  #checkov:skip=CKV_AWS_18: Server access logging needs a separate protected log bucket; state access remains scoped by IAM and TLS-only bucket policy.
  #checkov:skip=CKV2_AWS_61: Lifecycle expiry on versioned state could remove recovery points; retain versions for operator-managed recovery.
  #checkov:skip=CKV_AWS_144: Cross-region replication is a separate DR and cost decision; versioning is enabled for recovery.
  #checkov:skip=CKV_AWS_145: SSE-S3 meets the documented encryption requirement; a customer KMS key is not required and adds cost/Floci incompatibility.

  tags = {
    Project     = var.project_name
    Environment = "shared"
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket                  = aws_s3_bucket.terraform_state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "terraform_state_tls_only" {
  bucket = aws_s3_bucket.terraform_state.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"    # Required to deny all callers using insecure transport.
      Action    = "s3:*" # Required to enforce TLS for every S3 operation.
      Resource = [
        aws_s3_bucket.terraform_state.arn,
        "${aws_s3_bucket.terraform_state.arn}/*"
      ]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}

resource "aws_dynamodb_table" "terraform_locks" {
  name         = var.lock_table_name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "LockID"
  attribute {
    name = "LockID"
    type = "S"
  }
  server_side_encryption { enabled = true }

  #checkov:skip=CKV_AWS_119: Lock rows contain temporary lock metadata and use DynamoDB server-side encryption; a customer-managed key adds cost without protecting application data.
  #checkov:skip=CKV_AWS_28: Lock rows are temporary coordination data; versioned S3 state is the recovery source.

  tags = {
    Project     = var.project_name
    Environment = "shared"
    ManagedBy   = "terraform"
  }
}
