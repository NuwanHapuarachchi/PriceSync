terraform {
  required_version = ">= 1.8.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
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
  source             = "./modules/database"
  env                = var.env
  vpc_id             = module.networking.vpc_id
  private_subnet_ids = module.networking.private_subnet_ids
}

module "cache" {
  source             = "./modules/cache"
  env                = var.env
  vpc_id             = module.networking.vpc_id
  private_subnet_ids = module.networking.private_subnet_ids
}

module "compute" {
  source            = "./modules/compute"
  env               = var.env
  deployment_mode   = var.deployment_mode
  vpc_id            = module.networking.vpc_id
  public_subnet_id  = module.networking.public_subnet_ids[0]
  key_pair_name     = var.key_pair_name
  your_ip           = var.your_ip
  evidence_bucket   = module.storage.evidence_bucket_arn
  frontend_bucket   = module.storage.frontend_bucket_arn
}

module "cdn" {
  source                = "./modules/cdn"
  env                   = var.env
  frontend_bucket_name  = module.storage.frontend_bucket_name
  frontend_domain_name  = module.storage.frontend_website_endpoint
}
