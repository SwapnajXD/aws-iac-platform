# ALB module

Creates a public application load balancer with encrypted, lifecycle-managed access logs, blue and green target groups, and weighted forwarding. The access-log bucket policy is limited to the configured log prefix and this account's `AWSLogs/<account-id>/` objects; the account ID comes from the AWS caller identity data source. Access-log bucket force deletion defaults off, and ALB deletion protection defaults on. Without an ACM certificate it forwards HTTP on port 80. With a certificate ARN it adds HTTPS on port 443 and redirects HTTP to HTTPS.
