data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  azs         = length(var.availability_zones) > 0 ? var.availability_zones : slice(data.aws_availability_zones.available.names, 0, min(2, length(data.aws_availability_zones.available.names)))
  network_azs = slice(local.azs, 0, min(length(local.azs), length(var.public_subnet_cidrs), length(var.private_subnet_cidrs)))
  az_keys     = [for index, _ in local.network_azs : index == 0 ? "a" : index == 1 ? "b" : tostring(index + 1)]
  subnet_specs = merge({}, [for index, az in local.network_azs : {
    "public_${local.az_keys[index]}"  = { az = az, cidr = var.public_subnet_cidrs[index], public = true }
    "private_${local.az_keys[index]}" = { az = az, cidr = var.private_subnet_cidrs[index], public = false }
  }]...)
  nat_count = var.nat_strategy == "none" ? 0 : var.nat_strategy == "single" ? min(1, length(local.network_azs)) : length(local.network_azs)
}

resource "aws_vpc" "this" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = merge(var.tags, { Name = "${var.name}-vpc" })

  lifecycle {
    precondition {
      condition     = length(local.azs) >= 2
      error_message = "The VPC requires at least two available or explicitly selected availability zones."
    }
    precondition {
      condition     = length(var.public_subnet_cidrs) == length(local.azs) && length(var.private_subnet_cidrs) == length(local.azs)
      error_message = "Provide exactly one public and one private subnet CIDR for each selected availability zone."
    }
    precondition {
      condition = (
        length(local.valid_subnet_cidrs) == length(concat(var.public_subnet_cidrs, var.private_subnet_cidrs)) &&
        alltrue([for cidr in local.valid_subnet_cidrs : local.vpc_cidr_range.start <= local.cidr_ranges[cidr].start && local.vpc_cidr_range.start + local.vpc_cidr_range.size >= local.cidr_ranges[cidr].start + local.cidr_ranges[cidr].size]) &&
        !local.has_subnet_overlap
      )
      error_message = "All subnet CIDRs must be valid, contained within vpc_cidr, and pairwise non-overlapping."
    }
  }
}

resource "aws_default_security_group" "this" {
  count   = var.manage_default_security_group ? 1 : 0
  vpc_id  = aws_vpc.this.id
  ingress = []
  egress  = []
  tags    = merge(var.tags, { Name = "${var.name}-default-deny-sg" })
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
  tags   = merge(var.tags, { Name = "${var.name}-igw" })
}

resource "aws_subnet" "this" {
  for_each                = local.subnet_specs
  vpc_id                  = aws_vpc.this.id
  cidr_block              = each.value.cidr
  availability_zone       = each.value.az
  map_public_ip_on_launch = each.value.public
  tags = merge(var.tags, {
    Name = "${var.name}-${each.key}"
    Tier = each.value.public ? "public" : "private"
  })
}

resource "aws_eip" "nat" {
  count  = local.nat_count
  domain = "vpc"
  tags   = merge(var.tags, { Name = "${var.name}-nat-eip-${count.index + 1}" })
}

resource "aws_nat_gateway" "this" {
  count         = local.nat_count
  allocation_id = aws_eip.nat[count.index].id
  subnet_id     = aws_subnet.this["public_${local.az_keys[var.nat_strategy == "single" ? 0 : count.index]}"].id
  depends_on    = [aws_internet_gateway.this]
  tags          = merge(var.tags, { Name = "${var.name}-nat-${count.index + 1}" })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.this.id
  }
  tags = merge(var.tags, { Name = "${var.name}-public-rt" })
}

resource "aws_route_table_association" "public" {
  for_each       = { for key, spec in local.subnet_specs : key => spec if spec.public }
  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table" "private" {
  count  = var.nat_strategy == "single" ? min(1, length(local.network_azs)) : length(local.network_azs)
  vpc_id = aws_vpc.this.id
  dynamic "route" {
    for_each = var.nat_strategy == "none" ? [] : [1]
    content {
      cidr_block     = "0.0.0.0/0"
      nat_gateway_id = aws_nat_gateway.this[var.nat_strategy == "single" ? 0 : count.index].id
    }
  }
  tags = merge(var.tags, { Name = "${var.name}-private-rt-${count.index + 1}" })
}

resource "aws_route_table_association" "private" {
  for_each       = { for key, spec in local.subnet_specs : key => spec if !spec.public }
  subnet_id      = aws_subnet.this[each.key].id
  route_table_id = aws_route_table.private[var.nat_strategy == "single" ? 0 : index(local.az_keys, trimprefix(each.key, "private_"))].id
}

resource "aws_cloudwatch_log_group" "flow_logs" {
  count             = var.enable_flow_logs ? 1 : 0
  name              = "/aws/vpc/${var.name}/flow-logs"
  retention_in_days = var.flow_log_retention_days
  tags              = var.tags
  #checkov:skip=CKV_AWS_338: Flow-log retention is environment-configurable at dev 7, staging 14, and prod 30 days to control cost.
  #checkov:skip=CKV_AWS_158: CloudWatch Logs encrypts data at rest with its AWS-managed key; a customer-managed key is an optional paid control.
}

resource "aws_iam_role" "flow_logs" {
  count = var.enable_flow_logs ? 1 : 0
  name  = "${var.name}-vpc-flow-logs"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "vpc-flow-logs.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = var.tags
}

resource "aws_iam_role_policy" "flow_logs" {
  count = var.enable_flow_logs ? 1 : 0
  name  = "write-vpc-flow-logs"
  role  = aws_iam_role.flow_logs[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogGroups", "logs:DescribeLogStreams"]
      Resource = "${aws_cloudwatch_log_group.flow_logs[0].arn}:*"
    }]
  })
}

resource "aws_flow_log" "this" {
  count                = var.enable_flow_logs ? 1 : 0
  vpc_id               = aws_vpc.this.id
  traffic_type         = "ALL"
  log_destination_type = "cloud-watch-logs"
  log_destination      = aws_cloudwatch_log_group.flow_logs[0].arn
  # Floci accepts but does not return this field from DescribeFlowLogs; AWS requires the role.
  iam_role_arn = var.floci_mode ? null : aws_iam_role.flow_logs[0].arn
  tags         = var.tags
}

moved {
  from = aws_cloudwatch_log_group.flow_logs
  to   = aws_cloudwatch_log_group.flow_logs[0]
}

moved {
  from = aws_iam_role.flow_logs
  to   = aws_iam_role.flow_logs[0]
}

moved {
  from = aws_iam_role_policy.flow_logs
  to   = aws_iam_role_policy.flow_logs[0]
}

moved {
  from = aws_flow_log.this
  to   = aws_flow_log.this[0]
}
