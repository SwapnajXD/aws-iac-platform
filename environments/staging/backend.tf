terraform {
  backend "s3" {
    key     = "aws-iac-platform/staging/terraform.tfstate"
    region  = "ap-south-1"
    encrypt = true
    # Floci's backend emulator requires DynamoDB-compatible locking.
    dynamodb_table = "aws-iac-platform-terraform-locks"
  }
}
