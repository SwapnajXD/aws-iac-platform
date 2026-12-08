# Network architecture

This is the logical AWS network modeled by Terraform and emulated by Floci on Hermes. The diagram does not represent live AWS resources; Terraform API calls reach `http://hermes:4566` from Artemis through the homelab network path.

```mermaid
flowchart TB
  Internet((Internet)) --> IGW[Internet Gateway]
  Internet --> ALB[Public ALB\n(public subnets)]
  subgraph VPC[Two-AZ VPC]
    subgraph AZA[Availability Zone A]
      PubA[Public subnet A]
      PrivA[Private subnet A]
      NATA[NAT gateway A]
    end
    subgraph AZB[Availability Zone B]
      PubB[Public subnet B]
      PrivB[Private subnet B]
      NATB[NAT gateway B]
    end
    AppA[EC2 app instances]
    AppB[EC2 app instances]
  end
  IGW --> PubA
  IGW --> PubB
  ALB --> AppA
  ALB --> AppB
  PrivA --> NATA --> IGW
  PrivB --> NATB --> IGW
```

The public route table sends internet-bound traffic to the internet gateway. Public ALB subnets are internet reachable. Private instance subnets have no direct internet route; outbound dependency and update traffic uses NAT. Dev defaults to one shared NAT gateway to control cost, while production should use one per AZ for availability. The security module permits application ingress only from the ALB security group.

The IAM/OIDC policy resources are represented in Floci and do not authenticate GitHub Actions to a live cloud account. Environment backend bucket names are supplied locally using ignored `backend.hcl` files; state keys remain separate per environment. Since state read access can expose stored values, never put secrets or passwords in Terraform-managed resources.
