variable "name" {
  description = "Name prefix for network resources."
  type        = string
}

variable "vpc_cidr" {
  description = "IPv4 CIDR range for the VPC."
  type        = string
  default     = "10.20.0.0/16"
  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR."
  }
}

variable "availability_zones" {
  description = "Availability zones for subnet placement. Empty selects the first two available zones; explicit selections must include at least two zones."
  type        = list(string)
  default     = []
  validation {
    condition     = length(var.availability_zones) == length(distinct(var.availability_zones)) && (length(var.availability_zones) == 0 || length(var.availability_zones) >= 2)
    error_message = "availability_zones must be empty for automatic selection or contain at least two unique zones."
  }
}

variable "public_subnet_cidrs" {
  description = "Public subnet CIDRs, ordered one-for-one with selected AZs."
  type        = list(string)
  default     = ["10.20.0.0/24", "10.20.1.0/24"]
  validation {
    condition     = length(var.public_subnet_cidrs) >= 2 && alltrue([for cidr in var.public_subnet_cidrs : can(cidrnetmask(cidr))])
    error_message = "Provide at least two valid IPv4 public subnet CIDRs."
  }
}

variable "private_subnet_cidrs" {
  description = "Private subnet CIDRs, ordered one-for-one with selected AZs."
  type        = list(string)
  default     = ["10.20.10.0/24", "10.20.11.0/24"]
  validation {
    condition     = length(var.private_subnet_cidrs) >= 2 && length(var.private_subnet_cidrs) == length(var.public_subnet_cidrs) && alltrue([for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr))])
    error_message = "Provide a valid private subnet CIDR for each public subnet."
  }
}

variable "nat_strategy" {
  description = "Private subnet egress strategy: none, one shared NAT gateway, or one NAT gateway per selected AZ."
  type        = string
  default     = "single"
  validation {
    condition     = contains(["none", "single", "per_az"], var.nat_strategy)
    error_message = "nat_strategy must be none, single, or per_az."
  }
}

variable "enable_flow_logs" {
  description = "Create VPC flow logs and their CloudWatch/IAM resources. Flow logs incur ingestion and storage costs in AWS."
  type        = bool
  default     = true
}

variable "floci_mode" {
  description = "Use Floci-compatible Flow Log settings. Real AWS must retain the delivery IAM role."
  type        = bool
  default     = false
}

variable "manage_default_security_group" {
  description = "Remove all ingress and egress rules from the VPC default security group. Enable for real AWS; disable for Floci compatibility."
  type        = bool
  default     = false
}

variable "flow_log_retention_days" {
  description = "CloudWatch retention period in days for VPC flow logs."
  type        = number
  default     = 30
  validation {
    condition     = contains([1, 3, 5, 7, 14, 30, 60, 90, 120, 150, 180, 365, 400, 545, 731, 1827, 3653], var.flow_log_retention_days)
    error_message = "Use a supported CloudWatch log retention period."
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

locals {
  valid_subnet_cidrs = [for cidr in concat(var.public_subnet_cidrs, var.private_subnet_cidrs) : cidr if can(cidrnetmask(cidr))]
  cidr_ranges = {
    for cidr in distinct(concat([var.vpc_cidr], local.valid_subnet_cidrs)) : cidr => {
      start = sum([for index, octet in split(".", cidrhost(cidr, 0)) : tonumber(octet) * pow(256, 3 - index)])
      size  = pow(2, 32 - tonumber(split("/", cidr)[1]))
    } if can(cidrnetmask(cidr))
  }
  vpc_cidr_range = try(local.cidr_ranges[var.vpc_cidr], { start = -1, size = 0 })
  has_subnet_overlap = anytrue(flatten([
    for index, left in local.valid_subnet_cidrs : [
      for other_index, right in local.valid_subnet_cidrs : index < other_index && local.cidr_ranges[left].start < local.cidr_ranges[right].start + local.cidr_ranges[right].size && local.cidr_ranges[right].start < local.cidr_ranges[left].start + local.cidr_ranges[left].size
    ]
  ]))
}
