param(
    [Parameter(Mandatory=$true)][string]$ModelPath,
    [string]$ModuleManifest = '',
    [string]$Adapter = '',
    [ValidateSet('default','wave32','wave64')][string]$Shader = 'default',
    [ValidateSet('default','no_reshape','reshape')][string]$Matrix = 'default'
)
$ErrorActionPreference = 'Stop'
try {
    if ($ModuleManifest) {
        Import-Module -Name $ModuleManifest -DisableNameChecking -ErrorAction Stop
    } else {
        Import-Module WhisperPS -DisableNameChecking -ErrorAction Stop
    }
    $loadStart = [Diagnostics.Stopwatch]::StartNew()
    $options = @{ Path = $ModelPath }
    if ($Adapter) {
        if (@(Get-Adapters) -notcontains $Adapter) { throw 'GPU adapter is not available' }
        $options['Adapter'] = $Adapter
    }
    $flags = @()
    if ($Shader -eq 'wave32') { $flags += 'Wave32' }
    if ($Shader -eq 'wave64') { $flags += 'Wave64' }
    if ($Matrix -eq 'no_reshape') { $flags += 'NoReshapedMatMul' }
    if ($Matrix -eq 'reshape') { $flags += 'UseReshapedMatMul' }
    if ($flags.Count -gt 0) { $options['Flags'] = $flags -join ', ' }
    $model = Import-WhisperModel @options
    $loadStart.Stop()
    [Console]::Out.WriteLine(('{0}' -f (@{ ready=$true; load_ms=$loadStart.ElapsedMilliseconds; adapter=$Adapter } | ConvertTo-Json -Compress)))
    [Console]::Out.Flush()
    while ($null -ne ($line = [Console]::In.ReadLine())) {
        try {
            $request = $line | ConvertFrom-Json
            if ($request.action -eq 'exit') { break }
            if ($request.action -ne 'transcribe') { throw 'Unknown worker command' }
            $timer = [Diagnostics.Stopwatch]::StartNew()
            # Language belongs to this request, never the model or previous video.
            $language = [string]$request.language
            if ($language -cnotmatch '^[a-z]{2,3}$') { throw 'Missing or invalid detected language' }
            $result = Transcribe-File -Model $model -Path $request.video -Language $language -Translate:$false
            $result | Export-Text -Path $request.output
            $timer.Stop()
            [Console]::Out.WriteLine((@{ ok=$true; transcription_ms=$timer.ElapsedMilliseconds } | ConvertTo-Json -Compress))
        } catch {
            [Console]::Out.WriteLine((@{ ok=$false; error=($_.Exception.Message) } | ConvertTo-Json -Compress))
        }
        [Console]::Out.Flush()
    }
} catch {
    [Console]::Out.WriteLine((@{ ready=$false; error=($_.Exception.Message) } | ConvertTo-Json -Compress))
    [Console]::Out.Flush()
    exit 1
}
