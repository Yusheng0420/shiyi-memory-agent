param([string]$Runtime = (Join-Path $PSScriptRoot "../../tmp/q35"))
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
New-Item -ItemType Directory -Force -Path $Runtime | Out-Null
function Get-CheckedArtifact([string]$Url,[string]$Name,[string]$Sha) {
    $path = Join-Path $Runtime $Name
    if (Test-Path -LiteralPath $path) {
        if ((Get-FileHash -LiteralPath $path).Hash -ne $Sha) { throw "Existing file has wrong SHA256: $Name" }
        return
    }
    Invoke-WebRequest -Uri $Url -OutFile "$path.part" -TimeoutSec 3600
    if ((Get-FileHash -LiteralPath "$path.part").Hash -ne $Sha) { throw "SHA256 mismatch: $Name" }
    Move-Item -LiteralPath "$path.part" -Destination $path
}
$base = "https://github.com/ggml-org/llama.cpp/releases/download/b13800"
$llama = "llama-b13800-bin-win-cuda-12.4-x64.zip"
$cuda = "cudart-llama-bin-win-cuda-12.4-x64.zip"
Get-CheckedArtifact "$base/$llama" $llama "3F5884AC5E8CCFA069A3CAC508A778CC1092BA14B6C00D972C48CB31CBCF2DB5"
Get-CheckedArtifact "$base/$cuda" $cuda "8C79A9B226DE4B3CACFD1F83D24F962D0773BE79F1E7B75C6AF4DED7E32AE1D6"
Get-CheckedArtifact "https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q4_K_M.gguf" "model.gguf" "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
$server = Join-Path $Runtime "server"
foreach ($zip in @($llama,$cuda)) {
    Expand-Archive -LiteralPath (Join-Path $Runtime $zip) -DestinationPath $server -Force
}
if (!(Test-Path (Join-Path $server "llama-server.exe"))) { throw "Missing llama-server.exe" }
Write-Output "Runtime ready: $Runtime"
