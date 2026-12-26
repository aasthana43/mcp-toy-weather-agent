# variables.tf
variable "project_id" {
  type        = string
  description = "The target Google Cloud Project ID"
  default     = "synthetic-agent-project"
}

variable "region" {
  type        = string
  description = "The GCP deployment region"
  default     = "us-central1"
}
