# main.tf - Infrastructure as Code (IaC) for Agent Deployment
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

variable "project_id" {
  type        = string
  description = "GCP Project ID"
  default     = "synthetic-agent-project"
}

variable "region" {
  type        = string
  description = "Deployment region"
  default     = "us-central1"
}

# 1. Secret Manager Configuration
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "GEMINI_API_KEY"
  replication {
    auto {}
  }
}

# 2. Service Account for Agent Runtime
resource "google_service_account" "agent_runner" {
  account_id   = "agent-runner-sa"
  display_name = "Agentic Service Account"
}

# 3. IAM Secret Accessor Binding
resource "google_secret_manager_secret_iam_member" "secret_accessor" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_runner.email}"
}

# 4. Cloud Run v2 Hosting the Multi-Agent Service
resource "google_cloud_run_v2_service" "agent_service" {
  name     = "mcp-multi-agent-service"
  location = var.region

  template {
    service_account = google_service_account.agent_runner.email
    containers {
      image = "gcr.io/${var.project_id}/mcp-weather-agent:latest"
      resources {
        limits = {
          cpu    = "1000m"
          memory = "1024Mi"
        }
      }
      env {
        name = "GEMINI_API_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.gemini_api_key.secret_id
            version = "latest"
          }
        }
      }
      env {
        name  = "GCP_PROJECT_ID"
        value = var.project_id
      }
    }
  }
}
