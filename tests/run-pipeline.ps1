[CmdletBinding()]
param([string]$BrowserModules, [long]$ReplayArticleId, [switch]$Commons, [switch]$Workers, [switch]$KeepRunning,
      [int]$PortOffset = 0)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$required = 'PGPASSWORD','PIPELINE_ADMIN_USER','PIPELINE_ADMIN_PASSWORD','PIPELINE_USER_USER','PIPELINE_USER_PASSWORD'
foreach ($name in $required) {
    if (-not [Environment]::GetEnvironmentVariable($name)) { throw "Missing $name" }
}
$localPgPassword = $env:PGPASSWORD
$run = Join-Path $PSScriptRoot ('.runs/' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $run | Out-Null
$logs = Join-Path $run 'pipeline.log'
$result = Join-Path $run 'result.json'
$processes = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$minio = Get-Content -Raw (Join-Path $root 'minio-master/.env.local') | ConvertFrom-StringData
$content = Get-Content -Raw (Join-Path $root 'ContentProcessor/.env.local') | ConvertFrom-StringData
$env:CRAWLER_DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:5432/WebCrawlerDb?connect_timeout=5'
$env:DATABASE_URL = 'postgresql+psycopg://postgres@127.0.0.1:5432/factoryquiz?connect_timeout=5'
$env:CONTENT_DATABASE_URL = 'postgresql+psycopg://contentprocessor@127.0.0.1:5434/ContentProcessorDb?connect_timeout=5'
$backendPort, $crawlerPort, $contentPort, $frontendPort = 18000,18001,18002,15173 | ForEach-Object { $_ + $PortOffset }
$env:CONTENT_CRAWLER_URL = "http://127.0.0.1:$crawlerPort"
$env:WEB_CRAWLER_URL = $env:CONTENT_CRAWLER_URL
$env:CONTENT_PROCESSOR_URL = "http://127.0.0.1:$contentPort"
$env:PIPELINE_BACKEND_URL = "http://127.0.0.1:$backendPort"
$env:CRAWLER_S3_ACCESS_KEY = $minio.MINIO_ROOT_USER
$env:CRAWLER_S3_SECRET_KEY = $minio.MINIO_ROOT_PASSWORD
$env:CONTENT_S3_ACCESS_KEY = $minio.MINIO_ROOT_USER
$env:CONTENT_S3_SECRET_KEY = $minio.MINIO_ROOT_PASSWORD
$env:CRAWLER_QUEUE_PATH = Join-Path $run 'crawler.sqlite3'
$env:CRAWLER_DB_PATH = Join-Path $run 'crawler-state.sqlite3'
$env:CONTENT_QUEUE_PATH = Join-Path $run 'content.sqlite3'
$env:BACKEND_DRAFT_QUEUE_PATH = Join-Path $run 'backend.sqlite3'
$env:JWT_SECRET = (python -c 'import secrets; print(secrets.token_hex(48))')
$env:PYTHONIOENCODING = 'utf-8'
$env:PIPELINE_REPLAY_ARTICLE_ID = if ($ReplayArticleId -gt 0) { "$ReplayArticleId" } else { '' }
$completed = $false

function Run-Python([string]$Project, [string[]]$PythonArgs) {
    $directory = Join-Path $root $Project
    $env:PYTHONPATH = $directory
    Push-Location $directory
    try {
        & "$directory\.venv\Scripts\python.exe" @PythonArgs 2>&1 | Tee-Object -FilePath $logs -Append
        if ($LASTEXITCODE -ne 0) { throw "$Project failed. Logs: $logs" }
    } finally { Pop-Location }
}

function Start-Api([string]$Project, [int]$Port) {
    $directory = Join-Path $root $Project
    $env:PYTHONPATH = $directory
    $module = if ($Project -eq 'Backend') { 'app.presentation.main:app' } else { 'app.main:app' }
    $process = Start-Process -FilePath "$directory\.venv\Scripts\python.exe" -WorkingDirectory $directory -WindowStyle Hidden -PassThru `
        -ArgumentList '-m','uvicorn',$module,'--host','127.0.0.1','--port',"$Port" `
        -RedirectStandardOutput (Join-Path $run "$Project.out.log") -RedirectStandardError (Join-Path $run "$Project.err.log")
    $processes.Add($process)
    for ($i=0; $i -lt 25; $i++) {
        try {
            Invoke-RestMethod "http://127.0.0.1:$Port/openapi.json" -TimeoutSec 2 | Out-Null
            return
        } catch { Start-Sleep -Seconds 1 }
    }
    throw "$Project did not start. Logs: $run"
}

function Start-Worker([string]$Project, [string]$Module) {
    $directory = Join-Path $root $Project
    $env:PYTHONPATH = $directory
    $options = @{
        FilePath = Join-Path $directory '.venv/Scripts/huey_consumer.exe'
        WorkingDirectory = $directory
        WindowStyle = 'Hidden'
        PassThru = $true
        ArgumentList = $Module,'-w','1','-v'
        RedirectStandardOutput = Join-Path $run "$Project.worker.out.log"
        RedirectStandardError = Join-Path $run "$Project.worker.err.log"
    }
    $processes.Add((Start-Process @options))
}

try {
    docker compose -f (Join-Path $root 'minio-master/compose.local.yaml') up -d --no-build --wait --wait-timeout 45
    if ($LASTEXITCODE -ne 0) { throw 'MinIO did not start' }
    docker compose -f (Join-Path $root 'ContentProcessor/compose.yaml') up -d --wait --wait-timeout 45
    if ($LASTEXITCODE -ne 0) { throw 'ContentProcessor PostgreSQL did not start' }
    if (Get-NetTCPConnection -LocalPort $backendPort,$crawlerPort,$contentPort,$frontendPort -State Listen -ErrorAction SilentlyContinue) { throw 'A smoke test port is already in use' }

    $env:PGPASSWORD = $localPgPassword
    Run-Python WebCrawler @('-m','app.storage.database')
    Run-Python Backend @('-m','app.infrastructure.db_context')
    $crawlerQueue = $env:CRAWLER_QUEUE_PATH
    if ($Workers) {
        Run-Python WebCrawler @((Join-Path $PSScriptRoot 'live_workers.py'),'baseline',$run)
    } else {
        $env:CRAWLER_QUEUE_PATH = Join-Path $run 'crawler-api.sqlite3'
    }
    Start-Api WebCrawler $crawlerPort
    $env:CRAWLER_QUEUE_PATH = $crawlerQueue
    Start-Api Backend $backendPort
    if ($Workers) {
        Start-Worker WebCrawler app.tasks.huey
        Start-Worker Backend app.jobs.popular_drafts.huey
        Run-Python WebCrawler @((Join-Path $PSScriptRoot 'live_workers.py'),'crawl',$run)
    } elseif ($Commons) {
        Run-Python WebCrawler @((Join-Path $PSScriptRoot 'commons_pipeline.py'),'crawler',$result)
    } else {
        Run-Python WebCrawler @((Join-Path $PSScriptRoot 'live_pipeline.py'),'crawl',$result)
    }

    $env:PGPASSWORD = $content.POSTGRES_PASSWORD
    Run-Python ContentProcessor @('-m','app.database')
    Start-Api ContentProcessor $contentPort
    if ($Workers) {
        Start-Worker ContentProcessor app.tasks.huey
        Run-Python ContentProcessor @((Join-Path $PSScriptRoot 'live_workers.py'),'content',$run)
    } elseif ($Commons) {
        Run-Python ContentProcessor @((Join-Path $PSScriptRoot 'commons_pipeline.py'),'content',$result)
    } else {
        Run-Python ContentProcessor @((Join-Path $PSScriptRoot 'live_pipeline.py'),'normalize',$result)
    }
    $env:PGPASSWORD = $localPgPassword
    if ($Workers) {
        $env:PIPELINE_REPLAY_ARTICLE_ID = '1'
        foreach ($kind in 'salary','professions') {
            Run-Python Backend @((Join-Path $PSScriptRoot 'live_pipeline.py'),'backend',(Join-Path $run "$kind.json"))
        }
        Run-Python Backend @((Join-Path $PSScriptRoot 'commons_pipeline.py'),'backend',(Join-Path $run 'commons.json'))
    } elseif ($Commons) {
        Run-Python Backend @((Join-Path $PSScriptRoot 'commons_pipeline.py'),'backend',$result)
    } else {
        Run-Python Backend @((Join-Path $PSScriptRoot 'live_pipeline.py'),'backend',$result)
    }
    Run-Python Backend @((Join-Path $PSScriptRoot 'automatic_publication.py'))
    Run-Python Backend @((Join-Path $PSScriptRoot 'backend_crud.py'))
    Run-Python WebCrawler @((Join-Path $PSScriptRoot 'core_checks.py'),'crawler')
    Run-Python ContentProcessor @((Join-Path $PSScriptRoot 'core_checks.py'),'content')
    Run-Python Backend @((Join-Path $PSScriptRoot 'core_checks.py'),'backend')
    node (Join-Path $PSScriptRoot 'draft_storage.mjs') | Tee-Object -FilePath $logs -Append
    if ($LASTEXITCODE -ne 0) { throw "Draft storage test failed. Logs: $logs" }

    if ($BrowserModules) {
        $env:PIPELINE_BROWSER_MODULES = $BrowserModules
        $env:VITE_API_PROXY_TARGET = $env:PIPELINE_BACKEND_URL
        $env:PIPELINE_FRONTEND_URL = "http://127.0.0.1:$frontendPort"
        $directory = Join-Path $root 'frontend'
        $vite = Start-Process -FilePath (Get-Command node).Source -WorkingDirectory $directory -WindowStyle Hidden -PassThru `
            -ArgumentList 'node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',"$frontendPort",'--strictPort','--bypass-lock' `
            -RedirectStandardOutput (Join-Path $run 'frontend.out.log') -RedirectStandardError (Join-Path $run 'frontend.err.log')
        $processes.Add($vite)
        $ready = $false
        for ($i=0; $i -lt 25; $i++) {
            if ($vite.HasExited) { break }
            try {
                Invoke-WebRequest $env:PIPELINE_FRONTEND_URL -TimeoutSec 2 | Out-Null
                $ready = $true
                break
            } catch { Start-Sleep -Seconds 1 }
        }
        if (-not $ready) { throw "Frontend did not start. Logs: $run" }
        $checks = if ($Workers) {
            @(
                @{ Name = 'browser_pipeline.mjs'; Result = (Join-Path $run 'salary.json') }
                @{ Name = 'browser_pipeline.mjs'; Result = (Join-Path $run 'professions.json') }
                @{ Name = 'commons_browser.mjs'; Result = (Join-Path $run 'commons.json') }
            )
        } elseif ($Commons) {
            @{ Name = 'commons_browser.mjs'; Result = $result }
        } else {
            @{ Name = 'browser_pipeline.mjs'; Result = $result }
        }
        foreach ($check in $checks) {
            node (Join-Path $PSScriptRoot $check.Name) $check.Result 2>&1 | Tee-Object -FilePath $logs -Append
            if ($LASTEXITCODE -ne 0) { throw "Browser check failed. Logs: $logs" }
        }
    }
    if ($Workers) {
        Run-Python Backend @((Join-Path $PSScriptRoot 'live_workers.py'),'auto_publish',$run)
        if ($processes.Where({ $_.HasExited }).Count) { throw "A live process exited. Logs: $run" }
    }
    $completed = $true
    Write-Output "Pipeline passed. Logs: $run"
} finally {
    if ($KeepRunning -and $completed) {
        $processes.Id | Set-Content (Join-Path $run 'processes.txt')
    } else {
        foreach ($process in $processes) {
            if (-not $process.HasExited) { taskkill.exe /PID $process.Id /T /F | Out-Null }
        }
    }
    $env:PGPASSWORD = $localPgPassword
}
