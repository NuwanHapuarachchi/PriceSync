variable "env" { type = string }
variable "deployment_mode" { type = string }
variable "vpc_id" { type = string }
variable "public_subnet_id" { type = string }
variable "key_pair_name" { type = string }
variable "your_ip" { type = string }
variable "evidence_bucket" { type = string }
variable "frontend_bucket" { type = string }

variable "postgres_host" { type = string }
variable "postgres_port" { type = number }
variable "postgres_db" { type = string }
variable "postgres_user" { type = string }
variable "postgres_password" {
  type      = string
  sensitive = true
}
variable "redis_url" { type = string }

resource "aws_security_group" "pricesync" {
  name   = "pricesync-sg-${var.env}"
  vpc_id = var.vpc_id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.your_ip]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_iam_role" "pricesync_ec2" {
  count = var.deployment_mode == "mvp" ? 1 : 0
  name  = "pricesync-ec2-role-${var.env}"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "s3_access" {
  count = var.deployment_mode == "mvp" ? 1 : 0
  name  = "pricesync-s3-policy-${var.env}"
  role  = aws_iam_role.pricesync_ec2[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"]
      Resource = ["${var.evidence_bucket}/*", "${var.frontend_bucket}/*"]
    }]
  })
}

resource "aws_iam_instance_profile" "pricesync" {
  count = var.deployment_mode == "mvp" ? 1 : 0
  name  = "pricesync-ec2-profile-${var.env}"
  role  = aws_iam_role.pricesync_ec2[0].name
}

data "aws_ami" "al2023" {
  most_recent = true
  owners      = ["amazon"]
  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

resource "aws_instance" "pricesync_mvp" {
  count                  = var.deployment_mode == "mvp" ? 1 : 0
  ami                    = data.aws_ami.al2023.id
  instance_type          = "t3.large"
  key_name               = var.key_pair_name
  vpc_security_group_ids = [aws_security_group.pricesync.id]
  subnet_id              = var.public_subnet_id
  iam_instance_profile   = aws_iam_instance_profile.pricesync[0].name

  user_data = templatefile("${path.module}/user-data.sh.tpl", {
    postgres_host     = var.postgres_host
    postgres_port     = var.postgres_port
    postgres_db       = var.postgres_db
    postgres_user     = var.postgres_user
    postgres_password = var.postgres_password
    redis_url         = var.redis_url
    environment       = var.env
  })

  user_data_replace_on_change = true

  tags = { Name = "pricesync-mvp-${var.env}" }
}

output "api_endpoint" {
  value = var.deployment_mode == "mvp" ? "http://${aws_instance.pricesync_mvp[0].public_ip}:8000" : "https://api.pricesync-${var.env}"
}

output "security_group_id" {
  value = aws_security_group.pricesync.id
}
