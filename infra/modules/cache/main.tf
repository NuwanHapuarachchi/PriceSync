variable "env" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }

output "redis_endpoint" {
  value = "redis.pricesync-${var.env}.local"
}
