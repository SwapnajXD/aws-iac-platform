variable "aws_region" {
  description = "AWS-compatible region reported to Floci for the state resources and IAM configuration."
  type        = string
  default     = "ap-south-1"
}

variable "floci_endpoint" {
  description = "Hermes Floci AWS-compatible API endpoint reachable from Artemis."
  type        = string
  default     = "http://hermes:4566"
  validation {
    condition     = can(regex("^https?://[^/:]+:4566$", var.floci_endpoint))
    error_message = "floci_endpoint must be a reachable Floci host using port 4566."
  }
}

variable "state_bucket_name" {
  description = "Globally unique name for the Terraform state bucket."
  type        = string
  validation {
    condition     = length(var.state_bucket_name) >= 3 && length(var.state_bucket_name) <= 63
    error_message = "The S3 bucket name must be between 3 and 63 characters."
  }
}

variable "lock_table_name" {
  description = "Name for the DynamoDB Terraform state lock table."
  type        = string
  default     = "aws-iac-platform-terraform-locks"
}

variable "github_owner" {
  description = "GitHub organization or user that owns this repository."
  type        = string
}

variable "github_repo" {
  description = "Name of this GitHub repository."
  type        = string
}

variable "project_name" {
  description = "Project tag applied to bootstrap resources."
  type        = string
  default     = "aws-iac-platform"
}
