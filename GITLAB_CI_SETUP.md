# GitLab CI/CD Setup

This repository uses a manual-only GitLab pipeline. Pushes do not start CI.
When you click **Run pipeline**, choose `PLAN_TYPE` to run one path at a time:
`terraform apply`, `terraform destroy`, or `deploy`.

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
| `TF_VAR_key_pair_name` | Existing EC2 SSH key pair name. |
| `TF_VAR_your_ip` | Optional temporary admin CIDR for direct SSH/API debugging. Leave unset if your IP changes. |
| `TF_VAR_postgres_password` | Optional RDS password. If omitted, Terraform generates one and stores it in state. |
| `DEPLOY_ENV` | Environment/state name, defaults to `dev`. |
| `PLAN_TYPE` | Manual run selector: `terraform apply`, `terraform destroy`, or `deploy`. |

Pipeline variables shown on **Run pipeline**:

| Variable | Purpose |
|---|---|
| `PLAN_TYPE` | Manual run selector: `terraform apply`, `terraform destroy`, or `deploy`. |
| `DEPLOY_ENV` | Environment/state name, defaults to `dev`. |
| `DEPLOY_INSTANCE_ID` | EC2 instance ID for `PLAN_TYPE=deploy`. Get it from Terraform output `app_instance_id`. |
| `DEPLOY_REPO_URL` | Repo URL the EC2 host pulls, defaults to this GitLab repo. |
| `DEPLOY_PATH` | Repo path on server, defaults to `/home/ec2-user/proxymaze`. |

Stored CI/CD variables for deploy:

| Variable | Purpose |
|---|---|
| `AWS_ACCESS_KEY_ID` | AWS key used by SSM deploy. Mark masked/protected. |
| `AWS_SECRET_ACCESS_KEY` | AWS secret used by SSM deploy. Mark masked/protected. |

Deploy uses AWS Systems Manager, not SSH. No changing personal IP or inbound
port 22 rule is required.

## Pipeline jobs

- `PLAN_TYPE=terraform apply`: runs `terraform_validate` and `terraform_apply`.
- `PLAN_TYPE=terraform destroy`: runs `terraform_validate` and `terraform_destroy`.
- `PLAN_TYPE=deploy`: runs `docker_build` and `deploy_mvp`.

## Terraform state

The pipeline uses GitLab's managed Terraform state backend:

```text
${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/terraform/state/${DEPLOY_ENV}
```

The committed [infra/backend.tf](infra/backend.tf) file declares an empty
Terraform HTTP backend. CI passes the GitLab state endpoint through Terraform's
standard `TF_HTTP_*` backend variables, so the Terraform jobs only need to run
`terraform init`.

`DEPLOY_ENV` is used as the state name, so `dev` and `prod` can have separate
states.

The pipeline does not upload a separate `.tfstate` artifact. GitLab's managed
Terraform state is the source of truth.

## Running apply, destroy, or deploy

1. Push this repo to GitLab.
2. Configure the variables above.
3. Open **Build > Pipelines > Run pipeline**.
4. Select the branch.
5. Set `PLAN_TYPE`.
6. Run the pipeline.

Use `PLAN_TYPE=terraform destroy` only when you intentionally want to delete the
AWS infrastructure.
