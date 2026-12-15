variable "aws_region" {
  description = "AWS-compatible region reported to Floci for the dev environment."
  type        = string
  default     = "ap-south-1"
}

variable "target" {
  description = "Explicit API target: floci for local development, or aws for the final deployment target."
  type        = string
  default     = "floci"
  validation {
    condition     = contains(["floci", "aws"], var.target)
    error_message = "target must be either floci or aws."
  }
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



variable "availability_zones" {
  description = "Optional explicit AZ selection; empty selects two available zones."
  type        = list(string)
  default     = []
}

variable "public_subnet_cidrs" {
  description = "Public subnet CIDRs, one per selected AZ."
  type        = list(string)
  default     = ["10.20.0.0/24", "10.20.1.0/24"]
}

variable "private_subnet_cidrs" {
  description = "Private subnet CIDRs, one per selected AZ."
  type        = list(string)
  default     = ["10.20.10.0/24", "10.20.11.0/24"]
}

variable "nat_strategy" {
  description = "Private subnet egress: none, one shared NAT, or one NAT per selected AZ."
  type        = string
  default     = "single"
  validation {
    condition     = contains(["none", "single", "per_az"], var.nat_strategy)
    error_message = "nat_strategy must be none, single, or per_az."
  }
}

variable "enable_flow_logs" {
  description = "Create VPC Flow Logs; AWS ingestion and storage incur charges."
  type        = bool
  default     = true
}

variable "allowed_client_cidrs" {
  description = "IPv4 CIDRs allowed to reach the public ALB."
  type        = list(string)
  default     = ["0.0.0.0/0"]
  validation {
    condition     = length(var.allowed_client_cidrs) > 0 && alltrue([for cidr in var.allowed_client_cidrs : can(cidrnetmask(cidr))])
    error_message = "allowed_client_cidrs must contain valid IPv4 CIDRs."
  }
}

variable "certificate_arn" {
  description = "Optional ACM certificate ARN. HTTPS ingress/listener are enabled only when set."
  type        = string
  default     = ""
}

variable "app_egress_cidrs" {
  description = "IPv4 destinations application instances may reach; default preserves existing external dependency access."
  type        = list(string)
  default     = ["0.0.0.0/0"]
  validation {
    condition     = length(var.app_egress_cidrs) > 0 && alltrue([for cidr in var.app_egress_cidrs : can(cidrnetmask(cidr))])
    error_message = "app_egress_cidrs must contain valid IPv4 CIDRs."
  }
}

variable "flow_log_retention_days" {
  description = "CloudWatch retention period for VPC flow logs."
  type        = number
  default     = 7
}

variable "log_retention_days" {
  description = "Retention days for application, bootstrap, and deployment CloudWatch log groups."
  type        = number
  default     = 7
  validation {
    condition     = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.log_retention_days)
    error_message = "Use a supported CloudWatch retention period."
  }
}

variable "enable_cloudwatch_logs" {
  description = "Ship application stdout/stderr and bootstrap/deployment logs to CloudWatch Logs; ingestion and storage are billable in AWS."
  type        = bool
  default     = false
}

variable "enable_host_metrics" {
  description = "Enable CloudWatch Agent memory and root-disk custom metrics; custom metrics are billable in AWS."
  type        = bool
  default     = false
}

variable "detailed_monitoring" {
  description = "Enable one-minute EC2 detailed monitoring; this is a billable AWS feature."
  type        = bool
  default     = false
}

variable "metric_namespace" {
  description = "Namespace for bootstrap and CloudWatch Agent metrics; dimensions are limited to instance and ASG identity."
  type        = string
  default     = "AwsIacPlatform"
}

variable "enable_alarms" {
  description = "Create CloudWatch alarms for compute, ASG, ALB latency, target health, and HTTP 5xx."
  type        = bool
  default     = false
}

variable "enable_dashboard" {
  description = "Create the optional native CloudWatch operations dashboard."
  type        = bool
  default     = false
}

variable "enable_alarm_notifications" {
  description = "Create an SNS topic and email subscriptions for alarms."
  type        = bool
  default     = false
}

variable "alarm_notification_emails" {
  description = "SNS email recipients for alarm notifications; each recipient must confirm the subscription."
  type        = list(string)
  default     = []
}

variable "alarm_period_seconds" {
  description = "CloudWatch alarm period in seconds; five-minute periods are the lower-cost default."
  type        = number
  default     = 300
}

variable "alarm_evaluation_periods" {
  description = "Consecutive alarm periods required before a state change."
  type        = number
  default     = 2
}

variable "cpu_threshold_percent" {
  description = "Average EC2 CPU alarm threshold percentage."
  type        = number
  default     = 80
}

variable "target_latency_threshold_seconds" {
  description = "Blue target group p95 response-time alarm threshold in seconds."
  type        = number
  default     = 2
}

variable "unhealthy_target_threshold" {
  description = "Unhealthy target count that triggers an alarm."
  type        = number
  default     = 1
}

variable "http_5xx_threshold_count" {
  description = "HTTP 5xx response count threshold per alarm period."
  type        = number
  default     = 5
}

variable "enable_budget" {
  description = "Create an AWS Budgets monthly cost alert. Alerts do not enforce spending limits."
  type        = bool
  default     = false
}

variable "monthly_budget_amount" {
  description = "Monthly environment cost alert threshold in USD."
  type        = number
  default     = 100
}

variable "budget_threshold_percentages" {
  description = "Actual monthly spend percentages that trigger budget alerts."
  type        = list(number)
  default     = [80, 100]
}

variable "budget_email_addresses" {
  description = "Email recipients for optional AWS Budget alerts."
  type        = list(string)
  default     = []
}

variable "instance_type" {
  description = "EC2 instance type for the dev Auto Scaling Group."
  type        = string
  default     = "t3.micro"
}

variable "min_size" {
  description = "Minimum EC2 capacity for the dev Auto Scaling Group."
  type        = number
  default     = 1
}

variable "desired_capacity" {
  description = "Desired EC2 capacity for the dev Auto Scaling Group."
  type        = number
  default     = 1
}

variable "max_size" {
  description = "Maximum EC2 capacity for the dev Auto Scaling Group."
  type        = number
  default     = 2
  validation {
    condition     = var.min_size >= 0 && floor(var.min_size) == var.min_size && var.min_size <= var.desired_capacity && floor(var.desired_capacity) == var.desired_capacity && var.desired_capacity <= var.max_size && floor(var.max_size) == var.max_size
    error_message = "ASG capacity must be whole numbers satisfying 0 <= min_size <= desired_capacity <= max_size."
  }
}

variable "app_image" {
  description = "Immutable DeployLab ECR digest for AWS; explicit non-latest image tag for Floci."
  type        = string
  default     = "nginx:1.27.5-alpine"
  validation {
    condition     = (var.target != "aws" || can(regex("@sha256:[a-f0-9]{64}$", var.app_image))) && ((can(regex("^[^@]+:[^/:@]+$", trimspace(var.app_image))) && !endswith(lower(trimspace(var.app_image)), ":latest") && (var.ecr_registry == "" || startswith(var.app_image, "${var.ecr_registry}/"))) || (can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com/.+@sha256:[a-f0-9]{64}$", trimspace(var.app_image))) && var.ecr_registry != "" && var.ecr_repository_arn != "" && startswith(var.app_image, "${var.ecr_registry}/")))
    error_message = "app_image must use an immutable ECR digest for AWS (Floci may use an explicit non-latest tag) and match configured ECR scope."
  }
}

variable "ecr_registry" {
  description = "Optional private ECR registry hostname; empty preserves public registry pulls."
  type        = string
  default     = ""
  validation {
    condition     = var.ecr_registry == "" || can(regex("^[0-9]{12}\\.dkr\\.ecr\\.[a-z0-9-]+\\.amazonaws\\.com$", var.ecr_registry))
    error_message = "ecr_registry must be empty or an ECR registry hostname."
  }
}

variable "ecr_repository_arn" {
  description = "Optional ECR repository ARN corresponding to ecr_registry, used to scope instance image-pull permissions."
  type        = string
  default     = ""
  validation {
    condition     = (var.ecr_registry == "") == (var.ecr_repository_arn == "") && (var.ecr_repository_arn == "" || can(regex("^arn:[^:]+:ecr:[^:]+:[0-9]{12}:repository/.+$", var.ecr_repository_arn)))
    error_message = "Configure both ecr_registry and a valid ecr_repository_arn, or leave both empty."
  }
}

variable "health_check_path" {
  description = "ALB target health endpoint path."
  type        = string
  default     = "/"
  validation {
    condition     = startswith(var.health_check_path, "/")
    error_message = "health_check_path must start with '/'."
  }
}

variable "healthy_threshold" {
  description = "Successful ALB checks required to mark a target healthy."
  type        = number
  default     = 2
  validation {
    condition     = var.healthy_threshold >= 2 && var.healthy_threshold <= 10 && floor(var.healthy_threshold) == var.healthy_threshold
    error_message = "healthy_threshold must be an integer from 2 through 10."
  }
}

variable "unhealthy_threshold" {
  description = "Failed ALB checks required to mark a target unhealthy."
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
  description = "Seconds to wait for an ALB health check response."
  type        = number
  default     = 5
  validation {
    condition     = var.health_check_timeout >= 2 && var.health_check_timeout <= 120 && floor(var.health_check_timeout) == var.health_check_timeout && var.health_check_timeout < var.health_check_interval
    error_message = "health_check_timeout must be an integer from 2 through 120 seconds and less than the interval."
  }
}

variable "health_check_grace_period" {
  description = "Seconds the ASG waits before acting on EC2 health status after launch."
  type        = number
  default     = 180
  validation {
    condition     = var.health_check_grace_period >= 0 && floor(var.health_check_grace_period) == var.health_check_grace_period
    error_message = "health_check_grace_period must be a non-negative integer."
  }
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
  description = "Use the Floci-compatible in-container web server. This must be false for real AWS."
  type        = bool
  default     = false
  validation {
    condition     = !var.floci_mode || var.target == "floci"
    error_message = "floci_mode can only be enabled when target is floci."
  }
}

variable "floci_suspended_processes" {
  description = "Temporary dev Floci ASG maintenance suspensions. Empty preserves normal operation; retain the live set while updating a paused deployment."
  type        = set(string)
  default     = []
  nullable    = false
  validation {
    condition     = length(var.floci_suspended_processes) == 0 || (var.target == "floci" && var.floci_mode && var.environment == "dev")
    error_message = "ASG maintenance suspensions are supported only for dev with target=floci and floci_mode=true; leave empty for AWS."
  }
  validation {
    condition = alltrue([for process in var.floci_suspended_processes : contains([
      "Launch", "Terminate", "AddToLoadBalancer", "AlarmNotification", "AZRebalance",
      "HealthCheck", "InstanceRefresh", "ReplaceUnhealthy", "ScheduledActions"
    ], process)])
    error_message = "floci_suspended_processes must contain only supported ASG process names (case-sensitive)."
  }
}

variable "ansible_artifact_bucket" {
  description = "Pre-created private S3 bucket for immutable Ansible bootstrap artifacts; required for AWS mode."
  type        = string
  default     = ""
  validation {
    condition     = var.target == "floci" || var.ansible_artifact_bucket != ""
    error_message = "AWS target requires ansible_artifact_bucket."
  }
}

variable "ansible_artifact_key" {
  description = "Versioned Ansible artifact object key used by new ASG instances."
  type        = string
  default     = ""
  validation {
    condition     = var.target == "floci" || can(regex("^releases/ansible/v[0-9]+([.-][A-Za-z0-9]+)*/ansible\\.tar\\.gz$", var.ansible_artifact_key))
    error_message = "AWS target requires a versioned key releases/ansible/vN/ansible.tar.gz."
  }
}

variable "ansible_artifact_sha256" {
  description = "SHA-256 digest of the selected immutable Ansible artifact."
  type        = string
  default     = ""
  validation {
    condition     = var.target == "floci" || can(regex("^[a-fA-F0-9]{64}$", var.ansible_artifact_sha256))
    error_message = "AWS target requires a 64-character artifact SHA-256."
  }
}

variable "secret_arn" {
  description = "Optional Secrets Manager secret ARN retrieved only at runtime; never put secret values in Terraform inputs."
  type        = string
  default     = ""
  validation {
    condition     = var.secret_arn == "" || can(regex("^arn:[^:]+:secretsmanager:[^:]+:[0-9]{12}:secret:.+$", var.secret_arn))
    error_message = "secret_arn must be empty or a Secrets Manager secret ARN."
  }
}

variable "release_source_commit" {
  description = "Application source commit from the selected immutable release manifest."
  type        = string
  default     = ""
  validation {
    condition     = (var.target != "aws" && var.release_source_commit == "") || can(regex("^[0-9a-f]{40}$", var.release_source_commit))
    error_message = "release_source_commit must be a 40-character lowercase commit SHA for AWS; Floci may leave it empty."
  }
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
      var.target == "floci" && var.floci_mode && var.environment == "dev" &&
      var.floci_unprivileged_guests_confirmed && var.app_port == 8080 && contains(["/", "/healthz", "/readyz"], var.health_check_path) &&
      var.ecr_registry == "" && var.ecr_repository_arn == "" && var.secret_arn == "" &&
      var.ansible_artifact_bucket == "" && var.ansible_artifact_key == "" && var.ansible_artifact_sha256 == "" &&
      !var.enable_cloudwatch_logs && !var.enable_host_metrics && !var.enable_alarms && !var.enable_dashboard &&
      !var.enable_alarm_notifications && !var.enable_budget &&
      var.release_source_commit == "" && var.app_image == "nginx:1.27.5-alpine" &&
      contains(["", "ami-0abcdef1234567891", var.floci_deploylab.ami_id], var.ami_id)
    )
    error_message = "Floci DeployLab is dev-only; confirm the unprivileged runtime and remove conflicting AWS/image/artifact/secret/monitoring/AMI inputs."
  }
}

variable "floci_unprivileged_guests_confirmed" {
  description = "Operator attestation that Floci security-group enforcement is enabled and the isolated smoke test confirmed an unprivileged guest. Not remote verification by Terraform."
  type        = bool
  default     = false
}

variable "floci_alb_source_cidr" {
  description = "Persistent Floci control-plane helper-network address as one canonical RFC1918 IPv4 /32; empty when the DeployLab adapter is disabled. Select after network inventory."
  type        = string
  default     = ""
  nullable    = false
  validation {
    condition = var.floci_alb_source_cidr == "" ? true : try(
      cidrnetmask(var.floci_alb_source_cidr) == "255.255.255.255" &&
      var.floci_alb_source_cidr == "${cidrhost(var.floci_alb_source_cidr, 0)}/32" &&
      (
        startswith(cidrhost(var.floci_alb_source_cidr, 0), "10.") ||
        startswith(cidrhost(var.floci_alb_source_cidr, 0), "192.168.") ||
        (split(".", cidrhost(var.floci_alb_source_cidr, 0))[0] == "172" &&
          tonumber(split(".", cidrhost(var.floci_alb_source_cidr, 0))[1]) >= 16 &&
        tonumber(split(".", cidrhost(var.floci_alb_source_cidr, 0))[1]) <= 31)
      ),
    false)
    error_message = "floci_alb_source_cidr must be empty or one canonical private RFC1918 IPv4 /32; public, subnet, IPv6, list and malformed values are rejected."
  }
  validation {
    condition = var.target == "floci" && var.floci_mode && var.floci_deploylab != null ? (
      var.floci_alb_source_cidr != ""
    ) : var.floci_alb_source_cidr == ""
    error_message = "Select a helper-network /32 for Floci DeployLab only; AWS and the Nginx fallback must leave it empty."
  }
}
