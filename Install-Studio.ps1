$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (!(Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Install uv first (see README).' }
    uv venv --allow-existing --python 3.13.13 .venv
    if ($LASTEXITCODE) { throw 'Python environment creation failed' }
    uv pip install --python .venv\Scripts\python.exe -e .
    if ($LASTEXITCODE) { throw 'Studio installation failed' }
} finally { Pop-Location }
