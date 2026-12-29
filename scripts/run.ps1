param([string]$Runtime = "../tmp/q35", [switch]$Evaluate, [switch]$ExtractTest, [switch]$RetrievalTest, [switch]$VectorTest, [switch]$Vectors, [switch]$Web, [switch]$OpenBrowser, [switch]$HoldoutTest, [switch]$E2ETest, [switch]$AblationTest)
$ErrorActionPreference="Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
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
        if ($OpenBrowser) { & ./.venv/Scripts/python.exe -X utf8 -m shiyi.webapp --open }
        else { & ./.venv/Scripts/python.exe -X utf8 -m shiyi.webapp }
    }
    elseif ($VectorTest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_vectors }
    elseif ($Vectors) { & ./.venv/Scripts/python.exe -X utf8 -m shiyi.agent --routing cascade }
    elseif ($E2ETest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_e2e }
    elseif ($RetrievalTest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_retrieval } elseif ($ExtractTest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_extraction } elseif ($Evaluate) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate } elseif ($HoldoutTest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_holdout } elseif ($AblationTest) { & ./.venv/Scripts/python.exe -X utf8 -m experiments.evaluate_ablation } else { & ./.venv/Scripts/python.exe -X utf8 -m shiyi.agent }
    if ($LASTEXITCODE -ne 0) { throw "Python failed" }
} finally {
    if ($started -and $server -and !$server.HasExited) { $server.Kill() }
}
