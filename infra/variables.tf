variable "env" {
  type        = string
  description = "Environment name (dev, prod)"
  default     = "dev"
}

variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "key_pair_name" {
  type        = string
  description = "EC2 SSH key pair name for MVP"
}

variable "your_ip" {
  type        = string
  description = "CIDR for SSH access"
  default     = "0.0.0.0/0"
}

variable "deployment_mode" {
  type        = string
  description = "mvp (EC2) or prod (ECS)"
  default     = "mvp"
}
