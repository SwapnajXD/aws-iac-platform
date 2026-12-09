aws_region              = "ap-south-1"
target                  = "floci"
project_name            = "aws-iac-platform"
environment             = "dev"
ttl                     = "2026-12-31"
vpc_cidr                = "10.20.0.0/16"
flow_log_retention_days = 30
app_port                = 8080
# Floci catalog AMI; for AWS, set an approved AMI ID or empty to use the documented SSM default.
ami_id                    = "ami-0abcdef1234567893"
floci_mode                = true
nat_strategy              = "single"
enable_flow_logs          = true
availability_zones        = []
public_subnet_cidrs       = ["10.20.0.0/24", "10.20.1.0/24"]
private_subnet_cidrs      = ["10.20.10.0/24", "10.20.11.0/24"]
allowed_client_cidrs      = ["0.0.0.0/0"]
certificate_arn           = ""
app_egress_cidrs          = ["0.0.0.0/0"]
instance_type             = "t3.micro"
min_size                  = 1
desired_capacity          = 1
max_size                  = 2
app_image                 = "nginx:1.27.5-alpine"
ecr_registry              = ""
ecr_repository_arn        = ""
health_check_path         = "/"
healthy_threshold         = 2
unhealthy_threshold       = 3
health_check_interval     = 30
health_check_timeout      = 5
health_check_grace_period = 180

# AWS-only immutable bootstrap release. Keep empty for Floci; set all three before AWS launch templates.
ansible_artifact_bucket = ""
ansible_artifact_key    = ""
ansible_artifact_sha256 = ""
secret_arn              = ""
