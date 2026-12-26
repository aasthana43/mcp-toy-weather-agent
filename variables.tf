# variables.tf
variable "project_id" {
  type        = string
  description = "The Google Cloud Project ID"
  default     = "myproject-88512aj-labs"
}

variable "region" {
  type        = string
  description = "The deployment region"
  default     = "us-central1"
}

