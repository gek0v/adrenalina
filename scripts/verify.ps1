param(
    [ValidateSet("changed", "full")]
    [string]$Scope = "full"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $RepoRoot

try {
    Write-Host "==> [1/2] Static verify ($Scope)"
    python scripts/static_verify.py
    if ($LASTEXITCODE -ne 0) {
        throw "static_verify.py failed with exit code $LASTEXITCODE"
    }

    if ($Scope -eq "full") {
        Write-Host "==> [2/2] Static verifier unit tests"
        python -m unittest discover -s tests -p "test_*.py" -v
        if ($LASTEXITCODE -ne 0) {
            throw "unittest failed with exit code $LASTEXITCODE"
        }
    }

    Write-Host "VERIFY OK ($Scope)"
    exit 0
}
finally {
    Pop-Location
}
