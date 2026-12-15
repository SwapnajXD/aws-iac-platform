# Security module

Creates an ALB security group with configurable HTTP client CIDRs and HTTPS ingress only when an HTTPS listener/certificate is configured. The application security group accepts only the configured application port from the ALB security group; its configurable egress CIDRs default to the existing all-destination behavior for dependencies routed through NAT. There are no SSH ingress rules. Floci acceptance is not a substitute for verifying AWS security group semantics and reachability.


## Floci DeployLab proxy adapter

Defaults preserve the existing AWS/Nginx behavior: the application SG accepts the configured application port only from the ALB SG. The original ALB ingress block is always retained.

Dev enables `floci_deploylab_enabled` only when the explicit target is Floci, `floci_mode=true`, and a DeployLab release is selected. It then requires `floci_alb_source_cidr`: one canonical RFC1918 IPv4 `/32` for the persistent Floci process on its helper network. The optional rule permits only TCP 8080 from that host. Public host addresses, subnet prefixes, IPv6, lists, malformed/noncanonical addresses, missing sources, non-dev tags and other application ports are rejected. A disabled adapter must leave the CIDR empty.

Choose the actual persistent control-plane source address after Hermes network inventory; there is no operational default IP. Do not use the isolated smoke guest address, host gateway or a whole bridge subnet. The exception models Floci's process-originated ALB proxy and health checks; it does not represent AWS ALB SG identity. AWS roots and the Nginx fallback do not enable it. See [dev configuration](../../docs/floci-deploylab.md#persistent-alb-connectivity-adapter).


Focused rule tests run through `python3 scripts/test-floci-alb.py --plugin-dir <existing-provider-cache>` from the repository root. The runner makes a temporary copy of the actual module and materializes only the computed ALB ID, requiring the original reference before substitution. It executes the fixture at `scripts/fixtures/floci_alb.tftest.hcl` using mocked plan operations; no Terraform apply is used. This keeps the checks compatible with the pinned CLI and preserves complete SG/CIDR assertions without relying on unknown provider IDs.
