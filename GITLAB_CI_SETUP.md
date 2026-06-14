# GitLab CI/CD Setup

This repository can run tests, build Docker images, apply/destroy Terraform
infrastructure, deploy the MVP host, and keep encrypted Terraform state backups
from GitLab CI.

## GitLab remote

```bash
git remote set-url origin https://gitlab.com/NuwanHapuarachchi/proxymaze.git
git push -u origin main
```

## Required GitLab CI/CD variables

Set these under **Settings > CI/CD > Variables**.

| Variable | Purpose |
|---|---|
| `AWS_ACCESS_KEY_ID` | AWS key used by Terraform. Mark masked/protected. |
| `AWS_SECRET_ACCESS_KEY` | AWS secret used by Terraform. Mark masked/protected. |
| `AWS_DEFAULT_REGION` | AWS region, defaults to `ap-southeast-1`. |
| `TF_STATE_BACKUP_PASSWORD` | Password used to encrypt `.tfstate` backup artifacts. Mark masked/protected. |
| `TF_VAR_key_pair_name` | Existing EC2 SSH key pair name. |
| `TF_VAR_your_ip` | CIDR allowed to SSH, for example `203.0.113.10/32`. |
| `TF_VAR_postgres_password` | Optional RDS password. If omitted, Terraform generates one and stores it in state. |
| `DEPLOY_ENV` | Environment/state name, defaults to `dev`. |

Optional deploy variables for the `deploy_mvp` job:

| Variable | Purpose |
|---|---|
| `DEPLOY_HOST` | EC2 public DNS/IP. |
| `DEPLOY_USER` | SSH user, defaults to `ec2-user`. |
| `DEPLOY_PATH` | Repo path on server, defaults to `/home/ec2-user/proxymaze`. |
| `SSH_PRIVATE_KEY` | Private SSH key for deployment. Mark masked/protected. |

## Pipeline jobs

- `python_unit_tests`: runs backend unit tests.
- `dashboard_build`: builds the React dashboard.
- `docker_build`: builds and pushes API/worker images to GitLab Container Registry.
- `terraform_validate`: formats and validates Terraform.
- `terraform_plan`: creates a Terraform plan.
- `terraform_apply`: manual infra apply on the default branch.
- `deploy_mvp`: manual Docker Compose deployment to the EC2 MVP host.
- `terraform_destroy`: manual infra destroy on the default branch.
- `terraform_state_backup`: manual encrypted state backup.

## Terraform state

The pipeline uses GitLab's managed Terraform state backend:

```text
${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/terraform/state/${TF_STATE_NAME}
```

`TF_STATE_NAME` defaults to `DEPLOY_ENV`, so `dev` and `prod` can have separate
states.

State is sensitive because it can contain generated passwords and resource
metadata. The pipeline therefore does not upload raw `.tfstate`. After Terraform
jobs finish, it pulls the current state and encrypts it with:

```bash
openssl enc -aes-256-cbc -pbkdf2 -salt
```

The encrypted backup artifact is retained for 90 days.

## Running apply or destroy

1. Push this repo to GitLab.
2. Configure the variables above.
3. Run the pipeline on `main`.
4. Open the pipeline and manually run `terraform_plan`.
5. Manually run `terraform_apply` after reviewing the plan.
6. Use `terraform_destroy` only when you intentionally want to delete the AWS infrastructure.
