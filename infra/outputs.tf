output "api_url" {
  value = module.compute.api_endpoint
}

output "dashboard_url" {
  value = module.cdn.cloudfront_domain
}

output "evidence_bucket" {
  value = module.storage.evidence_bucket_name
}
