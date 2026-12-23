param([switch]$Refresh, [switch]$Google)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    function Invoke-IndexPython {
        & .\.venv\Scripts\python.exe @args
        if ($LASTEXITCODE -ne 0) { throw "Failed: python $args" }
    }
    if (!(Test-Path .venv\Scripts\python.exe)) {
        python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw "Python 3.12 required" }
    }
    Invoke-IndexPython -m pip install -r requirements.txt
    $options = @('--history')
    if ($Refresh) { $options += '--refresh' }
    Invoke-IndexPython fetch.py @options
    Invoke-IndexPython indexer.py
    Invoke-IndexPython registry.py
    Invoke-IndexPython history.py
    Invoke-IndexPython ranking.py
    if ($Google) {
        if (!(Test-Path .ydf\Scripts\python.exe)) { python -m venv .ydf }
        & .\.ydf\Scripts\python.exe -m pip install -r requirements-ydf.txt
        if ($LASTEXITCODE -ne 0) { throw 'Google YDF package installation failed' }
        Invoke-IndexPython learn.py --google
    } else {
        Invoke-IndexPython learn.py
    }
    Invoke-IndexPython intent.py
    Invoke-IndexPython check.py
    Invoke-IndexPython -m unittest -v test_index.py
} finally {
    Pop-Location
}

