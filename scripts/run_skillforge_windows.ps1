param(
    [switch]$Full
)

$ErrorActionPreference = "Stop"
$Image = "ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest"
$RootDir = Split-Path -Parent $PSScriptRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "Docker Desktop is required on Windows. Install Docker Desktop and try again."
    exit 1
}

if ($Full) {
    Write-Host "==> Starting full SkillForge AI stack (UI + API) on http://localhost:8080 ..."
    Set-Location $RootDir
    Start-Process "http://localhost:8080"
    docker compose up --build
    exit $LASTEXITCODE
}

Write-Host "==> Pulling SkillForge AI Docker backend image from GHCR..."
docker pull $Image

Write-Host "==> Starting SkillForge AI Backend API on http://localhost:8000 ..."
Start-Process "http://localhost:8000/docs"
docker run --rm -it `
    -p 8000:8080 `
    -e PORT=8080 `
    -e ALLOWED_ORIGINS="*" `
    -e AI_ADVISOR_PROVIDER="local" `
    $Image
