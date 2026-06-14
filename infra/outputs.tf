output "api_url" {
  value = module.compute.api_endpoint
}

output "app_instance_id" {
  value = module.compute.instance_id
}

output "dashboard_url" {
  value = length(module.cdn) > 0 ? module.cdn[0].cloudfront_domain : "frontend-cdn-disabled-run-dashboard-locally"
}

output "evidence_bucket" {
  value = module.storage.evidence_bucket_name
}

output "rds_endpoint" {
  value = module.database.endpoint
}

output "rds_port" {
  value = module.database.port
}

output "redis_url" {
  value     = module.cache.redis_url
  sensitive = false
}

output "postgres_connection" {
  value = module.database.connection_info
}

output "postgres_password" {
  value     = module.database.password
  sensitive = true
}
