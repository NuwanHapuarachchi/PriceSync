variable "env" { type = string }

resource "aws_s3_bucket" "frontend" {
  bucket        = "pricesync-dashboard-${var.env}"
  force_destroy = true
}

resource "aws_s3_bucket_website_configuration" "frontend" {
  bucket = aws_s3_bucket.frontend.id
  index_document { suffix = "index.html" }
  error_document { key = "index.html" }
}

resource "aws_s3_bucket" "evidence" {
  bucket        = "pricesync-evidence-${var.env}"
  force_destroy = true
}

resource "aws_s3_bucket_lifecycle_configuration" "evidence" {
  bucket = aws_s3_bucket.evidence.id
  rule {
    id     = "expire-old-evidence"
    status = "Enabled"
    filter { prefix = "screenshots/" }
    expiration { days = 90 }
  }
}

output "frontend_bucket_name" { value = aws_s3_bucket.frontend.bucket }
output "frontend_bucket_arn" { value = aws_s3_bucket.frontend.arn }
output "frontend_website_endpoint" {
  value = aws_s3_bucket_website_configuration.frontend.website_endpoint
}
output "evidence_bucket_name" { value = aws_s3_bucket.evidence.bucket }
output "evidence_bucket_arn" { value = aws_s3_bucket.evidence.arn }
