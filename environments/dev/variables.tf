variable "aws_region" {
  description = "AWS-compatible region reported to Floci for the dev environment."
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

variable "project_name" {
  description = "Project name used for resource naming and tags."
  type        = string
  default     = "aws-iac-platform"
}

variable "environment" {
  description = "Deployment environment name."
  type        = string
  default     = "dev"
  validation {
    condition     = var.environment == "dev"
    error_message = "This root configuration is specifically for the dev environment."
  }
}

variable "ttl" {
  description = "Expiry date tag for dev resources in YYYY-MM-DD format."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}$", var.ttl)) && can(formatdate("YYYY-MM-DD", "${var.ttl}T00:00:00Z"))
    error_message = "ttl must be a valid date in YYYY-MM-DD format."
  }
}

variable "vpc_cidr" {
  description = "CIDR range for the dev VPC."
  type        = string
  default     = "10.20.0.0/16"
  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "single_nat_gateway" {
  description = "Use one NAT gateway in dev to reduce hourly costs."
  type        = bool
  default     = true
}

variable "flow_log_retention_days" {
  description = "CloudWatch retention period for VPC flow logs."
  type        = number
  default     = 30
}

variable "app_port" {
  description = "TCP port used by the application behind the ALB."
  type        = number
  default     = 8080
  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "ami_id" {
  description = "Floci AMI override. Leave empty in AWS to use the Amazon Linux 2023 SSM parameter."
  type        = string
  default     = ""
  validation {
    condition     = var.ami_id == "" || can(regex("^ami-[A-Za-z0-9]+$", var.ami_id))
    error_message = "ami_id must be empty or use the AMI ID format ami-... ."
  }
}

variable "floci_mode" {
  description = "Use the Floci-compatible in-container web server. Set false before deploying this environment to AWS."
  type        = bool
  default     = false
}
