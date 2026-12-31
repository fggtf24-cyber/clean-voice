# Publish both installers from the same commit, so /releases/latest always serves both platforms.
param([string]$NotesFile)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$ver = (Select-String -Path Cargo.toml -Pattern '^version = "(.+)"' | Select-Object -First 1).Matches[0].Groups[1].Value
if (git tag --list "v$ver") { throw "Tag v$ver already exists - bump the version in Cargo.toml first." }
if (git status --porcelain) { throw 'Uncommitted changes - commit them first.' }
$branch = git branch --show-current
if ($branch -notin @('main', 'macos-arm64')) { throw 'Use a branch with a macOS workflow.' }
if ($NotesFile -and !(Test-Path -LiteralPath $NotesFile -PathType Leaf)) { throw 'Missing release notes.' }
$sha = git rev-parse HEAD
$remoteHead = git ls-remote origin "refs/heads/$branch"
if ($LASTEXITCODE -or !$remoteHead -or ($remoteHead -split '\s+')[0] -ne $sha) {
    throw 'Publish this commit to GitHub before running the release script.'
}

cargo test --locked --release --lib
if ($LASTEXITCODE) { throw 'Windows tests failed' }
cargo xtask bundle clean_voice --release --locked --lib
if ($LASTEXITCODE) { throw 'Plugin build failed' }

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup 6 not found (winget install JRSoftware.InnoSetup)' }
& $iscc /Q "/DAppVersion=$ver" installer\clean_voice.iss
if ($LASTEXITCODE) { throw 'Installer build failed' }

$deadline = (Get-Date).AddMinutes(60)
do {
    $runs = gh run list --branch $branch --commit $sha --event push --json databaseId,status,conclusion,url,workflowName | ConvertFrom-Json |
        ForEach-Object { $_ } | Where-Object { $_.workflowName -eq 'macOS Apple Silicon' } | Select-Object -First 1
    if ($LASTEXITCODE) { throw 'Could not query macOS workflow' }
    if ($runs -and $runs[0].status -eq 'completed') { break }
    if ((Get-Date) -ge $deadline) { throw 'Timed out waiting for macOS build' }
    Write-Host "Waiting for macOS build of $sha"
    Start-Sleep -Seconds 20
} while ($true)
$run = $runs[0]
if ($run.conclusion -ne 'success') { throw "macOS build failed: $($run.url)" }
$mac = "CleanVoice-$ver-macOS-arm64.pkg"
$dir = "dist\mac-$($run.databaseId)-$([guid]::NewGuid().ToString('N'))"
gh run download $run.databaseId --name macos-arm64 --dir $dir
if ($LASTEXITCODE -or !(Test-Path -LiteralPath "$dir\$mac")) { throw 'Missing macOS package' }
if ((git rev-parse HEAD) -ne $sha -or (git status --porcelain)) { throw 'Source changed during build' }

# Permanent download URLs for the website alongside the versioned assets used by the updater.
$win = "CleanVoice-$ver-setup.exe"
Copy-Item "dist\$win" "dist\CleanVoice-Setup.exe" -Force
Copy-Item "$dir\$mac" "dist\CleanVoice-macOS-arm64.pkg" -Force
$notes = @('--generate-notes')
if ($NotesFile) { $notes = @('--notes-file', $NotesFile) }
gh release create "v$ver" "dist\$win" "dist\CleanVoice-Setup.exe" "$dir\$mac" "dist\CleanVoice-macOS-arm64.pkg" --target $sha --title "Clean Voice $ver" @notes
if ($LASTEXITCODE) { throw 'Release failed' }
git fetch origin "refs/tags/v${ver}:refs/tags/v${ver}"
Write-Host "Released v$ver"
