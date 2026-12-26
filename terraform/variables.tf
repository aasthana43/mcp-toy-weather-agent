variable "project_id" {
  type        = string
  description = "The target Google Cloud Project ID"
}

variable "region" {
  type        = string
  description = "The GCP deployment region"
  default     = "us-central1"
}

variable "service_name" {
  type        = string
  description = "Name of the Cloud Run v2 service"
  default     = "mcp-weather-agent"
}

variable "secret_id" {
  type        = string
  description = "Secret Manager secret ID storing the Gemini API key"
  default     = "GEMINI_API_KEY"
}

variable "artifact_repo_id" {
  type        = string
  description = "Artifact Registry Docker repository ID"
  default     = "mcp-weather-agent"
}

variable "container_image" {
  type        = string
  description = "Optional full container image URI override; defaults to the Artifact Registry image"
  default     = ""
}

variable "allow_unauthenticated" {
  type        = bool
  description = "Whether to allow unauthenticated invocations to the Cloud Run service"
  default     = false
}
