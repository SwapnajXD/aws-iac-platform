variable "name" {
  description = "Name prefix for the instance role and profile."
  type        = string
}

variable "app_log_group_name" {
  description = "Name of the application CloudWatch log group managed by this module."
  type        = string
}

variable "bootstrap_log_group_name" {
  description = "Name of the CloudWatch log group for EC2 user-data/bootstrap output."
  type        = string
}

variable "deployment_log_group_name" {
  description = "Name of the CloudWatch log group for sanitized Ansible deployment events."
  type        = string
}

variable "enable_cloudwatch_logs" {
  description = "Grant the instance role write access to the three Terraform-managed log groups."
  type        = bool
  default     = false
}

variable "log_retention_days" {
  description = "Retention period for the application log group."
  type        = number
  default     = 30
  validation {
    condition     = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.log_retention_days)
    error_message = "Use a supported CloudWatch log retention period."
  }
}

variable "metric_namespace" {
  description = "CloudWatch namespace where the instance role may publish metrics."
  type        = string
  default     = "AwsIacPlatform"
}

variable "ecr_repository_arn" {
  description = "Optional ECR repository ARN for image pull access; empty disables ECR permissions."
  type        = string
  default     = ""
  validation {
    condition     = var.ecr_repository_arn == "" || can(regex("^arn:[^:]+:ecr:[^:]+:[0-9]{12}:repository/.+$", var.ecr_repository_arn))
    error_message = "ecr_repository_arn must be empty or a valid ECR repository ARN."
  }
}

variable "ansible_artifact_bucket_arn" {
  description = "ARN of the separately managed private bootstrap artifact bucket."
  type        = string
  default     = ""
}

variable "ansible_artifact_prefix" {
  description = "Object prefix from which instances may download versioned bootstrap artifacts."
  type        = string
  default     = "releases"
}

variable "secret_arn" {
  description = "Optional runtime Secrets Manager secret ARN granted to the instance role."
  type        = string
  default     = ""
  validation {
    condition     = var.secret_arn == "" || can(regex("^arn:[^:]+:secretsmanager:[^:]+:[0-9]{12}:secret:.+$", var.secret_arn))
    error_message = "secret_arn must be empty or a Secrets Manager secret ARN."
  }
}

variable "tags" {
  description = "Tags to apply to IAM and log group resources."
  type        = map(string)
  validation {
    condition     = alltrue([for key in ["Project", "Environment", "ManagedBy"] : contains(keys(var.tags), key)]) && var.tags["ManagedBy"] == "terraform"
    error_message = "tags must include Project, Environment, and ManagedBy = terraform."
  }
}
