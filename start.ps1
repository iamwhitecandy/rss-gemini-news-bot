$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

if (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonCommand = "py"
    $pythonArgs = @("-3")
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCommand = "python"
    $pythonArgs = @()
} else {
    throw "Python 3 not found. Install Python and try again."
}

if (-not (Test-Path ".venv")) {
    & $pythonCommand @pythonArgs -m venv .venv
}

$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Virtual environment was not created correctly."
}

& $venvPython -m pip install -r requirements.txt
& $venvPython main.py @args
