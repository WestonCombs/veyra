param([switch]$Apply, [string]$Recover, [switch]$ReplaceUnrecognizedTarget)
Set-StrictMode -Version Latest

$VeyraRepository = 'WestonCombs/veyra'

function Get-VeyraVersion([string]$Tag) {
    if ($Tag -cnotmatch '^v(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})$') {
        throw 'Expected a stable release tag in vMAJOR.MINOR.PATCH format.'
    }
    [version]$Tag.Substring(1)
}

function Get-VeyraAsset($Release) {
    if ($Release.draft -or $Release.prerelease) { throw 'Expected a published stable release.' }
    $version = Get-VeyraVersion $Release.tag_name
    $assets = @($Release.assets | Where-Object { $_.name -ceq 'Veyra.exe' })
    if ($assets.Count -ne 1) { throw 'Expected exactly one Veyra.exe asset.' }
    $asset = $assets[0]
    $expected = "https://github.com/$VeyraRepository/releases/download/$($Release.tag_name)/Veyra.exe"
    if ($asset.browser_download_url -cne $expected -or $asset.digest -cnotmatch '^sha256:[0-9a-f]{64}$' -or
        $asset.state -cne 'uploaded' -or $asset.size -lt 4096 -or $asset.size -gt 300MB) {
        throw 'Unexpected release asset URL, digest, state, or size.'
    }
    @{ Version = $version; Url = $expected; Hash = $asset.digest.Substring(7); Size = [long]$asset.size }
}

function Receive-VeyraFile($Client, [uri]$Uri, [string]$Path, [long]$MaxBytes, [string[]]$Hosts) {
    for ($step = 0; $step -lt 5; $step++) {
        if ($Uri.Scheme -cne 'https' -or $Uri.Port -ne 443 -or $Uri.UserInfo -or $Uri.Host -notin $Hosts) {
            throw 'Update redirected outside the allowed HTTPS origins.'
        }
        $response = $Client.GetAsync($Uri, [Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult()
        try {
            if ([int]$response.StatusCode -in @(301, 302, 303, 307, 308)) {
                if (-not $response.Headers.Location) { throw 'Redirect lacks a destination.' }
                $Uri = [uri]::new($Uri, $response.Headers.Location)
                continue
            }
            [void]$response.EnsureSuccessStatusCode()
            $cancel = [Threading.CancellationTokenSource]::new([TimeSpan]::FromMinutes(5))
            try {
                $stream = $response.Content.ReadAsStreamAsync().GetAwaiter().GetResult()
                $file = [IO.File]::Open($Path, [IO.FileMode]::CreateNew)
                try {
                    $buffer = [byte[]]::new(65536)
                    $total = 0L
                    while (($read = $stream.ReadAsync($buffer, 0, $buffer.Length, $cancel.Token).GetAwaiter().GetResult()) -gt 0) {
                        $total += $read
                        if ($total -gt $MaxBytes) { throw 'Release download exceeds its size limit.' }
                        $file.Write($buffer, 0, $read)
                    }
                    $file.Flush($true)
                } finally { $file.Dispose() }
            } finally { $cancel.Dispose() }
            return
        } finally { $response.Dispose() }
    }
    throw 'Too many update redirects.'
}

function Confirm-VeyraFile([string]$Path, $Asset) {
    if ((Get-Item -LiteralPath $Path).Length -ne $Asset.Size -or
        (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash -ine $Asset.Hash) {
        throw 'Downloaded file failed its size or SHA-256 check.'
    }
    $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($Path)
    if ($info.ProductName -cne 'Veyra' -or $info.OriginalFilename -cne 'Veyra.exe' -or
        (Get-VeyraVersion ('v' + $info.ProductVersion)) -ne $Asset.Version) {
        throw 'Executable product information does not match the release.'
    }
}

function Install-VeyraArtifact([string]$Staged, [string]$Target, [string]$Backup, $Asset) {
    Confirm-VeyraFile $Staged $Asset
    if (Get-Process -Name 'Veyra*' -ErrorAction SilentlyContinue) {
        throw 'Exit Veyra completely before applying an update.'
    }
    $oldHash = (Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash
    # Finish and validate a fallback before touching the installed executable.
    [IO.File]::Copy($Target, $Backup)
    $backupStream = [IO.File]::Open($Backup, 'Open', 'ReadWrite', 'None')
    try { $backupStream.Flush($true) } finally { $backupStream.Dispose() }
    if ((Get-FileHash -LiteralPath $Backup -Algorithm SHA256).Hash -ine $oldHash) {
        throw 'The prepared rollback file failed validation.'
    }
    try {
        [IO.File]::Replace($Staged, $Target, [NullString]::Value)
        Confirm-VeyraFile $Target $Asset
    } catch {
        if ([IO.File]::Exists($Backup)) {
            if ((Get-FileHash -LiteralPath $Backup -Algorithm SHA256).Hash -ine $oldHash) {
                throw "Rollback copy failed validation at $Backup"
            }
            if ([IO.File]::Exists($Target)) {
                [IO.File]::Replace($Backup, $Target, "$Backup.failed")
            } else {
                [IO.File]::Move($Backup, $Target)
            }
        }
        throw
    }
}

function Write-VeyraSwapRecord([string]$Path, [string]$Target, $Asset) {
    $record = @{
        Previous = (Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash
        Next = $Asset.Hash
    } | ConvertTo-Json -Compress
    $bytes = [Text.Encoding]::UTF8.GetBytes($record)
    $file = [IO.File]::Open($Path, 'CreateNew', 'Write', 'None')
    try {
        $file.Write($bytes, 0, $bytes.Length)
        $file.Flush($true)
    } finally { $file.Dispose() }
}

function Repair-VeyraSwap([string]$Target, [string]$Transaction, [switch]$ReplaceUnrecognizedTarget) {
    if (Get-Process -Name 'Veyra*' -ErrorAction SilentlyContinue) {
        throw 'Exit Veyra completely before recovery.'
    }
    $journal = Join-Path $Transaction 'swap.json'
    if (-not [IO.File]::Exists($journal)) {
        Write-Output 'No swap record. This transaction never reached replacement.'
        return
    }
    $record = Get-Content -LiteralPath $journal -Raw | ConvertFrom-Json -ErrorAction Stop
    if ($record.Previous -notmatch '^[0-9a-f]{64}$' -or $record.Next -notmatch '^[0-9a-f]{64}$') {
        throw 'The swap record is invalid. Preserve the files for manual recovery.'
    }
    if ([IO.File]::Exists($Target)) {
        $current = (Get-FileHash -LiteralPath $Target -Algorithm SHA256).Hash
        if ($current -in @($record.Previous, $record.Next)) {
            Write-Output 'The installed executable matches a complete pre-update or post-update version.'
            return
        }
        if (-not $ReplaceUnrecognizedTarget) {
            throw 'Existing executable is unrecognized. Recovery refused to overwrite it. Use -ReplaceUnrecognizedTarget only after verifying it is damaged.'
        }
    }
    $backup = Join-Path $Transaction 'previous.exe'
    if (-not [IO.File]::Exists($backup) -or
        (Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash -ine $record.Previous) {
        throw 'No verified rollback file. Preserve the transaction and restore a known-good release manually.'
    }
    $id = [guid]::NewGuid().ToString('N')
    $restore = Join-Path $Transaction "restore-$id.exe"
    [IO.File]::Copy($backup, $restore)
    if ((Get-FileHash -LiteralPath $restore -Algorithm SHA256).Hash -ine $record.Previous) {
        throw 'The copied rollback file failed validation.'
    }
    if ([IO.File]::Exists($Target)) {
        [IO.File]::Replace($restore, $Target, (Join-Path $Transaction "displaced-$id.exe"))
    } else {
        [IO.File]::Move($restore, $Target)
    }
    Write-Output 'Restored the verified previous Veyra executable.'
}

function Invoke-VeyraRecovery([string]$TransactionName, [switch]$ReplaceUnrecognizedTarget) {
    $ErrorActionPreference = 'Stop'
    if ($TransactionName -cnotmatch '^update-[0-9a-f]{32}$') {
        throw 'Pass the update transaction folder name, for example update- followed by 32 hex digits.'
    }
    $directory = Join-Path $env:LOCALAPPDATA 'Programs\Veyra'
    $transaction = Get-Item -LiteralPath (Join-Path $directory $TransactionName)
    if (-not $transaction.PSIsContainer -or ($transaction.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Expected a real update transaction directory.'
    }
    $lock = [IO.File]::Open((Join-Path $directory 'update.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    try {
        Repair-VeyraSwap (Join-Path $directory 'Veyra.exe') $transaction.FullName -ReplaceUnrecognizedTarget:$ReplaceUnrecognizedTarget
    } finally { $lock.Dispose() }
}

function Update-VeyraInstallation {
    $ErrorActionPreference = 'Stop'
    $directory = Join-Path $env:LOCALAPPDATA 'Programs\Veyra'
    $target = Join-Path $directory 'Veyra.exe'
    $lock = [IO.File]::Open((Join-Path $directory 'update.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    try {
        $current = [Diagnostics.FileVersionInfo]::GetVersionInfo($target)
        if ($current.ProductName -cne 'Veyra' -or $current.OriginalFilename -cne 'Veyra.exe') {
            throw 'Install the first versioned Veyra release at the permanent path before updating.'
        }
        $installed = Get-VeyraVersion ('v' + $current.ProductVersion)
        Add-Type -AssemblyName System.Net.Http
        $handler = [Net.Http.HttpClientHandler]::new()
        $handler.AllowAutoRedirect = $false
        $handler.UseCookies = $false
        $client = [Net.Http.HttpClient]::new($handler)
        try {
            $client.Timeout = [TimeSpan]::FromSeconds(30)
            $client.DefaultRequestHeaders.UserAgent.ParseAdd('Veyra-Updater/1')
            $transaction = Join-Path $directory ('update-' + [guid]::NewGuid().ToString('N'))
            [void][IO.Directory]::CreateDirectory($transaction)
            $metadata = Join-Path $transaction 'release.json'
            Receive-VeyraFile $client "https://api.github.com/repos/$VeyraRepository/releases/latest" $metadata 1MB @('api.github.com')
            $asset = Get-VeyraAsset (Get-Content -LiteralPath $metadata -Raw | ConvertFrom-Json)
            if ($asset.Version -le $installed) {
                Write-Output "Installed Veyra $installed is current or newer."
                return
            }
            $staged = Join-Path $transaction 'Veyra.exe'
            Receive-VeyraFile $client $asset.Url $staged $asset.Size @('github.com','release-assets.githubusercontent.com','objects.githubusercontent.com')
            $backup = Join-Path $transaction 'previous.exe'
            Confirm-VeyraFile $staged $asset
            Write-VeyraSwapRecord (Join-Path $transaction 'swap.json') $target $asset
            Install-VeyraArtifact $staged $target $backup $asset
            Write-Output "Updated Veyra to $($asset.Version). Restart it from $target. Rollback copy: $backup"
        } finally { $client.Dispose() }
    } finally { $lock.Dispose() }
}

if ($ReplaceUnrecognizedTarget -and -not $Recover) { throw '-ReplaceUnrecognizedTarget requires -Recover.' }
if ($Apply -and $Recover) { throw 'Use either -Apply or -Recover.' }
if ($Apply) { Update-VeyraInstallation }
if ($Recover) { Invoke-VeyraRecovery $Recover -ReplaceUnrecognizedTarget:$ReplaceUnrecognizedTarget }
