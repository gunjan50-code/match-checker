# Sets up the project if needed, asks for the Gemini key, then starts the app.
# Add -Evals to run the evals first.
param([switch]$Evals)

Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    python -m venv .venv
    & $python -m pip install -q -r requirements.txt
}

if (-not $env:GEMINI_API_KEY) {
    $secret = Read-Host "Paste your Gemini API key (it stays hidden) and press Enter" -AsSecureString
    $env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password.Trim()
}

if ($Evals) { & $python evals/run_evals.py }

$backend = Start-Process $python -ArgumentList "-m uvicorn api:app" -NoNewWindow -PassThru
try {
    Write-Host "Open http://localhost:8501 in your browser. Press Ctrl+C here to stop."
    & $python -m streamlit run app.py --server.headless true
}
finally {
    taskkill /PID $backend.Id /T /F | Out-Null
}
