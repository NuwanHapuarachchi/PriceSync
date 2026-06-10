variable "env" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }

variable "node_type" {
  type    = string
  default = "cache.t3.micro"
}

variable "engine_version" {
  type    = string
  default = "7.1"
}

variable "redis_port" {
  type    = number
  default = 6379
}

resource "aws_elasticache_subnet_group" "main" {
  name       = "pricesync-redis-${var.env}"
  subnet_ids = var.private_subnet_ids

  tags = { Name = "pricesync-redis-${var.env}" }
}

resource "aws_security_group" "redis" {
  name        = "pricesync-redis-${var.env}"
  description = "ElastiCache Redis for PriceSync ${var.env}"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = { Name = "pricesync-redis-${var.env}" }
}

resource "aws_elasticache_cluster" "main" {
  cluster_id           = "pricesync-${var.env}"
  engine               = "redis"
  engine_version       = var.engine_version
  node_type            = var.node_type
  num_cache_nodes      = 1
  port                 = var.redis_port
  parameter_group_name = "default.redis7"
  subnet_group_name    = aws_elasticache_subnet_group.main.name
  security_group_ids   = [aws_security_group.redis.id]

  tags = { Name = "pricesync-redis-${var.env}" }
}

output "primary_endpoint" {
  value = aws_elasticache_cluster.main.cache_nodes[0].address
}

output "port" {
  value = aws_elasticache_cluster.main.port
}

output "redis_url" {
  value = "redis://${aws_elasticache_cluster.main.cache_nodes[0].address}:${aws_elasticache_cluster.main.port}/0"
}

output "security_group_id" {
  value = aws_security_group.redis.id
}
