param(
    [ValidateSet("changed", "full")]
    [string]$Scope = "full"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Push-Location $RepoRoot

try {
    Write-Host "==> [1/5] Static verify ($Scope)"
    python scripts/static_verify.py
    if ($LASTEXITCODE -ne 0) {
        throw "static_verify.py failed with exit code $LASTEXITCODE"
    }

    Write-Host "==> [2/5] Blood tests"
    blood test
    if ($LASTEXITCODE -ne 0) {
        throw "blood test failed with exit code $LASTEXITCODE"
    }

    if ($Scope -eq "full") {
        Write-Host "==> [3/5] Static verifier unit tests"
        python -m unittest discover -s tests -p "test_*.py" -v
        if ($LASTEXITCODE -ne 0) {
            throw "unittest failed with exit code $LASTEXITCODE"
        }

        Write-Host "==> [4/5] Blood check and lint"
        blood check
        if ($LASTEXITCODE -ne 0) {
            throw "blood check failed with exit code $LASTEXITCODE"
        }
        blood lint
        if ($LASTEXITCODE -ne 0) {
            throw "blood lint failed with exit code $LASTEXITCODE"
        }

        Write-Host "==> [5/5] Blood native Windows build"
        New-Item -ItemType Directory -Force -Path "build" | Out-Null
        blood build adrenalina.main -o "build/adrenalina.exe"
        if ($LASTEXITCODE -ne 0) {
            throw "blood build failed with exit code $LASTEXITCODE"
        }
    }

    Write-Host "VERIFY OK ($Scope)"
    exit 0
}
finally {
    Pop-Location
}
