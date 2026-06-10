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
}

variable "your_ip" {
  type        = string
  description = "CIDR for SSH access"
  default     = "0.0.0.0/0"
}

variable "deployment_mode" {
  type        = string
  description = "mvp (EC2) or prod (ECS)"
  default     = "mvp"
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
  default = 7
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
