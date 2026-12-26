output "cloud_run_url" {
  value       = google_cloud_run_v2_service.agent_service.uri
  description = "The HTTPS endpoint of the deployed Cloud Run service"
}

output "service_account_email" {
  value       = google_service_account.agent_runner.email
  description = "Runtime service account email"
}

output "artifact_registry_repository" {
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.agent_repo.repository_id}"
  description = "Artifact Registry Docker repository path"
}

output "secret_id" {
  value       = google_secret_manager_secret.gemini_api_key.secret_id
  description = "Secret Manager secret ID for the Gemini API key"
}
