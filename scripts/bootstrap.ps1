<#
.SYNOPSIS
    Bootstraps Project 12 (n8n Server Health Monitor over SSH) on Windows 11 + Docker Desktop.
.DESCRIPTION
    Generates .env secrets if absent, creates an ephemeral Ed25519 SSH keypair in .runtime/ssh,
    starts the Docker Compose stack, imports credentials and Workflows 01-03 into n8n, and waits
    for all services to report healthy.
#>
[CmdletBinding()]
param(
    [ValidateSet('standalone', 'attach')]
    [string]$Mode = 'standalone'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

function Get-RandomHex {
    param([int]$ByteLength = 20)
    $bytes = New-Object byte[] $ByteLength
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

Write-Output "[bootstrap] Project 12: n8n Server Health Monitor over SSH (mode=$Mode)"

if (-not (Test-Path '.env')) {
    Write-Output '[bootstrap] Generating .env with cryptographically random secrets...'
    $envLines = @(
        'PROJECT_VERSION=1.0.0'
        'TZ=Asia/Manila'
        'POSTGRES_DB=sshmon'
        'POSTGRES_USER=sshmon_admin'
        "POSTGRES_PASSWORD=$(Get-RandomHex 20)"
        'GRAFANA_HOST_PORT=3004'
        'GRAFANA_ADMIN_USER=admin'
        "GRAFANA_ADMIN_PASSWORD=$(Get-RandomHex 16)"
        'MOCK_SINK_HOST_PORT=8102'
        "SSHMON_HMAC_SECRET=$(Get-RandomHex 32)"
        "SSHMON_API_TOKEN=$(Get-RandomHex 24)"
        'N8N_HOST_PORT=5682'
        "N8N_ENCRYPTION_KEY=$(Get-RandomHex 24)"
        'N8N_OWNER_EMAIL=admin@sshmon.local'
        "N8N_OWNER_PASSWORD=SshMon!$(Get-RandomHex 10)"
        'N8N_WEBHOOK_BASE=http://127.0.0.1:5682'
        'N8N_CONTAINER=sshmon-n8n'
        'CPU_WARN_PCT=75'
        'CPU_CRIT_PCT=85'
        'RAM_WARN_PCT=75'
        'RAM_CRIT_PCT=85'
        'DISK_WARN_PCT=80'
        'DISK_CRIT_PCT=85'
        'FLAP_CONSECUTIVE_BREACHES=2'
        'ALERT_COOLDOWN_SECONDS=300'
        'SAMPLE_RETENTION_DAYS=30'
    )
    Set-Content -Path '.env' -Value ($envLines -join [Environment]::NewLine) -Encoding utf8
}

$envMap = @{}
foreach ($line in Get-Content '.env') {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        $envMap[$Matches[1]] = $Matches[2].Trim()
    }
}

$sshDir = Join-Path $RootDir '.runtime/ssh'
if (-not (Test-Path $sshDir)) {
    New-Item -ItemType Directory -Path $sshDir -Force | Out-Null
}
$keyPath = Join-Path $sshDir 'id_ed25519'
if (-not (Test-Path $keyPath)) {
    Write-Output '[bootstrap] Generating ephemeral Ed25519 SSH keypair...'
    & ssh-keygen -t ed25519 -N '""' -C 'n8nmon@sshmon-fleet' -f $keyPath | Out-Null
}

if ($Mode -eq 'standalone') {
    & docker compose --profile standalone up -d --build
} else {
    & docker compose up -d --build
}

$mockPort = if ($envMap.ContainsKey('MOCK_SINK_HOST_PORT')) { $envMap['MOCK_SINK_HOST_PORT'] } else { '8102' }
$grafPort = if ($envMap.ContainsKey('GRAFANA_HOST_PORT')) { $envMap['GRAFANA_HOST_PORT'] } else { '3004' }
$n8nPort = if ($envMap.ContainsKey('N8N_HOST_PORT')) { $envMap['N8N_HOST_PORT'] } else { '5682' }
$n8nContainer = if ($envMap.ContainsKey('N8N_CONTAINER')) { $envMap['N8N_CONTAINER'] } else { 'sshmon-n8n' }

Write-Output '[bootstrap] Waiting for services to become healthy...'
for ($i = 0; $i -lt 40; $i++) {
    try {
        $h1 = Invoke-WebRequest -Uri "http://127.0.0.1:$mockPort/health" -TimeoutSec 2 -UseBasicParsing
        $h2 = Invoke-WebRequest -Uri "http://127.0.0.1:$grafPort/api/health" -TimeoutSec 2 -UseBasicParsing
        if ($h1.StatusCode -eq 200 -and $h2.StatusCode -eq 200) {
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}

if ($Mode -eq 'standalone') {
    # /healthz answers before the database migrations finish; /healthz/readiness does not.
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $ready = Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/healthz/readiness" -TimeoutSec 2 -UseBasicParsing
            if ($ready.StatusCode -eq 200) { break }
        } catch {
            Write-Verbose 'n8n is not ready yet.'
        }
        Start-Sleep -Seconds 2
    }
}

$privKey = Get-Content -Path $keyPath -Raw
$creds = @(
    @{
        id   = 'sshmon-pg-cred'
        name = 'SSHMon Postgres'
        type = 'postgres'
        data = @{
            host     = 'sshmon-postgres'
            database = $envMap['POSTGRES_DB']
            user     = $envMap['POSTGRES_USER']
            password = $envMap['POSTGRES_PASSWORD']
            port     = 5432
            ssl      = 'disable'
        }
    }
)
foreach ($hostName in @('ssh-web-01', 'ssh-api-02', 'ssh-db-03')) {
    $creds += @{
        id   = "sshmon-$hostName"
        name = "SSH $hostName (Ed25519)"
        type = 'sshPrivateKey'
        data = @{
            host       = $hostName
            port       = 22
            username   = 'n8nmon'
            privateKey = $privKey
            passphrase = ''
        }
    }
}

$credFile = Join-Path $RootDir '.runtime/n8n-credentials.json'
Set-Content -Path $credFile -Value ($creds | ConvertTo-Json -Depth 6) -Encoding utf8
& docker cp $credFile "${n8nContainer}:/tmp/sshmon-creds.json"
& docker exec -u node $n8nContainer n8n import:credentials --input=/tmp/sshmon-creds.json
& docker exec -u root $n8nContainer rm -f /tmp/sshmon-creds.json
Remove-Item -Path $credFile -Force

$wfFiles = @(
    'workflows/01-ssh-fleet-health-collector.json'
    'workflows/02-ssh-incident-diagnostics-and-ack.json'
    'workflows/03-ssh-monitor-watchdog.json'
)
foreach ($wf in $wfFiles) {
    $base = Split-Path -Leaf $wf
    & docker cp $wf "${n8nContainer}:/tmp/$base"
    & docker exec -u node $n8nContainer n8n import:workflow --input="/tmp/$base"
    & docker exec -u root $n8nContainer rm -f "/tmp/$base"
}

foreach ($wfId in @('sshmon-wf-01', 'sshmon-wf-02', 'sshmon-wf-03')) {
    & docker exec -u node $n8nContainer n8n publish:workflow --id=$wfId 2>$null
}

& docker restart $n8nContainer | Out-Null
Write-Output "[bootstrap] Ready! Fleet UI: http://127.0.0.1:$mockPort | Grafana: http://127.0.0.1:$grafPort/d/ssh-fleet-health | n8n: http://127.0.0.1:$n8nPort"
