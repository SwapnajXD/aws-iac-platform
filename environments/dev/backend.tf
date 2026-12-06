terraform {
  backend "s3" {
    # TODO: Replace this conspicuous placeholder with the bootstrap output before initializing remotely.
    bucket         = "REPLACE-WITH-BOOTSTRAP-STATE-BUCKET"
    key            = "aws-iac-platform/dev/terraform.tfstate"
    region         = "ap-south-1"
    dynamodb_table = "aws-iac-platform-terraform-locks"
    encrypt        = true
  }
}
