# outputs.tf
output "cloud_run_url" {
  value       = google_cloud_run_v2_service.agent_service.uri
  description = "The URL of the deployed MCP Multi-Agent Service"
}

output "service_account_email" {
  value       = google_service_account.agent_runner.email
  description = "The service account under which the agent executes"
}
