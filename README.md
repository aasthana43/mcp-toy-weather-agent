# mcp-toy-weather-agent

A multi-agent Weather & Travel Advisory MCP service with Google Cloud Secret Manager integration, OpenTelemetry tracing, an automated golden-dataset evaluation suite (`eval.py`), and Terraform Infrastructure as Code (`terraform/`).

## Local Usage & Evaluation

```bash
pip install -r requirements.txt
python eval.py
```

- **MCP stdio mode** (default when `PORT` is unset): `python server.py`
- **HTTP mode** (used by Cloud Run when `PORT` is set): `PORT=8080 python server.py`
  - `GET /healthz` — service health check
  - `POST /orchestrate` — JSON body `{"city": "San Francisco", "session_id": "demo", "human_confirmed": false}`

## Infrastructure as Code (`terraform/`)

The Terraform configuration in `terraform/` provisions:
- Required GCP APIs (`artifactregistry.googleapis.com`, `iam.googleapis.com`, `run.googleapis.com`, `secretmanager.googleapis.com`)
- Artifact Registry Docker repository (`google_artifact_registry_repository`)
- Secret Manager secret for `GEMINI_API_KEY` (`google_secret_manager_secret`)
- Dedicated least-privilege runtime Service Account (`agent-runner-sa`) with `roles/secretmanager.secretAccessor`
- Cloud Run v2 service (`google_cloud_run_v2_service`) wired to Secret Manager and `/healthz` startup probes

### Deploy

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your GCP project_id

terraform init
terraform plan
terraform apply
```

Add a secret version for `GEMINI_API_KEY` and push the container image to the Artifact Registry repository printed by `terraform output artifact_registry_repository`.
