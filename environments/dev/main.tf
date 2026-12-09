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
  availability_zones      = var.availability_zones
  public_subnet_cidrs     = var.public_subnet_cidrs
  private_subnet_cidrs    = var.private_subnet_cidrs
  nat_strategy            = var.nat_strategy
  enable_flow_logs        = var.enable_flow_logs
  flow_log_retention_days = var.flow_log_retention_days
  tags                    = local.common_tags
}

module "security" {
  source               = "../../modules/security"
  name                 = "${var.project_name}-${var.environment}"
  vpc_id               = module.vpc.vpc_id
  vpc_cidr             = var.vpc_cidr
  app_port             = var.app_port
  allowed_client_cidrs = var.allowed_client_cidrs
  enable_https         = var.certificate_arn != ""
  app_egress_cidrs     = var.app_egress_cidrs
  tags                 = local.common_tags
}

module "iam" {
  source                      = "../../modules/iam"
  name                        = "${var.project_name}-${var.environment}"
  app_log_group_name          = "/aws/ec2/${var.project_name}/${var.environment}/app"
  ecr_repository_arn          = var.ecr_repository_arn
  ansible_artifact_bucket_arn = var.ansible_artifact_bucket == "" ? "" : "arn:aws:s3:::${var.ansible_artifact_bucket}"
  ansible_artifact_prefix     = "releases"
  secret_arn                  = var.secret_arn
  tags                        = local.common_tags
}

module "alb" {
  source                     = "../../modules/alb"
  name                       = "${var.project_name}-${var.environment}"
  project_name               = var.project_name
  environment                = var.environment
  vpc_id                     = module.vpc.vpc_id
  public_subnet_ids          = module.vpc.public_subnet_ids
  security_group_id          = module.security.alb_security_group_id
  app_port                   = var.app_port
  certificate_arn            = var.certificate_arn
  health_check_path          = var.health_check_path
  healthy_threshold          = var.healthy_threshold
  unhealthy_threshold        = var.unhealthy_threshold
  health_check_interval      = var.health_check_interval
  health_check_timeout       = var.health_check_timeout
  blue_weight                = 100
  green_weight               = 0
  force_destroy_logs         = true
  enable_deletion_protection = false
  tags                       = local.common_tags
}

module "compute" {
  source                    = "../../modules/compute"
  name                      = "${var.project_name}-${var.environment}"
  project_name              = var.project_name
  environment               = var.environment
  aws_region                = var.aws_region
  instance_type             = var.instance_type
  ami_id                    = var.ami_id
  floci_mode                = var.floci_mode
  app_image                 = var.app_image
  release_source_commit     = var.release_source_commit
  ecr_registry              = var.ecr_registry
  ansible_artifact_bucket   = var.ansible_artifact_bucket
  ansible_artifact_key      = var.ansible_artifact_key
  ansible_artifact_sha256   = var.ansible_artifact_sha256
  secret_parameter_name     = var.secret_arn
  app_health_path           = var.health_check_path
  min_size                  = var.min_size
  desired_capacity          = var.desired_capacity
  max_size                  = var.max_size
  health_check_grace_period = var.health_check_grace_period
  instance_profile_name     = module.iam.instance_profile_name
  security_group_id         = module.security.app_security_group_id
  private_subnet_ids        = module.vpc.private_subnet_ids
  blue_target_group_arn     = module.alb.blue_target_group_arn
  app_port                  = var.app_port
  tags                      = local.common_tags
}
