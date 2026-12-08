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

module "iam" {
  source             = "../../modules/iam"
  name               = "${var.project_name}-${var.environment}"
  app_log_group_name = "/aws/ec2/${var.project_name}/${var.environment}/app"
  ecr_repository_arn = ""
  tags               = local.common_tags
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
  health_check_path          = "/"
  blue_weight                = 100
  green_weight               = 0
  force_destroy_logs         = true
  enable_deletion_protection = false
  tags                       = local.common_tags
}

module "compute" {
  source                = "../../modules/compute"
  name                  = "${var.project_name}-${var.environment}"
  project_name          = var.project_name
  environment           = var.environment
  instance_type         = "t3.micro"
  ami_id                = var.ami_id
  floci_mode            = var.floci_mode
  min_size              = 1
  desired_capacity      = 1
  max_size              = 2
  instance_profile_name = module.iam.instance_profile_name
  security_group_id     = module.security.app_security_group_id
  private_subnet_ids    = module.vpc.private_subnet_ids
  blue_target_group_arn = module.alb.blue_target_group_arn
  app_port              = var.app_port
  tags                  = local.common_tags
}
