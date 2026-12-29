param([string]$Runtime = "../tmp/q35", [switch]$Evaluate, [switch]$ExtractTest, [switch]$RetrievalTest, [switch]$VectorTest, [switch]$Vectors, [switch]$Web, [switch]$OpenBrowser, [switch]$HoldoutTest, [switch]$E2ETest, [switch]$AblationTest)
$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
$runtimePath=(Resolve-Path $Runtime).Path
$server=$null
$started=$false
$status=$null
try { $status=Invoke-RestMethod http://127.0.0.1:18135/health -TimeoutSec 2 } catch { $status=$null }
try {
    if ($status.status -eq "ok") {
        Write-Host "已检测到 18135 端口的模型服务，直接复用。" -ForegroundColor DarkGray
    }
    else {
        $server=Start-Process -FilePath "$runtimePath/server/llama-server.exe" -WorkingDirectory $runtimePath -ArgumentList "-m model.gguf --alias qwen3.5-4b-q4_k_m --host 127.0.0.1 --port 18135 -c 8192 -t 6 -np 1 -ngl 99 --reasoning off" -WindowStyle Hidden -PassThru
        $started=$true
        for ($i=0; $i -lt 90; $i++) {
            Start-Sleep -Seconds 1
            if ($server.HasExited) { throw "Model failed to start" }
            try { $status=Invoke-RestMethod http://127.0.0.1:18135/health -TimeoutSec 2 } catch { continue }
            if ($status.status -eq "ok") { break }
        }
        if ($status.status -ne "ok") { throw "Model startup timeout" }
    }
    if ($Web) {
        if ($OpenBrowser) { & ./.venv/Scripts/python.exe -X utf8 webapp.py --open }
        else { & ./.venv/Scripts/python.exe -X utf8 webapp.py }
    }
    elseif ($VectorTest) { & ./.venv/Scripts/python.exe -X utf8 evaluate_vectors.py }
    elseif ($Vectors) { & ./.venv/Scripts/python.exe -X utf8 agent.py --routing cascade }
    elseif ($E2ETest) { & ./.venv/Scripts/python.exe -X utf8 evaluate_e2e.py }
    elseif ($RetrievalTest) { python -X utf8 evaluate_retrieval.py } elseif ($ExtractTest) { python -X utf8 evaluate_extraction.py } elseif ($Evaluate) { python -X utf8 evaluate.py } elseif ($HoldoutTest) { python -X utf8 evaluate_holdout.py } elseif ($AblationTest) { python -X utf8 evaluate_ablation.py } else { python -X utf8 agent.py }
    if ($LASTEXITCODE -ne 0) { throw "Python failed" }
} finally {
    if ($started -and $server -and !$server.HasExited) { $server.Kill() }
}
