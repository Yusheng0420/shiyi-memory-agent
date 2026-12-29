$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (!(Test-Path .venv/Scripts/python.exe)) {
    uv venv --python 3.13
    if ($LASTEXITCODE) { throw "Could not create Python environment" }
}
uv pip install --python .venv/Scripts/python.exe -r requirements-vectors.txt
if ($LASTEXITCODE) { throw "Dependency installation failed" }
New-Item -ItemType Directory -Force models/bge | Out-Null
$base = "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781"
function Get-VerifiedBgeFile($source, $name, $digest) {
    $path = Join-Path "models/bge" $name
    if ((Test-Path $path) -and ((Get-FileHash $path).Hash -eq $digest)) { return }
    Invoke-WebRequest "$base/$source" -OutFile "$path.part" -TimeoutSec 180
    if ((Get-FileHash "$path.part").Hash -ne $digest) { throw "Invalid checksum for $name" }
    Move-Item -LiteralPath "$path.part" -Destination $path -Force
}
Get-VerifiedBgeFile "onnx/model_quantized.onnx" "model.onnx" "15B717C382BCB518BA457B93EA6850EDE7F4F1CD8937454AA06972366CD19BCC"
Get-VerifiedBgeFile "tokenizer.json" "tokenizer.json" "48CEA5D44424912A6FD1EA647BF4FE50B55AB8B1E5879C3275F80E339E8FAE26"
