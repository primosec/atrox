Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$VersionCheck = 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'
$PythonCandidates = @(
    @('py', '-3.14'),
    @('py', '-3.13'),
    @('py', '-3.12'),
    @('py', '-3.11'),
    @('py', '-3'),
    @('python'),
    @('python3')
)

function Write-AtroxError {
    param([string]$Message, [string[]]$Details = @())
    [Console]::Error.WriteLine("[erro] $Message")
    foreach ($Detail in $Details) {
        [Console]::Error.WriteLine("       $Detail")
    }
}

function Test-Administrator {
    $Identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $Principal = New-Object Security.Principal.WindowsPrincipal($Identity)
    return $Principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Test-PythonCandidate {
    param([string[]]$Candidate)
    if (-not (Get-Command $Candidate[0] -CommandType Application -ErrorAction SilentlyContinue)) {
        return $false
    }
    $Prefix = @($Candidate | Select-Object -Skip 1)
    try {
        & $Candidate[0] @Prefix -c $VersionCheck 2>$null | Out-Null
        return ($LASTEXITCODE -eq 0)
    }
    catch {
        return $false
    }
}

function Find-Python {
    foreach ($Candidate in $PythonCandidates) {
        if (Test-PythonCandidate -Candidate $Candidate) {
            return ,$Candidate
        }
    }
    return $null
}

if (Test-Administrator) {
    Write-AtroxError -Message 'O ATROX nunca é executado como Administrador.' -Details @(
        'Abra um terminal comum, sem elevação, e execute run.cmd novamente.'
    )
    exit 3
}

$Python = Find-Python
if ($null -eq $Python) {
    Write-AtroxError -Message 'Python 3.11 ou superior não encontrado.' -Details @(
        'Instale pelo site oficial (python.org) ou com: winget install Python.Python.3.13',
        'Marque a opção do Python Launcher (py) durante a instalação.'
    )
    exit 1
}

$env:ATROX_INVOCATION_DIR = (Get-Location).ProviderPath
Set-Location -LiteralPath $PSScriptRoot
$PythonPrefix = @($Python | Select-Object -Skip 1)
& $Python[0] @PythonPrefix -m installer @args
exit $LASTEXITCODE
