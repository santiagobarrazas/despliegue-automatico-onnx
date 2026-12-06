#!/usr/bin/env bash
# Configuracion inicial de GCP. Se corre una sola vez con una cuenta duena del proyecto.
set -euo pipefail
cd "$(dirname "$0")/.."

PROYECTO="${PROYECTO:-mlops-onnx-sjb}"
REGION="${REGION:-us-central1}"
BUCKET="${BUCKET:-mlops-onnx-sjb}"
REPO_GITHUB="${REPO_GITHUB:-santiagobarrazas/despliegue-automatico-onnx}"

NUMERO=$(gcloud projects describe "$PROYECTO" --format 'value(projectNumber)')
DEPLOYER="github-deployer@$PROYECTO.iam.gserviceaccount.com"
RUNTIME="mnist-runtime@$PROYECTO.iam.gserviceaccount.com"
POOL="projects/$NUMERO/locations/global/workloadIdentityPools/github"

gcloud config set project "$PROYECTO"
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  iamcredentials.googleapis.com sts.googleapis.com storage.googleapis.com

# Bucket con el modelo, los datos de prueba, las metricas y las predicciones.
gcloud storage buckets create "gs://$BUCKET" --location "$REGION" --uniform-bucket-level-access

# Repositorio de imagenes. La politica de limpieza mantiene el uso dentro del free tier.
gcloud artifacts repositories create modelos --repository-format docker --location "$REGION"
gcloud artifacts repositories set-cleanup-policies modelos --location "$REGION" \
  --policy config/limpieza_imagenes.json --no-dry-run

# github-deployer: la cuenta que usa GitHub Actions. mnist-runtime: la que usa el contenedor.
gcloud iam service-accounts create github-deployer --display-name "GitHub Actions"
gcloud iam service-accounts create mnist-runtime --display-name "Servicio MNIST en Cloud Run"
# Las cuentas nuevas tardan unos segundos en ser visibles para los permisos del bucket.
sleep 30

gcloud projects add-iam-policy-binding "$PROYECTO" --condition None \
  --member "serviceAccount:$DEPLOYER" --role roles/run.admin
gcloud artifacts repositories add-iam-policy-binding modelos --location "$REGION" \
  --member "serviceAccount:$DEPLOYER" --role roles/artifactregistry.writer
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$DEPLOYER" --role roles/storage.objectAdmin
gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$RUNTIME" --role roles/storage.objectUser
gcloud iam service-accounts add-iam-policy-binding "$RUNTIME" \
  --member "serviceAccount:$DEPLOYER" --role roles/iam.serviceAccountUser

# Workload Identity Federation: GitHub Actions entra sin llaves JSON, solo desde este repositorio.
gcloud iam workload-identity-pools create github --location global --display-name "GitHub Actions"
gcloud iam workload-identity-pools providers create-oidc github-oidc \
  --location global --workload-identity-pool github \
  --issuer-uri https://token.actions.githubusercontent.com \
  --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository" \
  --attribute-condition "assertion.repository == '$REPO_GITHUB'"
gcloud iam service-accounts add-iam-policy-binding "$DEPLOYER" \
  --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/$POOL/attribute.repository/$REPO_GITHUB"

echo "Variables del repositorio en GitHub (Settings > Secrets and variables > Actions > Variables):"
echo "GCP_PROJECT_ID=$PROYECTO"
echo "GCP_REGION=$REGION"
echo "GCS_BUCKET=$BUCKET"
echo "WIF_PROVIDER=$POOL/providers/github-oidc"
echo "DEPLOYER_SA=$DEPLOYER"
echo "RUNTIME_SA=$RUNTIME"
