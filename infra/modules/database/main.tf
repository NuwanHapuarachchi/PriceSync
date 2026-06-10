terraform {
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.0"
    }
  }
}

variable "env" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }

variable "instance_class" {
  type    = string
  default = "db.t3.micro"
}

variable "engine_version" {
  type    = string
  default = "15"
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
  type      = string
  default   = null
  sensitive = true
}

variable "allocated_storage" {
  type    = number
  default = 20
}

variable "backup_retention_period" {
  type    = number
  default = 7
}

variable "skip_final_snapshot" {
  type    = bool
  default = true
}

resource "random_password" "db" {
  count   = var.postgres_password == null ? 1 : 0
  length  = 32
  special = false
}

locals {
  postgres_password = coalesce(var.postgres_password, random_password.db[0].result)
}

resource "aws_db_subnet_group" "main" {
  name       = "pricesync-db-${var.env}"
  subnet_ids = var.private_subnet_ids

  tags = { Name = "pricesync-db-${var.env}" }
}

resource "aws_db_parameter_group" "main" {
  name   = "pricesync-pg15-${var.env}"
  family = "postgres15"

  parameter {
    name  = "log_connections"
    value = "1"
  }
}

resource "aws_security_group" "rds" {
  name        = "pricesync-rds-${var.env}"
  description = "RDS PostgreSQL for PriceSync ${var.env}"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "pricesync-rds-${var.env}" }
}

resource "aws_db_instance" "main" {
  identifier = "pricesync-${var.env}"

  engine         = "postgres"
  engine_version = var.engine_version
  instance_class = var.instance_class

  db_name  = var.postgres_db
  username = var.postgres_user
  password = local.postgres_password

  allocated_storage     = var.allocated_storage
  max_allocated_storage = var.allocated_storage * 2
  storage_type          = "gp3"
  storage_encrypted     = true

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.rds.id]
  parameter_group_name   = aws_db_parameter_group.main.name

  publicly_accessible     = false
  multi_az                = false
  backup_retention_period = var.backup_retention_period
  skip_final_snapshot     = var.skip_final_snapshot
  deletion_protection     = var.env == "prod"

  tags = { Name = "pricesync-${var.env}" }
}

output "endpoint" {
  value = aws_db_instance.main.address
}

output "port" {
  value = aws_db_instance.main.port
}

output "db_name" {
  value = aws_db_instance.main.db_name
}

output "username" {
  value = aws_db_instance.main.username
}

output "password" {
  value     = local.postgres_password
  sensitive = true
}

output "security_group_id" {
  value = aws_security_group.rds.id
}

output "connection_info" {
  value = {
    host = aws_db_instance.main.address
    port = aws_db_instance.main.port
    db   = aws_db_instance.main.db_name
    user = aws_db_instance.main.username
  }
}
