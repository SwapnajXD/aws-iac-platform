data "aws_ssm_parameter" "amazon_linux_2023" {
  count = var.ami_id == "" ? 1 : 0
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

locals {
  image_id = var.ami_id != "" ? var.ami_id : data.aws_ssm_parameter.amazon_linux_2023[0].value
}

locals {
  instance_tags = merge(var.tags, {
    Name        = "${var.name}-instance"
    Project     = var.project_name
    Environment = var.environment
  })
}

resource "aws_launch_template" "this" {
  name                   = "${var.name}-launch-template"
  image_id               = local.image_id
  instance_type          = var.instance_type
  key_name               = null
  ebs_optimized          = true
  update_default_version = true
  monitoring {
    enabled = var.detailed_monitoring
  }
  dynamic "iam_instance_profile" {
    for_each = var.floci_deploylab == null ? [1] : []
    content {
      name = var.instance_profile_name
    }
  }
  network_interfaces {
    device_index                = 0
    associate_public_ip_address = false
    security_groups             = [var.security_group_id]
  }
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size           = var.root_volume_size
      volume_type           = "gp3"
      encrypted             = true
      delete_on_termination = true
    }
  }
  user_data = var.floci_deploylab != null ? base64encode(templatefile("${path.module}/floci_deploylab.py.tftpl", {
    release_b64 = base64encode(jsonencode(merge({ for key, value in var.floci_deploylab : key => value if key != "ami_id" }, { region = var.aws_region })))
    })) : base64encode(templatefile("${path.module}/user_data.sh.tftpl", {
    app_image                 = var.app_image
    release_source_commit     = var.release_source_commit
    app_port                  = var.app_port
    container_port            = var.container_port
    floci_mode                = var.floci_mode
    ecr_registry              = var.ecr_registry
    aws_region                = var.aws_region
    environment               = var.environment
    artifact_bucket           = var.ansible_artifact_bucket
    artifact_key              = var.ansible_artifact_key
    artifact_sha256           = var.ansible_artifact_sha256
    secret_parameter_name     = var.secret_parameter_name
    app_health_path           = var.app_health_path
    metric_namespace          = var.metric_namespace
    enable_cloudwatch_logs    = var.enable_cloudwatch_logs
    enable_host_metrics       = var.enable_host_metrics
    app_log_group_name        = var.app_log_group_name
    bootstrap_log_group_name  = var.bootstrap_log_group_name
    deployment_log_group_name = var.deployment_log_group_name
    app_environment_b64       = base64encode(jsonencode({ app_environment = var.app_environment }))
  }))
  tag_specifications {
    resource_type = "instance"
    tags          = local.instance_tags
  }
  tag_specifications {
    resource_type = "volume"
    tags          = local.instance_tags
  }
  tags = var.tags
}

resource "aws_autoscaling_group" "this" {
  name                      = "${var.name}-asg"
  min_size                  = var.min_size
  desired_capacity          = var.desired_capacity
  max_size                  = var.max_size
  vpc_zone_identifier       = var.private_subnet_ids
  target_group_arns         = [var.blue_target_group_arn]
  health_check_type         = "ELB"
  health_check_grace_period = var.health_check_grace_period
  metrics_granularity       = "1Minute"
  # Floci does not implement EnableMetricsCollection; retain group metrics in real AWS.
  enabled_metrics = var.floci_mode ? [] : [
    "GroupMinSize",
    "GroupMaxSize",
    "GroupDesiredCapacity",
    "GroupInServiceInstances",
    "GroupPendingInstances",
    "GroupStandbyInstances",
    "GroupTerminatingInstances",
    "GroupTotalInstances"
  ]
  force_delete = false
  # Explicit Floci maintenance input prevents an update from implicitly resuming a paused ASG.
  suspended_processes = var.floci_suspended_processes
  launch_template {
    id      = aws_launch_template.this.id
    version = aws_launch_template.this.latest_version
  }
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = var.min_healthy_percentage
      instance_warmup        = var.health_check_grace_period
    }
  }
  dynamic "tag" {
    for_each = local.instance_tags
    content {
      key                 = tag.key
      value               = tag.value
      propagate_at_launch = true
    }
  }
  lifecycle {
    create_before_destroy = true
  }
}
