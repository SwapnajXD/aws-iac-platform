# Ansible deployment

Ansible owns host and application configuration. Terraform owns networking, IAM, the ASG, and the desired immutable release reference (`app_image`, artifact object key, and SHA-256). The same `base`, `docker`, and `application` roles run locally on a new AWS instance from the bootstrap artifact and remotely from the controller through `amazon.aws.aws_ssm`. There is no SSH transport or ingress.

## Layout and prerequisites

- `requirements.txt` pins ansible-core and its AWS Python SDK; `requirements.yml` pins `amazon.aws` 10.3.2, which includes the `amazon.aws.aws_ssm` connection plugin used by dynamic inventory, and `community.docker`.
- `requirements.yml` pins `amazon.aws` and `community.docker`; the packaging script vendors their exact resolved collection tarballs into the artifact.
- `inventory/aws_ec2.yml` includes only running instances tagged with this project and selected `DEPLOY_ENV`.
- `playbooks/bootstrap.yml`, `deploy.yml`, and `verify.yml` perform first boot, controller deployment, and health checking.
- Roles are idempotent. Application task output that could reveal credentials uses `no_log`.
- An unchanged application image and container configuration do not force container recreation. The ECR login refreshes its short-lived authentication cache on each deployment, so the recap may include that expected change.
- Terraform derives the non-secret DeployLab environment map from the selected deployment environment and immutable release commit/digest. The same map is written into the launch-template bootstrap payload and exposed as the `application_environment` Terraform output for the SSM deployment and rollback workflow. New ASG instances therefore receive the same desired release configuration.
- On AWS, the application role requests a short-lived IMDSv2 token on the host with bounded timeouts, no proxy, and redirects disabled. It validates only the identity document's region, availability zone, and instance ID. Only `AWS_REGION`, `AVAILABILITY_ZONE` and `EC2_INSTANCE_ID` are passed to DeployLab; raw token/document data is suppressed. Metadata errors are non-fatal. Floci's direct Nginx branch exits before these AWS tasks and receives no invented EC2 metadata.
- The base role optionally installs and configures the CloudWatch Agent. It ships user-data bootstrap and sanitized deployment event files and publishes only bounded memory/root-disk metrics; Floci's Nginx branch exits before this AWS-only role runs.

Install the pinned controller packages and collections using the requirements files. Controller requirements for SSM include valid AWS credentials for the intended account/region, AWS CLI, Session Manager plugin, Python/boto3, a working SSM agent on targets, instance profile `AmazonSSMManagedInstanceCore`, and network reachability from instances to SSM/ssmmessages/ec2messages as applicable. `amazon.aws.aws_ssm` file transfer uses S3. Set `ANSIBLE_SSM_TRANSFER_BUCKET` to a dedicated bucket; grant the controller identity narrowly scoped multipart/object access to its transfer prefix and require TLS, encryption, public access blocking, versioning, and lifecycle cleanup. This is separate from the read-only instance bootstrap artifact bucket.

With no NAT, instances need private package mirrors or pre-baked packages and VPC endpoints for every service they use. SSM requires its interface endpoints; private ECR needs ECR API and Docker endpoints plus S3 for image layers. Public registries and public package repositories require NAT or an equivalent egress path. No endpoints or mirrors are created by this project. The SSM plugin also needs controller-side AWS API access.

## Artifact build and publication

Build from a reviewed commit with an immutable release label:

```bash
./scripts/package-ansible-artifact.sh v1.0.0 ./dist
```

The command downloads the pinned Galaxy collections, vendors them, creates `ansible-v1.0.0.tar.gz`, and writes its SHA-256. Publish separately, only from an approved workstation identity and after creating/reviewing the dedicated bucket:

```bash
./scripts/publish-ansible-artifact.sh ARTIFACT_BUCKET v1.0.0 ./dist/ansible-v1.0.0.tar.gz SHA256_FROM_OUTPUT
```

The publisher verifies the checksum before upload. Use a dedicated bucket with S3 Block Public Access, bucket-owner-enforced ownership, versioning, default SSE-KMS or SSE-S3 encryption, TLS-only bucket policy, and narrowly scoped publisher `PutObject`/multipart permissions. Bootstrap instances receive only `s3:GetObject` on `releases/*`. Enable CloudTrail data events if required by the deployment audit policy. Apply lifecycle retention only to old non-current versions after confirming rollback retention. Bucket creation and security review are separate infrastructure work; scripts do not create buckets or AWS resources.

Do not update Terraform release inputs until the object is published and independently verified. Supply `ansible_artifact_bucket`, the key `releases/ansible/v1.0.0/ansible.tar.gz`, and the 64-character digest. The launch-template update triggers the existing rolling ASG instance refresh. A fresh instance downloads the immutable artifact, verifies its checksum, and runs the canonical roles before it can pass the ALB health checks. User data emits output to `/var/log/user-data.log` and CloudWatch bootstrap failure metric; bootstrap exits non-zero on checksum, download, Ansible, or application health failure. Validate that ASG ELB health checks replace failed instances as intended in AWS before production use.

## Controller deployment and rollback

Select only the intended environment and transfer bucket:

```bash
export DEPLOY_ENV=dev
export ANSIBLE_SSM_TRANSFER_BUCKET=APPROVED_SSM_TRANSFER_BUCKET
ansible-inventory --graph
ansible-playbook playbooks/deploy.yml
ansible-playbook playbooks/verify.yml
```

The inventory filters `Project=aws-iac-platform`, exact `Environment`, and `instance-state-name=running`. `ansible_connection` is `amazon.aws.aws_ssm`; there is no SSH fallback. Keep application runtime secrets in Secrets Manager (or a separately designed SSM parameter integration), pass only the secret identifier, and scope `GetSecretValue` to its ARN. Never put secret values in tfvars, Terraform outputs, user data, release artifacts, or command-line arguments. Use Ansible `no_log` for retrieval and any task consuming secret variables. Terraform state can contain infrastructure metadata and must retain its backend encryption/access controls.

When `enable_cloudwatch_logs=true`, Terraform creates app/bootstrap/deployment groups and grants the instance role only stream write/describe access to those groups. Docker ships application stdout/stderr with the AWS `awslogs` driver; the CloudWatch Agent ships `/var/log/user-data.log` and the sanitized deployment event file. Application code must not write secret values or sensitive request data to stdout/stderr. `enable_host_metrics=true` installs the Agent for memory and root filesystem usage at 60-second intervals with only the instance ID dimension. Both options default off because AWS ingestion and custom metrics cost money. `enable_cloudwatch_logs` and `enable_host_metrics` must be passed identically to bootstrap and controller deployments; the real AWS workflow reads them from the same protected Terraform input map. The Agent package and endpoints require NAT or pre-provisioned package/network access; no-NAT deployments need a mirror and CloudWatch/EC2 connectivity. Logs are not verified by Floci.

Terraform owns desired image/artifact references; Ansible applies the same roles to existing instances serially and checks local application readiness. Roll back by selecting the previous immutable image and artifact key/checksum, then using the normal reviewed Terraform deployment/ASG refresh procedure. Do not use mutable `latest` tags. Blue/green deployment remains deferred.

DeployLab settings are passed as non-secret strings: `PORT=80`, `APP_ENV`, `AWS_REGION`, `LOG_LEVEL=info`, `ENABLE_EXPERIMENTS=false`, `APP_VERSION=v0.0.0-sha.<source_commit>`, full `GIT_SHA`, and `IMAGE_DIGEST=sha256:<digest>`. `APP_VERSION` and `GIT_SHA` match the protected DeployLab release evidence; `IMAGE_DIGEST` is the suffix of the manifest's full ECR digest. `BUILD_TIME` remains the trusted value baked into the image. Terraform does not store or emit runtime secret values. Existing Secrets Manager JSON retrieval remains `no_log` and may be used for separately approved experiment secrets.

DeployLab already accepts validated `EC2_INSTANCE_ID`; runtime identity gives that value precedence over optional container metadata discovery. The host passes only validated `AWS_REGION`, `AVAILABILITY_ZONE` and `EC2_INSTANCE_ID`. Missing or malformed optional metadata is omitted; verification expects the same values or null. A valid discovered region must match the selected deployment region. No upstream application change is needed.

`playbooks/verify.yml` requires HTTP 200 from `/`, `/healthz`, and `/readyz`, then checks `/version` against the selected environment, release version, full source commit, and image digest. The protected workflow supplies the map from Terraform output to both deploy and verify playbooks. ASG bootstrap runs the same application role with the same Terraform-derived map. These canonical Ansible host/IMDS tasks remain AWS-path checks; the accepted Floci DeployLab guest uses a separate native startup adapter.

## Floci verification boundary

With `floci_mode=true` and no selected release, Terraform preserves the direct Nginx fallback. The selected dev DeployLab path starts the immutable image as a non-root EC2 backing guest, without Docker/systemd/instance profile. Its isolated and persistent ASG/ALB deployment/rollback acceptance is recorded in [the sanitized summary](../docs/floci-acceptance.md). That acceptance did not run these canonical Ansible plays: they use become, host packages/services, Docker modules and AWS SSM inventory, which are incompatible with the unprivileged application guest. Do not point AWS inventory at Floci, add nested Docker or grant root/capabilities to make them pass.

Controller verification is implemented in `playbooks/verify-floci.yml` and the `floci_verify` role. It discovers ASG-managed instances through explicit Floci describe APIs and verifies immutable image/release identity, healthy target registration and all five actual ALB endpoints. Explicitly authorized host SSH performs read-only Docker inspection and non-root log/process reads; no guest SSH or remotely exposed Docker socket is required. Bounded logs are sanitized on the host before transport, and a private machine-readable acceptance report records failure codes. See [inputs, execution and diagnostic limits](roles/floci_verify/README.md).

One live read-only run passed on 2026-12-16: `ok=3 changed=0 failed=0`, final A/template v6, five HTTP 200 responses and 40 sanitized log events. The later AWS dev exercise separately verified canonical SSM/Docker/bootstrap/artifact transfer and repeat deployment without application container recreation. See [AWS evidence](../docs/aws-evidence.md).

Release validation rejects missing or malformed digest/commit/version, inconsistent region/environment, and static per-instance placement before pulling an image. Runtime secrets cannot override release, placement or AWS credential fields. Identity equality is an application contract check; actual container IMDS/credential isolation still requires real AWS runtime verification.
