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

variable "floci_suspended_processes" {
  description = "Temporary dev Floci ASG maintenance suspensions; empty leaves all processes enabled. Not supported in AWS mode or other environments."
  type        = set(string)
  default     = []
  nullable    = false
  validation {
    condition     = length(var.floci_suspended_processes) == 0 || (var.floci_mode && var.environment == "dev")
    error_message = "ASG maintenance suspensions require dev Floci mode; leave empty for AWS, staging and prod."
  }
  validation {
    condition = alltrue([for process in var.floci_suspended_processes : contains([
      "Launch", "Terminate", "AddToLoadBalancer", "AlarmNotification", "AZRebalance",
      "HealthCheck", "InstanceRefresh", "ReplaceUnhealthy", "ScheduledActions"
    ], process)])
    error_message = "floci_suspended_processes must contain only supported ASG process names (case-sensitive)."
  }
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

variable "floci_deploylab" {
  description = "Optional verified Floci-only DeployLab release generated by scripts/generate-floci-catalog.py; null preserves the existing bootstrap."
  type = object({
    ami_id        = string
    image_digest  = string
    source_commit = string
    version       = string
    build_time    = string
    architecture  = string
    image_id      = string
  })
  default = null
  validation {
    condition = var.floci_deploylab == null ? true : try(
      can(regex("^ghcr\\.io/swapnajxd/deploylab@sha256:[0-9a-f]{64}$", var.floci_deploylab.image_digest)) &&
      can(regex("^[0-9a-f]{40}$", var.floci_deploylab.source_commit)) &&
      can(regex("^sha256:[0-9a-f]{64}$", var.floci_deploylab.image_id)) &&
      var.floci_deploylab.version == "v0.0.0-sha.${var.floci_deploylab.source_commit}" &&
      var.floci_deploylab.architecture == "amd64" &&
      can(formatdate("YYYY-MM-DD", var.floci_deploylab.build_time)) &&
      can(regex("(Z|[+]00:00)$", var.floci_deploylab.build_time)) &&
      var.floci_deploylab.ami_id == "ami-${substr(sha256("${var.floci_deploylab.image_digest}|linux/amd64"), 0, 17)}",
    false)
    error_message = "Floci DeployLab requires a valid, deterministic linux/amd64 GHCR release with matching commit/version, UTC build time and image ID."
  }
  validation {
    condition = var.floci_deploylab == null ? true : (
      var.floci_mode && var.environment == "dev" && var.floci_guest_verified &&
      var.app_port == 8080 && contains(["/", "/healthz", "/readyz"], var.app_health_path) && startswith(var.instance_type, "t3.") &&
      var.ami_id == var.floci_deploylab.ami_id &&
      var.ecr_registry == "" && var.secret_parameter_name == "" &&
      var.ansible_artifact_bucket == "" && var.ansible_artifact_key == "" && var.ansible_artifact_sha256 == "" &&
      !var.enable_cloudwatch_logs && !var.enable_host_metrics &&
      var.release_source_commit == "" && var.app_image == "nginx:1.27.5-alpine"
    )
    error_message = "DeployLab guest requires dev Floci, confirmed unprivileged execution, matching AMI, t3/8080 and no AWS release/artifact/ECR/secrets/agent inputs."
  }
}

variable "floci_guest_verified" {
  description = "Operator attestation that Floci security-group enforcement is enabled and the isolated smoke test confirmed an unprivileged guest. Not remote verification by Terraform."
  type        = bool
  default     = false
}
