variable "name" {
  description = "Name prefix for load balancer resources."
  type        = string
}

variable "project_name" {
  description = "Project name used in resource names."
  type        = string
}

variable "environment" {
  description = "Environment name used in resource names."
  type        = string
}

variable "vpc_id" {
  description = "VPC ID for the target groups."
  type        = string
}

variable "public_subnet_ids" {
  description = "At least two public subnet IDs for the internet-facing ALB."
  type        = list(string)
  validation {
    condition     = length(var.public_subnet_ids) >= 2
    error_message = "Provide at least two public subnets across availability zones."
  }
}

variable "security_group_id" {
  description = "Security group ID that permits public ALB ingress."
  type        = string
}

variable "app_port" {
  description = "Application target port."
  type        = number
  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "health_check_path" {
  description = "HTTP path checked on each target group."
  type        = string
  default     = "/"
  validation {
    condition     = startswith(var.health_check_path, "/")
    error_message = "health_check_path must start with '/'."
  }
}

variable "healthy_threshold" {
  description = "Consecutive successful health checks required to mark a target healthy."
  type        = number
  default     = 2
  validation {
    condition     = var.healthy_threshold >= 2 && var.healthy_threshold <= 10 && floor(var.healthy_threshold) == var.healthy_threshold
    error_message = "healthy_threshold must be an integer from 2 through 10."
  }
}

variable "unhealthy_threshold" {
  description = "Consecutive failed health checks required to mark a target unhealthy."
  type        = number
  default     = 3
  validation {
    condition     = var.unhealthy_threshold >= 2 && var.unhealthy_threshold <= 10 && floor(var.unhealthy_threshold) == var.unhealthy_threshold
    error_message = "unhealthy_threshold must be an integer from 2 through 10."
  }
}

variable "health_check_interval" {
  description = "Seconds between ALB target health checks."
  type        = number
  default     = 30
  validation {
    condition     = var.health_check_interval >= 5 && var.health_check_interval <= 300 && floor(var.health_check_interval) == var.health_check_interval
    error_message = "health_check_interval must be an integer from 5 through 300 seconds."
  }
}

variable "health_check_timeout" {
  description = "Seconds to wait for a target health check response."
  type        = number
  default     = 5
  validation {
    condition     = var.health_check_timeout >= 2 && var.health_check_timeout <= 120 && floor(var.health_check_timeout) == var.health_check_timeout && var.health_check_timeout < var.health_check_interval
    error_message = "health_check_timeout must be an integer from 2 through 120 seconds and less than the interval."
  }
}

variable "certificate_arn" {
  description = "Optional ACM certificate ARN; when set, HTTP redirects to HTTPS."
  type        = string
  default     = ""
}

variable "blue_weight" {
  description = "Traffic weight for the blue target group."
  type        = number
  default     = 100
  validation {
    condition     = var.blue_weight >= 0 && var.blue_weight <= 100 && floor(var.blue_weight) == var.blue_weight
    error_message = "blue_weight must be a whole number between 0 and 100."
  }
}

variable "green_weight" {
  description = "Traffic weight for the green target group."
  type        = number
  default     = 0
  validation {
    condition     = var.green_weight >= 0 && var.green_weight <= 100 && floor(var.green_weight) == var.green_weight && var.blue_weight + var.green_weight == 100
    error_message = "green_weight must be a whole number between 0 and 100, and blue_weight plus green_weight must equal 100."
  }
}

variable "access_log_prefix" {
  description = "S3 prefix used for ALB access logs."
  type        = string
  default     = "alb"
}

variable "access_log_expiration_days" {
  description = "Number of days before ALB access logs expire."
  type        = number
  default     = 90
  validation {
    condition     = var.access_log_expiration_days >= 1
    error_message = "access_log_expiration_days must be at least one day."
  }
}

variable "force_destroy_logs" {
  description = "Allow Terraform to delete the access-log bucket when it contains objects. Keep false outside disposable environments."
  type        = bool
  default     = false
}

variable "enable_deletion_protection" {
  description = "Prevent accidental deletion of the application load balancer."
  type        = bool
  default     = true
}

variable "tags" {
  description = "Required project, environment, and management tags, plus optional TTL for dev."
  type        = map(string)
  validation {
    condition     = alltrue([for key in ["Project", "Environment", "ManagedBy"] : contains(keys(var.tags), key)]) && var.tags["ManagedBy"] == "terraform"
    error_message = "tags must include Project, Environment, and ManagedBy = terraform."
  }
}
