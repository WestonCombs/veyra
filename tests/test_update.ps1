$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\Update Veyra.ps1')

function Assert-Rejected([scriptblock]$Action, [string]$Message) {
    try { & $Action } catch {
        if ($_.Exception.Message -like "*$Message*") { return }
        throw
    }
    throw "Expected rejection containing: $Message"
}
$release = [pscustomobject]@{
    tag_name = 'v1.1.0'; draft = $false; prerelease = $false
    assets = @([pscustomobject]@{
        name = 'Veyra.exe'; state = 'uploaded'; size = 5000
        digest = 'sha256:' + ('a' * 64)
        browser_download_url = 'https://github.com/WestonCombs/veyra/releases/download/v1.1.0/Veyra.exe'
    })
}
if ((Get-VeyraAsset $release).Version -ne [version]'1.1.0') { throw 'Version mismatch' }
$release.assets[0].browser_download_url += '?redirect=bad'
Assert-Rejected { Get-VeyraAsset $release } 'Unexpected release asset'
$release.tag_name = 'v1.01.0'
Assert-Rejected { Get-VeyraAsset $release } 'stable release tag'
Assert-Rejected { Receive-VeyraFile $null 'https://example.invalid/file' '' 10 @('github.com') } 'allowed HTTPS'

$dir = Join-Path ([IO.Path]::GetTempPath()) ('veyra-update-test-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($dir)
$target = Join-Path $dir 'Veyra.exe'
$staged = Join-Path $dir 'staged.exe'
$backup = Join-Path $dir 'previous.exe'
[IO.File]::WriteAllText($target, 'original')
[IO.File]::WriteAllText($staged, 'incomplete')
Assert-Rejected { Install-VeyraArtifact $staged $target $backup @{ Size = 5000; Hash = 'bad' } } 'size or SHA-256'
if ([IO.File]::ReadAllText($target) -ne 'original') { throw 'Partial download changed installed file' }

# Inject validation and process state. Exercise Windows File.Replace on disposable files.
function Confirm-VeyraFile($Path, $Asset) {
    if ($Path -eq $target -and $Asset.FailAfterReplace) { throw 'Simulated post-replace failure' }
}
function Get-Process { if ($script:running) { [pscustomobject]@{ Id = 1 } } }
$script:running = $true
Assert-Rejected { Install-VeyraArtifact $staged $target $backup @{} } 'Exit Veyra'
$script:running = $false
[IO.File]::WriteAllText($staged, 'new')
Assert-Rejected { Install-VeyraArtifact $staged $target $backup @{ FailAfterReplace = $true } } 'Simulated post-replace failure'
if ([IO.File]::ReadAllText($target) -ne 'original') { throw 'Rollback failed' }
[IO.File]::WriteAllText($staged, 'new')
Install-VeyraArtifact $staged $target $backup @{ FailAfterReplace = $false }
if ([IO.File]::ReadAllText($target) -ne 'new' -or [IO.File]::ReadAllText($backup) -ne 'original') {
    throw 'Atomic update or rollback copy failed'
}
Write-Output 'Release validation, interrupted download, running-app protection, replacement, and rollback passed.'
$recovery = Join-Path $dir 'interrupted'
[void][IO.Directory]::CreateDirectory($recovery)
$known = Join-Path $recovery 'previous.exe'
$journal = Join-Path $recovery 'swap.json'
[IO.File]::WriteAllText($target, 'original')
Repair-VeyraSwap $target $recovery
Write-VeyraSwapRecord $journal $target @{ Hash = (Get-FileHash -LiteralPath $backup -Algorithm SHA256).Hash }
Repair-VeyraSwap $target $recovery
if ([IO.File]::ReadAllText($target) -ne 'original') { throw 'Pre-replace recovery changed old executable' }
[IO.File]::Copy($target, $known)
[IO.File]::Move($target, (Join-Path $recovery 'simulated-removed.exe'))
Repair-VeyraSwap $target $recovery
if ([IO.File]::ReadAllText($target) -ne 'original') { throw 'Missing target recovery failed' }
[IO.File]::WriteAllText($target, 'later version')
Assert-Rejected { Repair-VeyraSwap $target $recovery } 'refused to overwrite'
if ([IO.File]::ReadAllText($target) -ne 'later version') { throw 'Stale recovery overwrote a newer executable' }
[IO.File]::WriteAllText($target, 'damaged')
Assert-Rejected { Repair-VeyraSwap $target $recovery } 'refused to overwrite'
Repair-VeyraSwap $target $recovery -ReplaceUnrecognizedTarget
if ([IO.File]::ReadAllText($target) -ne 'original') { throw 'Damaged target recovery failed' }
[IO.File]::WriteAllText($target, 'damaged')
[IO.File]::WriteAllText($known, 'wrong backup')
Assert-Rejected { Repair-VeyraSwap $target $recovery -ReplaceUnrecognizedTarget } 'No verified rollback'
if ([IO.File]::ReadAllText($target) -ne 'damaged') { throw 'Recovery replaced a file using an invalid backup' }
$post = Join-Path $recovery 'post.json'
[IO.File]::WriteAllText($target, 'old build')
[IO.File]::Copy($backup, $known, $true)
Write-VeyraSwapRecord $post $target @{Hash=(Get-FileHash -LiteralPath (Join-Path $dir 'previous.exe.failed') -Algorithm SHA256).Hash}
[IO.File]::Copy($post, $journal, $true)
[IO.File]::Copy((Join-Path $dir 'previous.exe.failed'), $target, $true)
$committed = (Get-FileHash -LiteralPath $target).Hash
Repair-VeyraSwap $target $recovery
if ((Get-FileHash -LiteralPath $target).Hash -ne $committed) { throw 'Recovery replaced a complete new executable' }
Write-Output 'Interrupted swap recovery passed.'
