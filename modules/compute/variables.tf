variable "name" {
  description = "Name prefix for compute resources."
  type        = string
}

variable "project_name" {
  description = "Project tag value."
  type        = string
}

variable "environment" {
  description = "Environment tag value."
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type used by the Auto Scaling Group."
  type        = string
  default     = "t3.micro"
}

variable "ami_id" {
  description = "Optional AMI ID override for emulators or pinned images; leave empty to resolve the current Amazon Linux 2023 AMI from SSM in AWS."
  type        = string
  default     = ""
  validation {
    condition     = var.ami_id == "" || can(regex("^ami-[A-Za-z0-9]+$", var.ami_id))
    error_message = "ami_id must be empty or use the AMI ID format ami-... ."
  }
}

variable "instance_profile_name" {
  description = "IAM instance profile attached to the launch template."
  type        = string
}

variable "security_group_id" {
  description = "Application instance security group ID."
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnet IDs used by the Auto Scaling Group."
  type        = list(string)
  validation {
    condition     = length(var.private_subnet_ids) >= 2
    error_message = "Provide private subnets in at least two Availability Zones."
  }
}

variable "blue_target_group_arn" {
  description = "Blue ALB target group ARN attached to the Auto Scaling Group."
  type        = string
}

variable "min_size" {
  description = "Minimum number of instances in the Auto Scaling Group."
  type        = number
  default     = 1
  validation {
    condition     = var.min_size >= 0
    error_message = "min_size cannot be negative."
  }
}

variable "desired_capacity" {
  description = "Desired number of instances in the Auto Scaling Group."
  type        = number
  default     = 1
  validation {
    condition     = var.desired_capacity >= 0
    error_message = "desired_capacity cannot be negative."
  }
}

variable "max_size" {
  description = "Maximum number of instances in the Auto Scaling Group."
  type        = number
  default     = 2
  validation {
    condition     = var.max_size >= 1 && var.max_size >= var.desired_capacity && var.desired_capacity >= var.min_size
    error_message = "max_size must be at least one and satisfy min_size <= desired_capacity <= max_size."
  }
}

variable "health_check_grace_period" {
  description = "Seconds to wait for a newly launched instance to pass health checks."
  type        = number
  default     = 180
  validation {
    condition     = var.health_check_grace_period >= 0
    error_message = "health_check_grace_period cannot be negative."
  }
}

variable "min_healthy_percentage" {
  description = "Minimum healthy capacity percentage during instance refresh."
  type        = number
  default     = 90
  validation {
    condition     = var.min_healthy_percentage >= 0 && var.min_healthy_percentage <= 100
    error_message = "min_healthy_percentage must be between 0 and 100."
  }
}

variable "detailed_monitoring" {
  description = "Enable one-minute EC2 detailed monitoring."
  type        = bool
  default     = false
}

variable "root_volume_size" {
  description = "Encrypted gp3 root volume size in GiB."
  type        = number
  default     = 8
  validation {
    condition     = var.root_volume_size >= 8
    error_message = "root_volume_size must be at least 8 GiB."
  }
}

variable "app_image" {
  description = "Container image to run on the instance. Replace the demo image with a demo-web-app ECR tag when available."
  type        = string
  default     = "nginx:1.27.5-alpine"
  validation {
    condition     = can(regex("^[^@]+:[^/:@]+$", trimspace(var.app_image))) && !endswith(lower(trimspace(var.app_image)), ":latest")
    error_message = "app_image must include an explicit non-latest tag."
  }
}

variable "app_port" {
  description = "Host port exposed by the application container."
  type        = number
  default     = 8080
  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "container_port" {
  description = "Port on which the application listens inside its container."
  type        = number
  default     = 80
  validation {
    condition     = var.container_port >= 1 && var.container_port <= 65535
    error_message = "container_port must be between 1 and 65535."
  }
}

variable "floci_mode" {
  description = "Run the Floci dev web server directly in its EC2 container instead of starting Docker-in-Docker. Keep false for AWS."
  type        = bool
  default     = false
}

variable "tags" {
  description = "Required project, environment, and management tags, plus optional TTL for dev."
  type        = map(string)
  validation {
    condition     = alltrue([for key in ["Project", "Environment", "ManagedBy"] : contains(keys(var.tags), key)]) && var.tags["ManagedBy"] == "terraform"
    error_message = "tags must include Project, Environment, and ManagedBy = terraform."
  }
}
