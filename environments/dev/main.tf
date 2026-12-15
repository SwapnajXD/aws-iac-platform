locals {
  floci_deploylab_enabled = var.target == "floci" && var.floci_mode && var.floci_deploylab != null && var.environment == "dev"
  application_environment = var.floci_deploylab == null ? local.standard_application_environment : {
    PORT               = "8080"
    APP_ENV            = "dev"
    AWS_REGION         = var.aws_region
    LOG_LEVEL          = "info"
    ENABLE_EXPERIMENTS = "false"
    APP_VERSION        = var.floci_deploylab.version
    GIT_SHA            = var.floci_deploylab.source_commit
    IMAGE_DIGEST       = split("@", var.floci_deploylab.image_digest)[1]
  }
  standard_application_environment = merge(
    {
      PORT               = "80"
      APP_ENV            = var.environment
      AWS_REGION         = var.aws_region
      LOG_LEVEL          = "info"
      ENABLE_EXPERIMENTS = "false"
    },
    var.release_source_commit == "" ? {} : {
      APP_VERSION = "v0.0.0-sha.${var.release_source_commit}"
      GIT_SHA     = var.release_source_commit
    },
    strcontains(var.app_image, "@sha256:") ? {
      IMAGE_DIGEST = split("@", var.app_image)[1]
    } : {}
  )

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
    TTL         = var.ttl
  }
}

module "vpc" {
  source                        = "../../modules/vpc"
  name                          = "${var.project_name}-${var.environment}"
  vpc_cidr                      = var.vpc_cidr
  availability_zones            = var.availability_zones
  public_subnet_cidrs           = var.public_subnet_cidrs
  private_subnet_cidrs          = var.private_subnet_cidrs
  nat_strategy                  = var.nat_strategy
  enable_flow_logs              = var.enable_flow_logs
  flow_log_retention_days       = var.flow_log_retention_days
  floci_mode                    = var.target == "floci"
  manage_default_security_group = var.target == "aws"
  tags                          = local.common_tags
}

module "security" {
  source                  = "../../modules/security"
  name                    = "${var.project_name}-${var.environment}"
  vpc_id                  = module.vpc.vpc_id
  vpc_cidr                = var.vpc_cidr
  app_port                = var.app_port
  allowed_client_cidrs    = var.allowed_client_cidrs
  enable_https            = var.certificate_arn != ""
  app_egress_cidrs        = var.app_egress_cidrs
  floci_deploylab_enabled = local.floci_deploylab_enabled
  floci_alb_source_cidr   = local.floci_deploylab_enabled ? var.floci_alb_source_cidr : ""
  tags                    = local.common_tags
}

module "iam" {
  source                      = "../../modules/iam"
  name                        = "${var.project_name}-${var.environment}"
  app_log_group_name          = "/aws/ec2/${var.project_name}/${var.environment}/app"
  bootstrap_log_group_name    = "/aws/ec2/${var.project_name}/${var.environment}/bootstrap"
  deployment_log_group_name   = "/aws/ec2/${var.project_name}/${var.environment}/deployment"
  log_retention_days          = var.log_retention_days
  enable_cloudwatch_logs      = var.enable_cloudwatch_logs
  metric_namespace            = var.metric_namespace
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
  ami_id                    = var.floci_deploylab == null ? var.ami_id : var.floci_deploylab.ami_id
  floci_mode                = var.floci_mode
  floci_suspended_processes = var.floci_suspended_processes
  floci_deploylab           = var.floci_deploylab
  floci_guest_verified      = var.floci_unprivileged_guests_confirmed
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
  instance_profile_name     = var.floci_deploylab == null ? module.iam.instance_profile_name : null
  security_group_id         = module.security.app_security_group_id
  private_subnet_ids        = module.vpc.private_subnet_ids
  blue_target_group_arn     = module.alb.blue_target_group_arn
  app_port                  = var.app_port
  detailed_monitoring       = var.detailed_monitoring
  enable_cloudwatch_logs    = var.enable_cloudwatch_logs
  enable_host_metrics       = var.enable_host_metrics
  metric_namespace          = var.metric_namespace
  app_log_group_name        = module.iam.app_log_group_name
  bootstrap_log_group_name  = module.iam.bootstrap_log_group_name
  deployment_log_group_name = module.iam.deployment_log_group_name
  app_environment           = local.application_environment
  tags                      = local.common_tags
}

module "monitoring" {
  count  = var.target == "aws" ? 1 : 0
  source = "../../modules/monitoring"

  name                             = "${var.project_name}-${var.environment}"
  project_name                     = var.project_name
  environment                      = var.environment
  aws_region                       = var.aws_region
  metric_namespace                 = var.metric_namespace
  asg_name                         = module.compute.asg_name
  alb_arn_suffix                   = module.alb.alb_arn_suffix
  target_group_arn_suffix          = module.alb.blue_target_group_arn_suffix
  desired_capacity                 = var.desired_capacity
  enable_alarms                    = var.enable_alarms
  enable_dashboard                 = var.enable_dashboard
  enable_alarm_notifications       = var.enable_alarm_notifications
  alarm_notification_emails        = var.alarm_notification_emails
  alarm_period_seconds             = var.alarm_period_seconds
  alarm_evaluation_periods         = var.alarm_evaluation_periods
  cpu_threshold_percent            = var.cpu_threshold_percent
  target_latency_threshold_seconds = var.target_latency_threshold_seconds
  unhealthy_target_threshold       = var.unhealthy_target_threshold
  http_5xx_threshold_count         = var.http_5xx_threshold_count
  enable_budget                    = var.enable_budget
  monthly_budget_amount            = var.monthly_budget_amount
  budget_threshold_percentages     = var.budget_threshold_percentages
  budget_email_addresses           = var.budget_email_addresses
  tags                             = local.common_tags
}
