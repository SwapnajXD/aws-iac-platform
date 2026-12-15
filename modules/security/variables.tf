variable "name" {
  description = "Name prefix for security groups."
  type        = string
}

variable "vpc_id" {
  description = "ID of the VPC that will contain these security groups."
  type        = string
}

variable "vpc_cidr" {
  description = "VPC CIDR used to scope ALB egress to application targets."
  type        = string
  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "app_port" {
  description = "TCP port exposed by the application instances."
  type        = number
  default     = 8080
  validation {
    condition     = var.app_port >= 1 && var.app_port <= 65535
    error_message = "app_port must be between 1 and 65535."
  }
}

variable "allowed_client_cidrs" {
  description = "IPv4 CIDRs allowed to connect to the public ALB. Defaults to public internet access for the demo; restrict for private deployments."
  type        = list(string)
  default     = ["0.0.0.0/0"]
  validation {
    condition     = length(var.allowed_client_cidrs) > 0 && alltrue([for cidr in var.allowed_client_cidrs : can(cidrnetmask(cidr))])
    error_message = "allowed_client_cidrs must contain one or more valid IPv4 CIDRs."
  }
}

variable "enable_https" {
  description = "Allow inbound HTTPS only when the ALB has an HTTPS listener and configured certificate."
  type        = bool
  default     = false
}

variable "app_egress_cidrs" {
  description = "IPv4 CIDRs for application instance egress. The default preserves existing all-destination egress through the selected private route strategy."
  type        = list(string)
  default     = ["0.0.0.0/0"]
  validation {
    condition     = length(var.app_egress_cidrs) > 0 && alltrue([for cidr in var.app_egress_cidrs : can(cidrnetmask(cidr))])
    error_message = "app_egress_cidrs must contain one or more valid IPv4 CIDRs."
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

variable "floci_deploylab_enabled" {
  description = "Enable the private Floci-process ingress adapter only for dev Floci DeployLab; callers must derive this from the explicit deployment target and release selection."
  type        = bool
  default     = false
  nullable    = false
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
    condition = var.floci_deploylab_enabled ? try(
      var.floci_alb_source_cidr != "" && var.app_port == 8080 && var.tags["Environment"] == "dev",
    false) : var.floci_alb_source_cidr == ""
    error_message = "Floci proxy ingress requires an enabled dev DeployLab adapter on 8080 with a /32 source; disabled adapters must leave the source empty."
  }
}
