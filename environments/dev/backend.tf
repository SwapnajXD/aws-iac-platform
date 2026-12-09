terraform {
  backend "s3" {
    key     = "aws-iac-platform/dev/terraform.tfstate"
    region  = "ap-south-1"
    encrypt = true
    # Floci's backend emulator requires DynamoDB-compatible locking.
    dynamodb_table = "aws-iac-platform-terraform-locks"
  }
}
