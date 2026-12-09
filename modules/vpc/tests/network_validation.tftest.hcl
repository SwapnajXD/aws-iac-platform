mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = {
      names = ["test-zone-a", "test-zone-b"]
    }
  }
}

run "reject_subnet_outside_vpc" {
  command = plan

  variables {
    name                 = "network-validation-test"
    vpc_cidr             = "10.30.0.0/16"
    public_subnet_cidrs  = ["10.31.0.0/24", "10.31.1.0/24"]
    private_subnet_cidrs = ["10.30.10.0/24", "10.30.11.0/24"]
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [aws_vpc.this]
}

run "reject_invalid_subnet_cidr" {
  command = plan

  variables {
    name                 = "network-validation-test"
    vpc_cidr             = "10.30.0.0/16"
    public_subnet_cidrs  = ["not-a-cidr", "10.30.1.0/24"]
    private_subnet_cidrs = ["10.30.10.0/24", "10.30.11.0/24"]
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.public_subnet_cidrs]
}

run "reject_overlapping_subnets" {
  command = plan

  variables {
    name                 = "network-validation-test"
    vpc_cidr             = "10.30.0.0/16"
    public_subnet_cidrs  = ["10.30.0.0/24", "10.30.1.0/24"]
    private_subnet_cidrs = ["10.30.1.128/25", "10.30.11.0/24"]
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [aws_vpc.this]
}

run "reject_fewer_than_two_zones" {
  command = plan

  variables {
    name                 = "network-validation-test"
    vpc_cidr             = "10.30.0.0/16"
    availability_zones   = ["test-zone-a"]
    public_subnet_cidrs  = ["10.30.0.0/24", "10.30.1.0/24"]
    private_subnet_cidrs = ["10.30.10.0/24", "10.30.11.0/24"]
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.availability_zones]
}

run "clears_default_security_group_rules_when_enabled" {
  command = plan

  variables {
    name                          = "network-validation-test"
    manage_default_security_group = true
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = length(aws_default_security_group.this) == 1 && length(aws_default_security_group.this[0].ingress) == 0 && length(aws_default_security_group.this[0].egress) == 0
    error_message = "The AWS default security group must have no ingress or egress rules when enabled."
  }
}
