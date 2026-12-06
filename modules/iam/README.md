# Instance IAM module

Creates an EC2 role and instance profile with Systems Manager access, CloudWatch log-stream and metric publishing permissions, and optional ECR image-pull permissions scoped to one repository. The app log group is managed here so log access stays scoped to that group.
