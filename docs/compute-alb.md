# Compute and Application Load Balancer

## Environment inputs and behavior

Environment roots expose `instance_type`, `ami_id`, `min_size`, `desired_capacity`, `max_size`, app image, ECR settings, health-check settings, and ASG grace period. Existing defaults are preserved: `t3.micro`; dev/staging capacity 1/1/2; prod 1/2/2; health path `/`; thresholds 2 healthy/3 unhealthy; 30-second interval, 5-second timeout, and 180-second ASG grace period.

An explicit `ami_id` selects that image. An empty value uses the Amazon Linux 2023 SSM public parameter. The SSM parameter tracks the current published image, so use an explicit approved AMI ID when repeatable image selection is required. Dev and Floci example configurations keep their current emulator AMI override.

The launch template retains private subnet placement, disabled public IPs, IMDSv2 token enforcement, and encrypted gp3 root volumes. ASG capacity is validated as whole numbers with `0 <= min <= desired <= max`. Existing environment capacity defaults remain unchanged.

The ASG references `aws_launch_template.this.latest_version`, and its rolling instance refresh is triggered by launch-template changes. `health_check_grace_period` also configures instance-refresh warmup. On a one-instance dev/staging group, a rolling refresh and health-check failure can cause reduced or unavailable capacity; successful replacement, warmup, and rollback behavior require real AWS verification.

## Image access and IAM

With ECR variables empty, AWS-mode user data pulls the tagged public image without registry login. For private ECR, configure both `ecr_registry` and the corresponding `ecr_repository_arn`, and set `app_image` to an image at that registry. User data installs AWS CLI and Docker, obtains a short-lived ECR password from the instance role, logs in, and pulls the image. The IAM module grants ECR pull operations only on the configured repository; `ecr:GetAuthorizationToken` uses `Resource = "*"` because AWS requires that scope for token issuance.

Instances also use the existing Amazon SSM managed instance policy and scoped application log/metric permissions. The SSM policy, SSM agent availability, and SSM network path must be verified in AWS. No SSH key, port 22 ingress, bastion, or public instance address is used.

## Ansible connectivity and no-NAT limits

Ansible implementation is deferred to Milestone 4. The intended management path is SSM Session Manager through the `amazon.aws.aws_ssm` connection plugin, not SSH. The controller will need the pinned `amazon.aws` collection, AWS identity/CLI prerequisites, Session Manager plugin, and dynamic inventory filtered by project/environment tags. Instances need a working SSM agent, the instance profile, and network access to SSM control and messaging endpoints. The plugin's file-transfer setup may also require a secured S3 bucket. Verify exact dependencies and connectivity when implementing Milestone 4.

With `nat_strategy = "none"`, private instances have no default internet route. They cannot install Docker/AWS CLI from public package repositories or pull public/private images and external application dependencies without private mirrors and required endpoints. A private ECR design needs ECR API and Docker interface endpoints plus the S3 gateway endpoint for image layers; SSM access needs the relevant SSM messaging endpoints. Those endpoints and package mirrors are not created by this project today. Single/per-AZ NAT defaults provide egress but incur AWS hourly/data charges described in `docs/network-architecture.md`.

## Floci and AWS boundary

Floci mode installs and starts Nginx directly inside the emulated EC2 container; it does not exercise nested Docker, private ECR authentication, AWS SSM, or AWS ASG instance refresh. AWS mode uses Docker, optional ECR login, and an AWS AMI. The real AWS dev exercise subsequently verified HTTP listener operation, healthy targets and two successful ASG refreshes. Certificate/HTTPS and ALB access-log delivery remain unverified.

ALB health path and thresholds configure both existing target groups. HTTP/HTTPS behavior is unchanged: HTTP forwarding when there is no certificate; HTTP redirect plus HTTPS when a certificate is configured. The ASG remains attached to blue, with the existing weights unchanged; no blue/green deployment or rollback behavior is added.

## Replacement and migration risks

- Changing `ami_id`, instance type, user data, storage, metadata settings, or network interfaces creates a launch-template version and triggers rolling refresh. Each replacement boots through user data; package, registry, or readiness failure may leave targets unhealthy.
- Capacity edits can start/stop instances. Keep min/desired/max aligned with the environment's availability and budget requirements.
- Changing a target group's health-check path or thresholds can mark existing targets unhealthy and prompt ASG replacement.
- Changing from empty to configured certificate changes listener resource counts and updates HTTPS security group ingress. Listener reconfiguration can cause a brief traffic interruption; review a plan before any apply.
- Changing ECR registry/repository settings alters instance IAM policy and user data, causing an instance refresh. Confirm the repository image and network path before rollout.
- ASG names and target-group associations are stable existing resources. Avoid renaming them or changing the ASG's attached target group in this milestone. Existing green target group/listener scaffolding remains present but inactive at its current weight.

## Hermes host-port task (external)

Hermes Floci currently publishes host port 80, conflicting with Kubernetes Traefik. Track moving Floci's host HTTP publication to port 8081 as an external Hermes infrastructure task. Keep Floci API port 4566 and all repository Floci API/backend endpoints unchanged. The ALB's emulated HTTP listener on port 80 is a separate AWS resource and must not be changed as part of the Hermes port task. No Hermes container, Traefik, Floci endpoint, or ALB listener configuration is modified here.
