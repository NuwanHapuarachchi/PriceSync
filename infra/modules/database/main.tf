variable "env" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }

# MVP: RDS stub — wire subnet group + instance in prod iteration
output "database_endpoint" {
  value = "postgres.pricesync-${var.env}.local"
}
