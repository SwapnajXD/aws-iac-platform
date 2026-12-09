mock_provider "aws" {}

run "rejects_timeout_not_less_than_interval" {
  command = plan

  variables {
    name                  = "alb-test"
    project_name          = "aws-iac-platform"
    environment           = "test"
    vpc_id                = "vpc-mock"
    public_subnet_ids     = ["subnet-a", "subnet-b"]
    security_group_id     = "sg-mock"
    app_port              = 8080
    health_check_interval = 30
    health_check_timeout  = 30
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.health_check_timeout]
}
