resource "aws_security_group" "alb" {
  name        = "${var.name}-alb"
  description = "Public HTTP and HTTPS ingress to the application load balancer."
  vpc_id      = var.vpc_id
  #checkov:skip=CKV2_AWS_5: This security group is attached to the ALB through the module.security_group_id input; Checkov does not trace that module output edge.
  dynamic "ingress" {
    for_each = concat(
      [{ port = 80, description = "HTTP from approved clients" }],
      var.enable_https ? [{ port = 443, description = "HTTPS from approved clients" }] : []
    )
    content {
      description = ingress.value.description
      from_port   = ingress.value.port
      to_port     = ingress.value.port
      protocol    = "tcp"
      cidr_blocks = var.allowed_client_cidrs
    }
  }
  egress {
    description = "Forward traffic to targets"
    from_port   = var.app_port
    to_port     = var.app_port
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }
  tags = merge(var.tags, { Name = "${var.name}-alb-sg" })
}

resource "aws_security_group" "app" {
  name        = "${var.name}-app"
  description = "Application ingress only from the ALB security group."
  vpc_id      = var.vpc_id
  #checkov:skip=CKV2_AWS_5: This security group is attached to the launch template through the module.app_security_group_id input; Checkov does not trace that module output edge.
  #checkov:skip=CKV_AWS_382: Configurable outbound access supports OS packages, registries, and application dependencies; AWS ingress remains ALB-SG-only; the opt-in Floci exception below is one private /32.
  ingress {
    description     = "Application traffic from ALB"
    from_port       = var.app_port
    to_port         = var.app_port
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  # Floci's ALB proxy/health checks originate from its process, not an ALB ENI.
  # Keep the AWS ALB-SG ingress above; this one-host exception is emulator-only.
  dynamic "ingress" {
    for_each = var.floci_deploylab_enabled ? [var.floci_alb_source_cidr] : []
    content {
      description = "Floci DeployLab proxy and health checks"
      from_port   = 8080
      to_port     = 8080
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }
  egress {
    description = "Outbound traffic for updates and application dependencies"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = var.app_egress_cidrs # Wide default preserves registry, package, and application dependency access through NAT.
  }
  tags = merge(var.tags, { Name = "${var.name}-app-sg" })
}
