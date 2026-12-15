mock_provider "aws" {}
variables {
  name     = "proxy-test"
  vpc_id   = "vpc-mock"
  vpc_cidr = "10.20.0.0/16"
  tags = {
    Project     = "aws-iac-platform"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}
run "aws_and_nginx_defaults_keep_only_alb_ingress" {
  command = plan
  assert {
    condition     = length(aws_security_group.app.ingress) == 1 && alltrue([for rule in aws_security_group.app.ingress : rule.from_port == 8080 && rule.to_port == 8080 && rule.protocol == "tcp" && rule.description == "Application traffic from ALB" && rule.security_groups == toset(["sg-mocked-alb"]) && length(coalesce(rule.cidr_blocks, [])) == 0])
    error_message = "Disabled adapters must retain exactly the existing ALB SG ingress."
  }
}
run "deploylab_adds_only_one_host_tcp_8080_and_preserves_alb" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "172.28.15.2/32"
  }
  assert {
    condition     = length(aws_security_group.app.ingress) == 2 && length([for rule in aws_security_group.app.ingress : rule if rule.description == "Application traffic from ALB" && rule.security_groups == toset(["sg-mocked-alb"]) && length(coalesce(rule.cidr_blocks, [])) == 0 && rule.from_port == 8080 && rule.to_port == 8080 && rule.protocol == "tcp"]) == 1
    error_message = "The original ALB SG ingress must be preserved unchanged."
  }
  assert {
    condition     = length([for rule in aws_security_group.app.ingress : rule if rule.description == "Floci DeployLab proxy and health checks"]) == 1 && alltrue([for rule in aws_security_group.app.ingress : rule.from_port == 8080 && rule.to_port == 8080 && rule.protocol == "tcp" && toset(rule.cidr_blocks) == toset(["172.28.15.2/32"]) && length(coalesce(rule.security_groups, toset([]))) == 0 if rule.description == "Floci DeployLab proxy and health checks"])
    error_message = "The emulator exception must be exactly one private /32 on TCP 8080."
  }
}
run "private_10_host" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.2/32"
  }
}
run "private_192_host" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "192.168.90.2/32"
  }
}
run "rejects_missing_host" {
  command = plan
  variables { floci_deploylab_enabled = true }
  expect_failures = [var.floci_alb_source_cidr]
}
run "rejects_disabled_adapter_with_source" {
  command = plan
  variables { floci_alb_source_cidr = "10.90.0.2/32" }
  expect_failures = [var.floci_alb_source_cidr]
}
run "rejects_wrong_port" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.2/32"
    app_port                = 80
  }
  expect_failures = [var.floci_alb_source_cidr]
}
run "rejects_prod_adapter" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.2/32"
    tags                    = { Project = "aws-iac-platform", Environment = "prod", ManagedBy = "terraform" }
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_subnet" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.0/24"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_public_wildcard" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "0.0.0.0/0"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_public_host" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "8.8.8.8/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_ipv6" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "fd00::2/128"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_unmasked" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.2"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_list" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.0.2/32,10.90.0.3/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_malformed" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.999.0.2/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_loopback" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "127.0.0.1/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_metadata" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "169.254.169.254/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_not_private_172" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "172.32.0.2/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}

run "rejects_noncanonical" {
  command = plan
  variables {
    floci_deploylab_enabled = true
    floci_alb_source_cidr   = "10.90.00.2/32"
  }
  expect_failures = [var.floci_alb_source_cidr]
}
