variable "env" {
  type        = string
  description = "Environment name (dev, prod)"
  default     = "dev"
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "key_pair_name" {
  type        = string
  description = "EC2 SSH key pair name for MVP"
  default     = "Tharusha"
}

variable "your_ip" {
  type        = string
  description = "Optional admin CIDR for direct SSH/API debugging. Leave null to keep ports 22 and 8000 closed."
  default     = null
}

variable "deployment_mode" {
  type        = string
  description = "mvp (EC2) or prod (ECS)"
  default     = "mvp"
}

variable "app_instance_type" {
  type        = string
  description = "EC2 instance type for the MVP backend host."
  default     = "c7i-flex.large"
}

variable "app_root_volume_size" {
  type        = number
  description = "Root EBS volume size in GiB for the MVP backend host."
  default     = 30
}

variable "enable_frontend_cdn" {
  type        = bool
  description = "Create CloudFront/S3 website CDN for the React dashboard. Disable when running frontend locally."
  default     = false
}

variable "postgres_db" {
  type    = string
  default = "pricesync"
}

variable "postgres_user" {
  type    = string
  default = "pricesync"
}

variable "postgres_password" {
  type        = string
  description = "RDS master password; leave null to auto-generate (stored in Terraform state)"
  default     = null
  sensitive   = true
}

variable "rds_instance_class" {
  type    = string
  default = "db.t3.micro"
}

variable "rds_engine_version" {
  type    = string
  default = "15"
}

variable "rds_backup_retention_period" {
  type    = number
  default = 0
}

variable "rds_skip_final_snapshot" {
  type    = bool
  default = true
}

variable "elasticache_node_type" {
  type    = string
  default = "cache.t3.micro"
}

variable "elasticache_engine_version" {
  type    = string
  default = "7.1"
}

# Torch Labs + app secrets. Supplied via infra/secrets.auto.tfvars, which is
# materialized from a GitLab CI/CD "File" variable — never committed. See
# infra/secrets.auto.tfvars.example for the expected format.
variable "torch_username" {
  type      = string
  sensitive = true
}
variable "torch_password" {
  type      = string
  sensitive = true
}
variable "torch_api_key" {
  type      = string
  sensitive = true
}
variable "torch_host_isp" { type = string }
variable "torch_port_isp" { type = string }
variable "torch_isp_username" {
  type      = string
  sensitive = true
}
variable "torch_isp_password" {
  type      = string
  sensitive = true
}
variable "secret_key" {
  type      = string
  sensitive = true
}
