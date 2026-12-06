output "state_bucket_name" {
  description = "Name of the versioned Terraform state bucket."
  value       = aws_s3_bucket.terraform_state.id
}

output "lock_table_name" {
  description = "Name of the DynamoDB lock table."
  value       = aws_dynamodb_table.terraform_locks.name
}
