output "state_bucket_name" {
  description = "Dedicated versioned S3 state bucket for AWS native locking."
  value       = aws_s3_bucket.demo["state"].id
}

output "ansible_artifact_bucket" {
  description = "Private Ansible bootstrap release bucket."
  value       = aws_s3_bucket.demo["artifact"].id
}

output "ansible_ssm_transfer_bucket" {
  description = "Private temporary transfer bucket for Ansible over SSM."
  value       = aws_s3_bucket.demo["transfer"].id
}

output "ecr_repository_url" {
  description = "Private registry repository for the separately published immutable DeployLab image."
  value       = aws_ecr_repository.demo.repository_url
}
