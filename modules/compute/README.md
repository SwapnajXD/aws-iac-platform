# Compute module

Creates an EC2 launch template and Auto Scaling Group in private subnets. Instances use the current Amazon Linux 2023 AMI from the public SSM parameter, require IMDSv2, have encrypted gp3 root volumes, no key pair, and no public IP. User data installs Docker and starts the configured web container with `--restart unless-stopped`. `app_image` requires an explicit tag and rejects `:latest`; its pinned demo default is `nginx:1.27.5-alpine`. The container's `container_port` (default 80) maps to the instance `app_port`.
