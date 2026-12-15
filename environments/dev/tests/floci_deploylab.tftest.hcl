mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["ap-south-1a", "ap-south-1b"] }
  }
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
}
variables {
  target                              = "floci"
  floci_mode                          = true
  ttl                                 = "2026-12-31"
  floci_unprivileged_guests_confirmed = true
  floci_alb_source_cidr               = "172.28.15.2/32"
  floci_deploylab = {
    ami_id        = "ami-84540d98c8eeaee1c"
    image_digest  = "ghcr.io/swapnajxd/deploylab@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    source_commit = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    version       = "v0.0.0-sha.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    build_time    = "2026-12-15T00:00:00Z"
    architecture  = "amd64"
    image_id      = "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
  }
}
run "dev_adapter_outputs_the_selected_release_on_8080" {
  command = plan
  assert {
    condition     = output.application_environment.PORT == "8080" && output.application_environment.APP_VERSION == var.floci_deploylab.version && output.application_environment.GIT_SHA == var.floci_deploylab.source_commit && output.application_environment.IMAGE_DIGEST == "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    error_message = "The dev output must report the selected Floci release and direct application port."
  }
}
run "aws_release_map_is_preserved" {
  command = plan
  variables {
    floci_alb_source_cidr   = ""
    target                  = "aws"
    floci_mode              = false
    floci_deploylab         = null
    app_image               = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    release_source_commit   = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    ecr_registry            = "123456789012.dkr.ecr.ap-south-1.amazonaws.com"
    ecr_repository_arn      = "arn:aws:ecr:ap-south-1:123456789012:repository/demo"
    ansible_artifact_bucket = "example-artifacts"
    ansible_artifact_key    = "releases/ansible/v1/ansible.tar.gz"
    ansible_artifact_sha256 = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
  }
  assert {
    condition     = output.application_environment.PORT == "80" && output.application_environment.APP_VERSION == "v0.0.0-sha.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" && output.application_environment.GIT_SHA == var.release_source_commit && output.application_environment.IMAGE_DIGEST == "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    error_message = "AWS release map mismatch: ${jsonencode(output.application_environment)}"
  }
}
