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

variable "aws_region" {
  description = "AWS region used for ECR authentication in real AWS mode."
  type        = string
}

variable "ansible_artifact_bucket" {
  description = "Pre-created private S3 bucket containing the immutable Ansible release artifact; required in AWS mode."
  type        = string
  default     = ""
}

variable "ansible_artifact_key" {
  description = "Versioned object key for the Ansible bootstrap artifact."
  type        = string
  default     = ""
  validation {
    condition     = var.ansible_artifact_key == "" || can(regex("^releases/ansible/v[0-9]+([.-][A-Za-z0-9]+)*/ansible\\.tar\\.gz$", var.ansible_artifact_key))
    error_message = "ansible_artifact_key must be empty or a versioned key releases/ansible/vN/ansible.tar.gz."
  }
}

variable "ansible_artifact_sha256" {
  description = "Expected SHA-256 checksum of the Ansible artifact, used to verify it before execution."
  type        = string
  default     = ""
  validation {
    condition     = var.ansible_artifact_sha256 == "" || can(regex("^[a-fA-F0-9]{64}$", var.ansible_artifact_sha256))
    error_message = "AWS mode requires ansible_artifact_sha256 to be a 64-character hexadecimal digest."
  }
}

variable "secret_parameter_name" {
  description = "Optional Secrets Manager or SSM parameter identifier fetched at runtime by Ansible; never a secret value."
  type        = string
  default     = ""
}

variable "app_health_path" {
  description = "HTTP path used by the Ansible application role for local readiness verification."
  type        = string
  default     = "/"
}

variable "metric_namespace" {
  description = "CloudWatch namespace used for bootstrap failure metrics."
  type        = string
  default     = "AwsIacPlatform"
}

variable "enable_cloudwatch_logs" {
  description = "Ship container stdout/stderr and bootstrap/deployment logs to Terraform-managed CloudWatch log groups."
  type        = bool
  default     = false
}

variable "enable_host_metrics" {
  description = "Enable CloudWatch Agent memory and root filesystem custom metrics."
  type        = bool
  default     = false
}

variable "app_log_group_name" {
  description = "Terraform-managed CloudWatch application log group name."
  type        = string
  default     = ""
}

variable "bootstrap_log_group_name" {
  description = "Terraform-managed CloudWatch bootstrap log group name."
  type        = string
  default     = ""
}

variable "deployment_log_group_name" {
  description = "Terraform-managed CloudWatch deployment log group name."
  type        = string
  default     = ""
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
    condition     = var.min_size >= 0 && floor(var.min_size) == var.min_size && var.desired_capacity >= var.min_size && floor(var.desired_capacity) == var.desired_capacity && var.max_size >= 1 && floor(var.max_size) == var.max_size && var.max_size >= var.desired_capacity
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
    condition     = (can(regex("^[^@]+:[^/:@]+$", trimspace(var.app_image))) && !endswith(lower(trimspace(var.app_image)), ":latest")) || (can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com/.+@sha256:[a-f0-9]{64}$", trimspace(var.app_image))) && var.ecr_registry != "" && startswith(var.app_image, "${var.ecr_registry}/"))
    error_message = "app_image must include an explicit non-latest tag or immutable ECR sha256 digest."
  }
}

variable "ecr_registry" {
  description = "Optional private ECR registry hostname. Empty preserves unauthenticated public registry pulls."
  type        = string
  default     = ""
  validation {
    condition     = var.ecr_registry == "" || can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com$", var.ecr_registry))
    error_message = "ecr_registry must be empty or an ECR registry hostname."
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

variable "release_source_commit" {
  description = "Application source commit associated with the immutable release manifest."
  type        = string
  default     = ""
  validation {
    condition     = var.release_source_commit == "" || can(regex("^[0-9a-f]{40}$", var.release_source_commit))
    error_message = "release_source_commit must be empty or a 40-character lowercase commit SHA."
  }
}

variable "app_environment" {
  description = "Non-secret DeployLab runtime settings shared by instance bootstrap and controller deployment."
  type        = map(string)
  default     = {}
}
