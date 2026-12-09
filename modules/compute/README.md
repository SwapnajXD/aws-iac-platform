# Compute module

Creates an EC2 launch template and Auto Scaling Group in private subnets. The launch template disables public IP assignment, requires IMDSv2, and uses an encrypted gp3 root volume. Capacity inputs must be whole numbers satisfying `0 <= min_size <= desired_capacity <= max_size`.

When `ami_id` is non-empty, that explicit AMI ID is used for reproducible deployments. When it is empty, AWS resolves the current Amazon Linux 2023 AMI through `/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64`; this SSM default is intentionally rolling rather than pinned. The dev tfvars has an emulator AMI override; AWS deployments should select an approved AMI ID or deliberately use the documented SSM default.

With `floci_mode = true`, user data starts Nginx directly because Floci's EC2 instances are containers and cannot run nested Docker. In AWS mode, user data installs Docker and AWS CLI, starts the tagged image, and optionally authenticates to private ECR when both a matching ECR registry and repository ARN are configured. With no ECR registry configured, public registry pulls continue unauthenticated. ECR permissions are limited to that repository except `ecr:GetAuthorizationToken`, which requires resource `*`.

The ASG references the launch template's explicit latest version and starts a rolling instance refresh when the launch template changes. The configured warmup uses the ASG health-check grace period. Instance refresh behavior and successful bootstrap must still be verified in real AWS; Floci's container-backed EC2 emulation does not prove AWS replacement behavior.

ASG group metrics are enabled in real AWS for capacity monitoring. Floci does not implement the Auto Scaling `EnableMetricsCollection` API, so `floci_mode = true` omits those metrics; this does not change the real AWS configuration.
