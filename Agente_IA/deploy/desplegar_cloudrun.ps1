<#
.SYNOPSIS
  Despliega CompraTech en Google Cloud Run: servicio API (FastAPI + agentes) y servicio web (interfaz).

.DESCRIPTION
  Requisitos previos (una sola vez), ver deploy/README.md:
    1. gcloud auth login
    2. Crear el secreto con la clave del LLM (la clave no pasa por este script):
         gcloud secrets create groq-api-key --replication-policy=automatic
         Get-Content .\groq_key.txt | gcloud secrets versions add groq-api-key --data-file=-

.EXAMPLE
  .\deploy\desplegar_cloudrun.ps1 -ProjectId mi-proyecto -SupabaseUrl https://xxxx.supabase.co -SupabaseAnonKey eyJ...
#>
param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [string]$Region = "us-central1",
    [string]$Repo = "compratech",
    [string]$Tag = (Get-Date -Format "yyyyMMdd-HHmm"),
    [string]$GroqModel = "qwen/qwen3.8-27b",
    [string]$GroqSecret = "groq-api-key",
    [string]$SupabaseUrl = "",
    [string]$SupabaseAnonKey = "",
    # Opcional: nombre del secreto con la clave de ElevenLabs. Vacio = voz del navegador.
    [string]$ElevenLabsSecret = "",
    [string]$ElevenLabsVoiceId = "OTSj1sNdhDt4uHjiInem",
    # Opcional: dominio(s) extra de la interfaz, por ejemplo Hostinger (separados por coma).
    [string]$CorsOrigins = "",
    [switch]$AuthRequired
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

function Invoke-Gcloud {
    & gcloud @args
    if ($LASTEXITCODE -ne 0) { throw "Fallo: gcloud $($args -join ' ')" }
}

# Devuelve $true si el comando de gcloud termina bien, sin mostrar su salida.
function Test-Gcloud {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & gcloud @args 2>&1 | Out-Null
        return ($LASTEXITCODE -eq 0)
    } finally {
        $ErrorActionPreference = $previous
    }
}

Write-Host "==> Proyecto $ProjectId, region $Region, version $Tag"
Invoke-Gcloud config set project $ProjectId

Write-Host "==> Habilitando servicios de Google Cloud"
Invoke-Gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

if (-not (Test-Gcloud artifacts repositories describe $Repo --location $Region)) {
    Write-Host "==> Creando repositorio de imagenes $Repo"
    Invoke-Gcloud artifacts repositories create $Repo --repository-format docker --location $Region
}

if (-not (Test-Gcloud secrets describe $GroqSecret)) {
    throw "No existe el secreto '$GroqSecret' en Secret Manager. Crealo primero (ver deploy/README.md)."
}

# Cloud Run usa la cuenta de servicio de Compute por defecto; necesita leer el secreto.
$projectNumber = (& gcloud projects describe $ProjectId --format "value(projectNumber)").Trim()
$runAccount = "$projectNumber-compute@developer.gserviceaccount.com"
Invoke-Gcloud secrets add-iam-policy-binding $GroqSecret --member "serviceAccount:$runAccount" --role roles/secretmanager.secretAccessor --quiet | Out-Null
$apiSecrets = "GROQ_API_KEY=${GroqSecret}:latest"
if ($ElevenLabsSecret) {
    if (-not (Test-Gcloud secrets describe $ElevenLabsSecret)) {
        throw "No existe el secreto '$ElevenLabsSecret' en Secret Manager. Crealo primero (ver deploy/README.md)."
    }
    Invoke-Gcloud secrets add-iam-policy-binding $ElevenLabsSecret --member "serviceAccount:$runAccount" --role roles/secretmanager.secretAccessor --quiet | Out-Null
    $apiSecrets += ",ELEVENLABS_API_KEY=${ElevenLabsSecret}:latest"
}

Write-Host "==> Construyendo imagenes con Cloud Build"
Push-Location $root
try {
    Invoke-Gcloud builds submit . --config deploy/cloudbuild.yaml --substitutions "_REGION=$Region,_REPO=$Repo,_TAG=$Tag"
} finally {
    Pop-Location
}

$registry = "$Region-docker.pkg.dev/$ProjectId/$Repo"
$authFlag = if ($AuthRequired) { "true" } else { "false" }

# Se usa ^|^ como separador porque los valores pueden contener comas.
$apiEnv = "^|^AGENT_PROVIDER=groq|GROQ_MODEL=$GroqModel|SUPABASE_URL=$SupabaseUrl|SUPABASE_ANON_KEY=$SupabaseAnonKey|AUTH_REQUIRED=$authFlag|ELEVENLABS_VOICE_ID=$ElevenLabsVoiceId"
$ttsFlag = if ($ElevenLabsSecret) { "true" } else { "false" }

Write-Host "==> Desplegando API"
# max-instances=1: la memoria corta del agente vive en RAM. El historial de usuarios
# con sesion se recupera de Supabase, pero una sola instancia evita respuestas sin contexto.
Invoke-Gcloud run deploy compratech-api --image "$registry/api:$Tag" --region $Region --allow-unauthenticated --port 8080 --memory 1Gi --max-instances 1 --set-secrets $apiSecrets --set-env-vars $apiEnv
$apiUrl = (& gcloud run services describe compratech-api --region $Region --format "value(status.url)").Trim()

Write-Host "==> Desplegando interfaz web"
$webEnv = "^|^API_BASE_URL=$apiUrl|SUPABASE_URL=$SupabaseUrl|SUPABASE_ANON_KEY=$SupabaseAnonKey|AUTH_REQUIRED=$authFlag|TTS_ENABLED=$ttsFlag"
Invoke-Gcloud run deploy compratech-web --image "$registry/web:$Tag" --region $Region --allow-unauthenticated --port 8080 --memory 256Mi --set-env-vars $webEnv
$webUrl = (& gcloud run services describe compratech-web --region $Region --format "value(status.url)").Trim()

Write-Host "==> Permitiendo que la interfaz llame al API (CORS)"
Invoke-Gcloud run services update compratech-api --region $Region --update-env-vars "^|^CORS_ORIGINS=$(@($webUrl) + @($CorsOrigins -split ',' | Where-Object { $_.Trim() } | ForEach-Object { $_.Trim().TrimEnd('/') }) -join ',')"

Write-Host ""
Write-Host "Listo."
Write-Host "  Interfaz: $webUrl"
Write-Host "  API:      $apiUrl/docs"
if ($SupabaseUrl) {
    Write-Host ""
    Write-Host "Agrega $webUrl en Supabase -> Authentication -> URL Configuration (Site URL y Redirect URLs)."
}
