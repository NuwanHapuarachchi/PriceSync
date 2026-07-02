terraform {
  required_version = ">= 1.8.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

module "networking" {
  source = "./modules/networking"
  env    = var.env
}

module "storage" {
  source = "./modules/storage"
  env    = var.env
}

module "database" {
  source                  = "./modules/database"
  env                     = var.env
  vpc_id                  = module.networking.vpc_id
  private_subnet_ids      = module.networking.private_subnet_ids
  instance_class          = var.rds_instance_class
  engine_version          = var.rds_engine_version
  postgres_db             = var.postgres_db
  postgres_user           = var.postgres_user
  postgres_password       = var.postgres_password
  backup_retention_period = var.rds_backup_retention_period
  skip_final_snapshot     = var.rds_skip_final_snapshot
}

module "cache" {
  source             = "./modules/cache"
  env                = var.env
  vpc_id             = module.networking.vpc_id
  private_subnet_ids = module.networking.private_subnet_ids
  node_type          = var.elasticache_node_type
  engine_version     = var.elasticache_engine_version
}

module "compute" {
  source            = "./modules/compute"
  env               = var.env
  deployment_mode   = var.deployment_mode
  instance_type     = var.app_instance_type
  root_volume_size  = var.app_root_volume_size
  vpc_id            = module.networking.vpc_id
  public_subnet_id  = module.networking.public_subnet_ids[0]
  key_pair_name     = var.key_pair_name
  your_ip           = var.your_ip
  evidence_bucket   = module.storage.evidence_bucket_arn
  frontend_bucket   = module.storage.frontend_bucket_arn
  postgres_host     = module.database.endpoint
  postgres_port     = module.database.port
  postgres_db       = module.database.db_name
  postgres_user     = module.database.username
  postgres_password = module.database.password
  redis_url         = module.cache.redis_url

  torch_username     = var.torch_username
  torch_password     = var.torch_password
  torch_api_key      = var.torch_api_key
  torch_host_isp     = var.torch_host_isp
  torch_port_isp     = var.torch_port_isp
  torch_isp_username = var.torch_isp_username
  torch_isp_password = var.torch_isp_password
  secret_key         = var.secret_key
}

resource "aws_security_group_rule" "rds_from_app" {
  type                     = "ingress"
  from_port                = 5432
  to_port                  = 5432
  protocol                 = "tcp"
  security_group_id        = module.database.security_group_id
  source_security_group_id = module.compute.security_group_id
  description              = "PostgreSQL from app EC2"
}

resource "aws_security_group_rule" "redis_from_app" {
  type                     = "ingress"
  from_port                = 6379
  to_port                  = 6379
  protocol                 = "tcp"
  security_group_id        = module.cache.security_group_id
  source_security_group_id = module.compute.security_group_id
  description              = "Redis from app EC2"
}

module "cdn" {
  count                = var.enable_frontend_cdn ? 1 : 0
  source               = "./modules/cdn"
  env                  = var.env
  frontend_bucket_name = module.storage.frontend_bucket_name
  frontend_domain_name = module.storage.frontend_website_endpoint
}
