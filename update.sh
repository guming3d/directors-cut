#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'USAGE'
Usage: ./update.sh [--component backend|frontend|all] [--image-tag TAG] [--force] [--acr-build]
Rebuilds the requested images, pushes them to ACR, and updates the matching Azure Container Apps.
Refuses to update the backend while cloud jobs are running unless --force is given.
--acr-build builds the images in Azure Container Registry instead of with local Docker,
which is much faster on a slow connection (only the build context is uploaded).
USAGE
}

COMPONENT="all"
IMAGE_TAG_OVERRIDE=""
FORCE=0
ACR_BUILD=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --component)
      COMPONENT="$2"
      shift 2
      ;;
    --image-tag)
      IMAGE_TAG_OVERRIDE="$2"
      shift 2
      ;;
    --force)
      FORCE=1
      shift
      ;;
    --acr-build)
      ACR_BUILD=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 1
      ;;
  esac
done

if [[ "$COMPONENT" != "backend" && "$COMPONENT" != "frontend" && "$COMPONENT" != "all" ]]; then
  echo "--component must be backend, frontend, or all" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_FILE="$ROOT_DIR/.env"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "Missing $ENV_FILE. Run deploy.sh first." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a
# shellcheck source=deploy_lib.sh
source "$ROOT_DIR/deploy_lib.sh"

# Deployment-only override so a local LOG_LEVEL=DEBUG need not ship to Azure.
if [[ -n "${DEPLOY_LOG_LEVEL:-}" ]]; then
  LOG_LEVEL="$DEPLOY_LOG_LEVEL"
fi

required_vars=(
  AZURE_SUBSCRIPTION_ID
  AZURE_LOCATION
  AZURE_RESOURCE_GROUP
  AZURE_CONTAINER_REGISTRY
  AZURE_CONTAINERAPPS_ENVIRONMENT
  AZURE_CONTAINERAPPS_BACKEND
  AZURE_CONTAINERAPPS_FRONTEND
)
for var in "${required_vars[@]}"; do
  if [[ -z "${!var:-}" ]]; then
    echo "Missing $var in .env" >&2
    exit 1
  fi
done

command -v az >/dev/null || { echo "Azure CLI (az) is required." >&2; exit 1; }
if [[ "$ACR_BUILD" != "1" ]]; then
  command -v docker >/dev/null || { echo "Docker CLI is required (or pass --acr-build)." >&2; exit 1; }
fi

az account set --subscription "$AZURE_SUBSCRIPTION_ID"
az config set extension.use_dynamic_install=yes_without_prompt >/dev/null
if ! az extension add --name containerapp --upgrade >/dev/null; then
  # The upgrade check needs aka.ms; an installed extension is good enough when it is unreachable.
  az extension show --name containerapp >/dev/null 2>&1 || { echo "containerapp extension is missing and could not be installed." >&2; exit 1; }
  echo "Could not upgrade the containerapp extension; using the installed one." >&2
fi

if ! az containerapp env show --name "$AZURE_CONTAINERAPPS_ENVIRONMENT" --resource-group "$AZURE_RESOURCE_GROUP" >/dev/null 2>&1; then
  echo "Container Apps environment $AZURE_CONTAINERAPPS_ENVIRONMENT not found. Run deploy.sh first." >&2
  exit 1
fi

if [[ "$COMPONENT" != "frontend" && "$FORCE" != "1" ]]; then
  abort_if_cloud_jobs_running
fi

REGISTRY_SERVER="${AZURE_CONTAINER_REGISTRY}.azurecr.io"
if [[ "$ACR_BUILD" != "1" ]]; then
  az acr login --name "$AZURE_CONTAINER_REGISTRY" >/dev/null
fi
mirror_base_images
REGISTRY_USERNAME=$(az acr credential show --name "$AZURE_CONTAINER_REGISTRY" --query username -o tsv)
REGISTRY_PASSWORD=$(az acr credential show --name "$AZURE_CONTAINER_REGISTRY" --query passwords[0].value -o tsv)

IMAGE_TAG="${IMAGE_TAG_OVERRIDE:-$(git -C "$ROOT_DIR" rev-parse --short HEAD 2>/dev/null || date -u +%Y%m%d%H%M%S)}"
BACKEND_IMAGE="${REGISTRY_SERVER}/${AZURE_CONTAINERAPPS_BACKEND}:${IMAGE_TAG}"
FRONTEND_IMAGE="${REGISTRY_SERVER}/${AZURE_CONTAINERAPPS_FRONTEND}:${IMAGE_TAG}"

# Build an image and push it to ACR: with local Docker, or as an ACR build task.
# Usage: build_and_push_image IMAGE DOCKERFILE CONTEXT [--build-arg KEY=VALUE ...]
build_and_push_image() {
  local image="$1" dockerfile="$2" context="$3"
  shift 3
  if [[ "$ACR_BUILD" == "1" ]]; then
    az acr build \
      --registry "$AZURE_CONTAINER_REGISTRY" \
      --image "${image#"${REGISTRY_SERVER}/"}" \
      --file "$dockerfile" \
      "$@" \
      "$context"
  else
    DOCKER_BUILDKIT=1 docker build --file "$dockerfile" "$@" --tag "$image" "$context"
    docker push "$image"
  fi
}

update_backend() {
  if ! az containerapp show --name "$AZURE_CONTAINERAPPS_BACKEND" --resource-group "$AZURE_RESOURCE_GROUP" >/dev/null 2>&1; then
    echo "Backend container app $AZURE_CONTAINERAPPS_BACKEND not found. Run deploy.sh first." >&2
    exit 1
  fi
  if [[ -z "${AZURE_OPENAI_API_KEY:-}" ]]; then
    echo "AZURE_OPENAI_API_KEY must be present in .env to update the backend" >&2
    exit 1
  fi
  build_and_push_image "$BACKEND_IMAGE" "$ROOT_DIR/Dockerfile.backend" "$ROOT_DIR" \
    --build-arg "BASE_IMAGE=$BACKEND_BASE_IMAGE"

  BACKEND_SECRETS=("sora-openai-api-key=$AZURE_OPENAI_API_KEY")
  if [[ -n "${OPENAI_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("openai-api-key=$OPENAI_API_KEY")
  fi
  if [[ -n "${SORA_WORKFLOW_PASSWORD:-}" ]]; then
    BACKEND_SECRETS+=("sora-workflow-password=$SORA_WORKFLOW_PASSWORD")
  fi
  if [[ -n "${SORA_WORKFLOW_API_TOKEN:-}" ]]; then
    BACKEND_SECRETS+=("sora-workflow-api-token=$SORA_WORKFLOW_API_TOKEN")
  fi
  if [[ -n "${KLING_ACCESS_KEY:-}" ]]; then
    BACKEND_SECRETS+=("kling-access-key=$KLING_ACCESS_KEY")
  fi
  if [[ -n "${KLING_SECRET_KEY:-}" ]]; then
    BACKEND_SECRETS+=("kling-secret-key=$KLING_SECRET_KEY")
  fi
  if [[ -n "${KLING_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("kling-api-key=$KLING_API_KEY")
  fi
  if [[ -n "${AZURE_CONTENT_UNDERSTANDING_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("content-understanding-api-key=$AZURE_CONTENT_UNDERSTANDING_API_KEY")
  fi
  if [[ -n "${AZURE_SPEECH_KEY:-}" ]]; then
    BACKEND_SECRETS+=("azure-speech-key=$AZURE_SPEECH_KEY")
  fi
  if [[ -n "${AZURE_OPENAI_REASONING_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("reasoning-api-key=$AZURE_OPENAI_REASONING_API_KEY")
  fi
  if [[ -n "${FOUNDRY_GPT_IMAGE_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("foundry-image-api-key=$FOUNDRY_GPT_IMAGE_API_KEY")
  fi
  if [[ -n "${FOUNDRY_FAL_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("foundry-fal-api-key=$FOUNDRY_FAL_API_KEY")
  fi
  if [[ -n "${ARK_API_KEY:-}" ]]; then
    BACKEND_SECRETS+=("ark-api-key=$ARK_API_KEY")
  fi
  if [[ -n "${R2_ACCESS_KEY_ID:-}" ]]; then
    BACKEND_SECRETS+=("r2-access-key-id=$R2_ACCESS_KEY_ID")
  fi
  if [[ -n "${R2_SECRET_ACCESS_KEY:-}" ]]; then
    BACKEND_SECRETS+=("r2-secret-access-key=$R2_SECRET_ACCESS_KEY")
  fi
  if [[ -n "${JIMENG_ACCESS_KEY_ID:-}" ]]; then
    BACKEND_SECRETS+=("jimeng-access-key-id=$JIMENG_ACCESS_KEY_ID")
  fi
  if [[ -n "${JIMENG_SECRET_ACCESS_KEY:-}" ]]; then
    BACKEND_SECRETS+=("jimeng-secret-access-key=$JIMENG_SECRET_ACCESS_KEY")
  fi
  if [[ -n "${JIMENG_SECURITY_TOKEN:-}" ]]; then
    BACKEND_SECRETS+=("jimeng-security-token=$JIMENG_SECURITY_TOKEN")
  fi

  az containerapp secret set \
    --name "$AZURE_CONTAINERAPPS_BACKEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --secrets "${BACKEND_SECRETS[@]}" >/dev/null

  az containerapp registry set \
    --name "$AZURE_CONTAINERAPPS_BACKEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --server "$REGISTRY_SERVER" \
    --username "$REGISTRY_USERNAME" \
    --password "$REGISTRY_PASSWORD" >/dev/null

  az containerapp ingress update \
    --name "$AZURE_CONTAINERAPPS_BACKEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --type external \
    --target-port 8000 >/dev/null

  ensure_output_storage

  BACKEND_ENV_VARS=(
    "AZURE_OPENAI_API_KEY=secretref:sora-openai-api-key"
    "SORA_WORKFLOW_REQUIRE_AUTH=${SORA_WORKFLOW_REQUIRE_AUTH:-1}"
  )
  local -a optional_backend_envs=(
    AZURE_OPENAI_ENDPOINT
    AZURE_OPENAI_AUTH
    ENDPOINT_URL
    DEPLOYMENT_NAME
    AZURE_OPENAI_CHAT_DEPLOYMENT_NAME
    AZURE_OPENAI_RESPONSES_DEPLOYMENT_NAME
    AZURE_OPENAI_REASONING_ENDPOINT
    AZURE_OPENAI_REASONING_DEPLOYMENT
    AZURE_OPENAI_REASONING_EFFORT
    AZURE_OPENAI_RESPONSES_DEPLOYMENT
    FOUNDRY_GPT_IMAGE_ENDPOINT
    FOUNDRY_GPT_IMAGE_DEPLOYMENT
    AZURE_OPENAI_API_VERSION
    AZURE_CONTENT_UNDERSTANDING_ENDPOINT
    AZURE_CONTENT_UNDERSTANDING_API_VERSION
    AZURE_CONTENT_UNDERSTANDING_AUTH
    AZURE_CONTENT_UNDERSTANDING_ANALYZER_ID
    CONTENT_UNDERSTANDING_MAX_UPLOAD_MB
    CONTENT_UNDERSTANDING_POLL_INTERVAL
    CONTENT_UNDERSTANDING_POLL_TIMEOUT
    JSON_IMAGE_MAX_UPLOAD_MB
    SUBPROCESS_TIMEOUT_SECONDS
    SORA_WORKFLOW_ALLOWED_ORIGINS
    SORA_WORKFLOW_THREADS
    SORA_WORKFLOW_USERNAME
    VIDEO_DOWNLOAD_VARIANT
    SORA_WORKFLOW_ALLOWED_LANGUAGES
    SORA_WORKFLOW_MODE
    VIDEO_PROVIDER
    OUTPUT_STORAGE
    AZURE_STORAGE_ACCOUNT_URL
    OUTPUT_BLOB_CONTAINER
    OUTPUT_SYNC_INTERVAL_SECONDS
    SEEDANCE_MODEL
    SEEDANCE_GENERATE_AUDIO
    SEEDANCE_RESOLUTION
    SEEDANCE_IMAGE_ROLE
    SEEDANCE_POLL_INTERVAL
    SEEDANCE_POLL_TIMEOUT
    R2_ACCOUNT_ID
    R2_BUCKET
    R2_PUBLIC_BASE_URL
    R2_UPLOAD_PREFIX
    LOG_LEVEL
    KLING_API_BASE_URL
    KLING_TOKEN_TTL
    KLING_MODEL_NAME
    KLING_MODE
    KLING_SOUND
    JIMENG_API_BASE_URL
    JIMENG_REGION
    JIMENG_SERVICE
    JIMENG_POLL_INTERVAL
    JIMENG_POLL_TIMEOUT
    JIMENG_MAX_CONCURRENT_TASKS
    SORA_MAX_CONCURRENT_TASKS
    KLING_MAX_CONCURRENT_TASKS
    SEEDANCE_MAX_CONCURRENT_TASKS
    SEEDANCE_CREATE_MAX_RETRIES
    FOUNDRY_FAL_ENDPOINT
    REPRODUCE_VIDEO_PROVIDER
    FOUNDRY_FAL_AUTH
    FAL_GENERATE_AUDIO
    FAL_MINIMAX_PROMPT_EXPANSION
    FAL_MAX_CONCURRENT_TASKS
    FAL_CREATE_MAX_RETRIES
    FAL_POLL_INTERVAL
    FAL_POLL_TIMEOUT
    FAL_KLING_V3_PRO_DEPLOYMENT
    FAL_KLING_V3_PRO_DURATIONS
    FAL_LTX_2_5_PRO_DEPLOYMENT
    FAL_LTX_2_5_PRO_DURATIONS
    FAL_MINIMAX_H3_MAX_DEPLOYMENT
    FAL_MINIMAX_H3_MAX_DURATIONS
    FAL_MINIMAX_H3_MAX_TURBO_DEPLOYMENT
    FAL_MINIMAX_H3_MAX_TURBO_DURATIONS
    SORA_POLL_INTERVAL_MS
    JIMENG_SUBMIT_MAX_RETRIES
    KLING_CFG_SCALE
    KLING_POLL_INTERVAL
    KLING_POLL_TIMEOUT
    KLING_DOWNLOAD_CHUNK_SIZE
    KLING_CREATE_MAX_RETRIES
    KLING_CREATE_RETRY_BASE_DELAY
    KLING_CREATE_RETRY_MAX_DELAY
    KLING_CREATE_RETRY_JITTER
    AZURE_SPEECH_ENDPOINT
  )
  for var in "${optional_backend_envs[@]}"; do
    if [[ -n "${!var:-}" ]]; then
      BACKEND_ENV_VARS+=("$var=${!var}")
    fi
  done
  if [[ -n "${KLING_ACCESS_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("KLING_ACCESS_KEY=secretref:kling-access-key")
  fi
  if [[ -n "${KLING_SECRET_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("KLING_SECRET_KEY=secretref:kling-secret-key")
  fi
  if [[ -n "${KLING_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("KLING_API_KEY=secretref:kling-api-key")
  fi
  if [[ -n "${OPENAI_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("OPENAI_API_KEY=secretref:openai-api-key")
  fi
  if [[ -n "${SORA_WORKFLOW_PASSWORD:-}" ]]; then
    BACKEND_ENV_VARS+=("SORA_WORKFLOW_PASSWORD=secretref:sora-workflow-password")
  fi
  if [[ -n "${SORA_WORKFLOW_API_TOKEN:-}" ]]; then
    BACKEND_ENV_VARS+=("SORA_WORKFLOW_API_TOKEN=secretref:sora-workflow-api-token")
  fi
  if [[ -n "${AZURE_CONTENT_UNDERSTANDING_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("AZURE_CONTENT_UNDERSTANDING_API_KEY=secretref:content-understanding-api-key")
  fi
  if [[ -n "${AZURE_SPEECH_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("AZURE_SPEECH_KEY=secretref:azure-speech-key")
  fi
  if [[ -n "${AZURE_OPENAI_REASONING_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("AZURE_OPENAI_REASONING_API_KEY=secretref:reasoning-api-key")
  fi
  if [[ -n "${FOUNDRY_GPT_IMAGE_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("FOUNDRY_GPT_IMAGE_API_KEY=secretref:foundry-image-api-key")
  fi
  if [[ -n "${FOUNDRY_FAL_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("FOUNDRY_FAL_API_KEY=secretref:foundry-fal-api-key")
  fi
  if [[ -n "${ARK_API_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("ARK_API_KEY=secretref:ark-api-key")
  fi
  if [[ -n "${R2_ACCESS_KEY_ID:-}" ]]; then
    BACKEND_ENV_VARS+=("R2_ACCESS_KEY_ID=secretref:r2-access-key-id")
  fi
  if [[ -n "${R2_SECRET_ACCESS_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("R2_SECRET_ACCESS_KEY=secretref:r2-secret-access-key")
  fi
  if [[ -n "${JIMENG_ACCESS_KEY_ID:-}" ]]; then
    BACKEND_ENV_VARS+=("JIMENG_ACCESS_KEY_ID=secretref:jimeng-access-key-id")
  fi
  if [[ -n "${JIMENG_SECRET_ACCESS_KEY:-}" ]]; then
    BACKEND_ENV_VARS+=("JIMENG_SECRET_ACCESS_KEY=secretref:jimeng-secret-access-key")
  fi
  if [[ -n "${JIMENG_SECURITY_TOKEN:-}" ]]; then
    BACKEND_ENV_VARS+=("JIMENG_SECURITY_TOKEN=secretref:jimeng-security-token")
  fi

  ensure_backend_entra_access

  az containerapp update \
    --name "$AZURE_CONTAINERAPPS_BACKEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --image "$BACKEND_IMAGE" \
    --min-replicas 1 \
    --max-replicas 1 \
    --cpu 2.0 \
    --memory 4Gi \
    --set-env-vars "${BACKEND_ENV_VARS[@]}" >/dev/null
}

update_frontend() {
  if ! az containerapp show --name "$AZURE_CONTAINERAPPS_FRONTEND" --resource-group "$AZURE_RESOURCE_GROUP" >/dev/null 2>&1; then
    echo "Frontend container app $AZURE_CONTAINERAPPS_FRONTEND not found. Run deploy.sh first." >&2
    exit 1
  fi
  BACKEND_FQDN=$(az containerapp show --name "$AZURE_CONTAINERAPPS_BACKEND" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.fqdn -o tsv)
  FRONTEND_API_BASE_URL="${FRONTEND_API_BASE_URL:-https://${BACKEND_FQDN}}"
  build_and_push_image "$FRONTEND_IMAGE" "$ROOT_DIR/frontend/Dockerfile" "$ROOT_DIR/frontend" \
    --build-arg "BASE_IMAGE=$FRONTEND_BASE_IMAGE" \
    --build-arg "NEXT_PUBLIC_API_BASE_URL=$FRONTEND_API_BASE_URL"

  az containerapp registry set \
    --name "$AZURE_CONTAINERAPPS_FRONTEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --server "$REGISTRY_SERVER" \
    --username "$REGISTRY_USERNAME" \
    --password "$REGISTRY_PASSWORD" >/dev/null

  az containerapp ingress update \
    --name "$AZURE_CONTAINERAPPS_FRONTEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --type external \
    --target-port 3000 >/dev/null

  az containerapp update \
    --name "$AZURE_CONTAINERAPPS_FRONTEND" \
    --resource-group "$AZURE_RESOURCE_GROUP" \
    --image "$FRONTEND_IMAGE" \
    --min-replicas 1 \
    --max-replicas 2 \
    --cpu 1.0 \
    --memory 2Gi \
    --set-env-vars "NEXT_PUBLIC_API_BASE_URL=$FRONTEND_API_BASE_URL" >/dev/null

  if [[ -z "${SORA_WORKFLOW_ALLOWED_ORIGINS:-}" ]]; then
    FRONTEND_FQDN=$(az containerapp show --name "$AZURE_CONTAINERAPPS_FRONTEND" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.fqdn -o tsv)
    az containerapp update \
      --name "$AZURE_CONTAINERAPPS_BACKEND" \
      --resource-group "$AZURE_RESOURCE_GROUP" \
      --set-env-vars "SORA_WORKFLOW_ALLOWED_ORIGINS=https://${FRONTEND_FQDN}" >/dev/null
  fi
}

case "$COMPONENT" in
  backend)
    update_backend
    ;;
  frontend)
    update_frontend
    ;;
  all)
    update_backend
    update_frontend
    ;;
esac

BACKEND_FQDN=$(az containerapp show --name "$AZURE_CONTAINERAPPS_BACKEND" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.fqdn -o tsv)
FRONTEND_FQDN=$(az containerapp show --name "$AZURE_CONTAINERAPPS_FRONTEND" --resource-group "$AZURE_RESOURCE_GROUP" --query properties.configuration.ingress.fqdn -o tsv)

echo "Updated containers pushed with tag ${IMAGE_TAG}.\nBackend: https://${BACKEND_FQDN}\nFrontend: https://${FRONTEND_FQDN}" 
