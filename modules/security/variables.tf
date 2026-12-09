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
