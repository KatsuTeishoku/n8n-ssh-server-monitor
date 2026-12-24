<#
.SYNOPSIS
    Verifies Project 12 (n8n Server Health Monitor over SSH) live stack on PowerShell 7.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RootDir = Split-Path -Parent $PSScriptRoot
Set-Location $RootDir

$envMap = @{}
if (Test-Path '.env') {
    foreach ($line in Get-Content '.env') {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            $envMap[$Matches[1]] = $Matches[2].Trim()
        }
    }
}

$mockPort = if ($envMap.ContainsKey('MOCK_SINK_HOST_PORT')) { $envMap['MOCK_SINK_HOST_PORT'] } else { '8102' }
$grafPort = if ($envMap.ContainsKey('GRAFANA_HOST_PORT')) { $envMap['GRAFANA_HOST_PORT'] } else { '3004' }
$n8nPort = if ($envMap.ContainsKey('N8N_HOST_PORT')) { $envMap['N8N_HOST_PORT'] } else { '5682' }
$apiToken = if ($envMap.ContainsKey('SSHMON_API_TOKEN')) { $envMap['SSHMON_API_TOKEN'] } else { '' }

$passed = 0
$failed = 0

function Test-Check {
    param(
        [string]$Label,
        [scriptblock]$Action
    )
    try {
        $result = & $Action
        if ($result) {
            Write-Output "  [PASS] $Label"
            $script:passed++
        } else {
            Write-Output "  [FAIL] $Label"
            $script:failed++
        }
    } catch {
        Write-Output "  [FAIL] $Label ($($_.Exception.Message))"
        $script:failed++
    }
}

Write-Output '=== Project 12 Live Verification (PowerShell 7) ==='

Test-Check 'Mock Alert Sink /health returns 200 OK' {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$mockPort/health" -TimeoutSec 5 -UseBasicParsing
    return ($r.StatusCode -eq 200)
}

Test-Check 'Grafana /api/health returns 200 OK' {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$grafPort/api/health" -TimeoutSec 5 -UseBasicParsing
    return ($r.StatusCode -eq 200)
}

Test-Check 'n8n /healthz returns 200 OK' {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$n8nPort/healthz" -TimeoutSec 5 -UseBasicParsing
    return ($r.StatusCode -eq 200)
}

Test-Check 'Workflow 01 live SSH fleet poll returns 3 healthy hosts' {
    $r = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$n8nPort/webhook/ssh-health-poll" -ContentType 'application/json' -Body '{}' -TimeoutSec 15
    return ($r.hosts_polled -eq 3 -and ($r.hosts | Where-Object { $_.ssh_ok -eq $true }).Count -eq 3)
}

Test-Check 'Workflow 02 rejects missing token with HTTP 401' {
    $statusCode = 0
    try {
        Invoke-WebRequest -Method Post -Uri "http://127.0.0.1:$n8nPort/webhook/ssh-incident-action" -ContentType 'application/json' -Body '{"action":"diagnose","host_id":"ssh-web-01"}' -TimeoutSec 10 -UseBasicParsing | Out-Null
    } catch {
        if ($_.Exception.Response) {
            $statusCode = [int]$_.Exception.Response.StatusCode
        }
    }
    return ($statusCode -eq 401)
}

Test-Check 'Workflow 02 captures live SSH diagnostic bundle with valid token' {
    $headers = @{ 'X-SSHMon-Token' = $apiToken }
    $r = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$n8nPort/webhook/ssh-incident-action" -Headers $headers -ContentType 'application/json' -Body '{"action":"diagnose","host_id":"ssh-web-01","requested_by":"verify.ps1"}' -TimeoutSec 15
    return ($r.host_id -eq 'ssh-web-01' -and $r.memory_summary -match 'total=')
}

Test-Check 'Workflow 03 watchdog returns status=ok' {
    $r = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$n8nPort/webhook/ssh-watchdog" -ContentType 'application/json' -Body '{}' -TimeoutSec 10
    return ($r.sink_healthy -eq $true -and $r.status -eq 'ok')
}

Write-Output "=== Summary: $passed passed, $failed failed ==="
if ($failed -gt 0) {
    exit 1
}
