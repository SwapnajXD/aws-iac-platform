# Network architecture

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
