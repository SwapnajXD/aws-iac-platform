locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
    TTL         = var.ttl
  }
}

module "vpc" {
  source                  = "../../modules/vpc"
  name                    = "${var.project_name}-${var.environment}"
  vpc_cidr                = var.vpc_cidr
  single_nat_gateway      = var.single_nat_gateway
  flow_log_retention_days = var.flow_log_retention_days
  tags                    = local.common_tags
}

module "security" {
  source   = "../../modules/security"
  name     = "${var.project_name}-${var.environment}"
  vpc_id   = module.vpc.vpc_id
  vpc_cidr = var.vpc_cidr
  app_port = var.app_port
  tags     = local.common_tags
}
