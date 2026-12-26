# outputs.tf
output "cloud_run_url" {
  value       = google_cloud_run_v2_service.agent_service.uri
  description = "The public endpoint of the deployed agent"
}

output "service_account_email" {
  value       = google_service_account.agent_runner.email
  description = "Runtime service account"
}
