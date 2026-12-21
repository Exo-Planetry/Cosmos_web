# Start both COSMOS FastAPI backend (port 8000) and Vite frontend (port 5173).
$ErrorActionPreference = "Stop"

Write-Host "Starting COSMOS FastAPI backend on http://localhost:8000 ..." -ForegroundColor Cyan
$py = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
$backendArgs = if ($py -eq "py") { @("-3.11", "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000") } else { @("-m", "uvicorn", "app.main:app", "--reload", "--port", "8000") }
$backend = Start-Process -FilePath $py -ArgumentList $backendArgs -PassThru

try {
    Start-Sleep -Seconds 2
    Write-Host "Starting Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
    npm run dev --prefix frontend
}
finally {
    if ($backend -and -not $backend.HasExited) {
        Write-Host "Stopping FastAPI backend (PID $($backend.Id)) ..." -ForegroundColor Yellow
        Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    }
}
