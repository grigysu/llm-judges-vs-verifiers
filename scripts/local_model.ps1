# Starts one of our models on this PC with llama.cpp. Stop it with Ctrl+C.
#   .\scripts\local_model.ps1 gemma-12b
# The graphics card has room for one model at a time.
param(
    [Parameter(Mandatory)][ValidateSet("gemma-12b", "qwen-9b")][string]$Model,
    # The folder that holds llama.cpp\ and models\.
    [string]$From = (Join-Path $PSScriptRoot "..\..\agentic-teaching-bot"),
    [int]$Context = 32768
)
$file, $port = @{ "gemma-12b" = @("gemma-4-12b-it-qat-q4_0", 8091); "qwen-9b" = @("Qwen3.5-9B-UD-Q6_K_XL", 8092) }[$Model]
& "$From\llama.cpp\llama-server.exe" --model "$From\models\$file.gguf" --alias $file --ctx-size $Context `
    --n-gpu-layers 99 --parallel 1 --jinja --host 127.0.0.1 --port $port
