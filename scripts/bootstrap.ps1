param([switch]$Refresh, [switch]$Google)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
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
    Invoke-IndexPython -m spark_index.indexing.fetch @options
    Invoke-IndexPython -m spark_index.indexing.indexer
    Invoke-IndexPython -m spark_index.knowledge.registry
    Invoke-IndexPython -m spark_index.ml.history
    Invoke-IndexPython -m spark_index.ml.ranking
    if ($Google) {
        if (!(Test-Path .ydf\Scripts\python.exe)) { python -m venv .ydf }
        & .\.ydf\Scripts\python.exe -m pip install -r requirements-ydf.txt
        if ($LASTEXITCODE -ne 0) { throw 'Google YDF package installation failed' }
        Invoke-IndexPython -m spark_index.ml.learn --google
    } else {
        Invoke-IndexPython -m spark_index.ml.learn
    }
    Invoke-IndexPython -m spark_index.knowledge.intent
    Invoke-IndexPython -m spark_index.evaluation.check
    Invoke-IndexPython -m unittest -v tests.test_index
} finally {
    Pop-Location
}

