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

locals {
  required_apis = toset([
    "artifactregistry.googleapis.com",
    "iam.googleapis.com",
    "run.googleapis.com",
    "secretmanager.googleapis.com",
  ])

  resolved_image = (
    var.container_image != ""
    ? var.container_image
    : "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_repo.repository_id}/${var.service_name}:latest"
  )
}

# 1. Enable required Google Cloud APIs
resource "google_project_service" "enabled_apis" {
  for_each = local.required_apis

  project            = var.project_id
  service            = each.value
  disable_on_destroy = false
}

# 2. Artifact Registry repository for container images
resource "google_artifact_registry_repository" "agent_repo" {
  location      = var.region
  repository_id = var.artifact_repo_id
  description   = "Docker repository for the MCP Toy Weather Agent"
  format        = "DOCKER"

  depends_on = [google_project_service.enabled_apis]
}

# 3. Secret Manager secret for Gemini API credentials
resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = var.secret_id

  replication {
    auto {}
  }

  depends_on = [google_project_service.enabled_apis]
}

# 4. Dedicated least-privilege Service Account for Cloud Run runtime
resource "google_service_account" "agent_runner" {
  account_id   = "agent-runner-sa"
  display_name = "MCP Weather Agent Service Account"

  depends_on = [google_project_service.enabled_apis]
}

# 5. Grant runtime Service Account access to the Gemini API key secret
resource "google_secret_manager_secret_iam_member" "secret_accessor" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.agent_runner.email}"
}

# 6. Cloud Run v2 Service hosting the agent
resource "google_cloud_run_v2_service" "agent_service" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.agent_runner.email

    containers {
      image = local.resolved_image

      ports {
        container_port = 8080
      }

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

      startup_probe {
        http_get {
          path = "/healthz"
        }
        initial_delay_seconds = 5
        period_seconds        = 10
        failure_threshold     = 3
      }
    }
  }

  depends_on = [
    google_project_service.enabled_apis,
    google_secret_manager_secret_iam_member.secret_accessor,
  ]
}

# 7. Optional public invoker binding (disabled by default for least privilege)
resource "google_cloud_run_v2_service_iam_member" "public_invoker" {
  count = var.allow_unauthenticated ? 1 : 0

  project  = var.project_id
  location = var.region
  name     = google_cloud_run_v2_service.agent_service.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}
