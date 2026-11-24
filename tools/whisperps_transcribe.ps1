param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [Parameter(Mandatory=$true)][string]$VideoPath,
    [Parameter(Mandatory=$true)][string]$OutputPath,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-z]{2,3}$')][string]$Language,
    [string]$ModuleManifest = ''
)
$ErrorActionPreference = 'Stop'
if ($ModuleManifest) {
    Import-Module -Name $ModuleManifest -DisableNameChecking -ErrorAction Stop
} else {
    Import-Module WhisperPS -DisableNameChecking -ErrorAction Stop
}
$model = Import-WhisperModel -Path $ModelPath
$result = Transcribe-File -Model $model -Path $VideoPath -Language $Language -Translate:$false
$result | Export-Text -Path $OutputPath
if (-not (Test-Path -LiteralPath $OutputPath -PathType Leaf)) {
    throw 'WhisperPS did not produce a transcript'
}
