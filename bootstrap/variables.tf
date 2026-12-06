variable "aws_region" {
  description = "AWS region for the state resources and GitHub OIDC provider."
  type        = string
  default     = "ap-south-1"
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
