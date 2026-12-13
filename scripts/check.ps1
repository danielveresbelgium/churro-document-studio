Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    & .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
    if ($LASTEXITCODE) { throw 'Checks failed' }
} finally { Pop-Location }
