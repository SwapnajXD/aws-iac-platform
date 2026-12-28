variable "expected_account_id" {
  description = "Approved real AWS account ID; the provider refuses other accounts."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id)) && var.expected_account_id != "000000000000"
    error_message = "Supply the approved real AWS account ID."
  }
}

variable "aws_region" {
  description = "Region for the disposable dev demonstration."
  type        = string
  default     = "ap-south-1"
  validation {
    condition     = var.aws_region == "ap-south-1"
    error_message = "The demonstration uses ap-south-1."
  }
}

variable "ttl" {
  description = "Operator-approved cleanup date (UTC), used as an ownership tag."
  type        = string
  validation {
    condition     = can(formatdate("YYYY-MM-DD", "${var.ttl}T00:00:00Z"))
    error_message = "Supply a valid date in YYYY-MM-DD format."
  }
}
