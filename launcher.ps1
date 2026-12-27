<#
.SYNOPSIS
  Steam launch wrapper: installs Legendary Upgrade (a Rayman Legends mod pack from GameBanana) once, then starts the game.
.DESCRIPTION
  Started by the bootstrap in Steam's launch options (see README), or by Legends Enhanced's version.dll. On the
  first launch it:
    1. fetches portable Python and 7-Zip (official, hash-pinned) into %LOCALAPPDATA%\RLMergedPack\tools,
    2. runs build.py (downloads the mods from GameBanana, patches them, writes one Rayman Control Panel mod per
       GameBanana mod, checks every file's SHA-256),
    3. adds those mods to the game's Rayman Control Panel mod library (<game>\.rcp_mods) and applies it: the original
       of every file a mod changes is kept in .rcp_mods\file_history, as Rayman Control Panel does it.
  The mods then show in Rayman Control Panel's Mod Loader and in the Legends Enhanced overlay's Mods tab, where each one can
  be turned off (its files go back to the originals) or on again.
  Later launches only compare file sizes/dates with the recorded state and go straight to the game. If they changed
  (Steam restored the files, or mods were changed in Rayman Control Panel), the library is checked and applied again
  if needed. Mods removed in Rayman Control Panel stay removed (until a newer pack version).
  -Uninstall removes the pack's mods from the library (original files back).
  RLPACK_PENDING (set by version.dll): a file of '<mod id>=0|1' lines from the Mods tab, applied before the game starts.
#>
param(
    [string]$GameCmd = '',     # testing: the command Steam would pass (normally read from the process command line)
    [switch]$NoLaunch,         # testing / version.dll: do everything except start the game
    [switch]$Uninstall,
    [switch]$ApplyOnly,        # version.dll: only apply RLPACK_PENDING (no pack install or check)
    [string]$Root = (Join-Path $env:LOCALAPPDATA 'RLMergedPack')   # state, tools, downloads
)
# version.dll (Legends Enhanced) runs this with -NoLaunch while it holds the game: it passes the game
# command in RLPACK_GAMECMD (no quoting trouble with -File arguments); RLPACK_ROOT is for tests.
if (-not $GameCmd -and $env:RLPACK_GAMECMD) { $GameCmd = $env:RLPACK_GAMECMD }
if ($env:RLPACK_ROOT) { $Root = $env:RLPACK_ROOT }
$Pending = $env:RLPACK_PENDING
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$LauncherVersion = '1.1.0'
$PackVersion = '1.12.0'            # the version tools\split_mods.py writes into pack.json
$PackId = "Legendary Upgrade $PackVersion (GameBanana-only, Rayman Control Panel mods)"
$PackMods = 'Compatibility', 'TitleScreen', 'ExclusiveCharacters', 'FixesImprovements', 'FixedAssets', 'PS4Assets'
$Here = $PSScriptRoot
# stock files of Steam v1.3.140380 (only to put back a full backup made by launcher 1.0.x)
$Files = [ordered]@{
    'Bundle_PC.ipk'            = 'eb803e7fcf24d4588b7fe9d6fc1f6d290af88630270d75be1a6c506870a55910'
    'persistentLoading_PC.ipk' = '84a7796b7db27c62a01e9b3f502fa847ada4a7676282f0c7fd11f98af08bbb27'
    'secure_fat.gf'            = '5b2abfb8fd700948467272389e91376c7e3d81a0e6df089c8d00be0f2c4c7a3c'
}
# files whose size/date say whether anything changed since the last check
$Watched = @('Bundle_PC.ipk', 'persistentLoading_PC.ipk', 'secure_fat.gf', 'EngineData\Localisation\localisation.loc8', '.rcp_mods\mods.json')
$ToolDl = @(
    @{ Name='python-3.13.17-embed-amd64.zip'; Url='https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'; Sha='9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38' }
    @{ Name='7zr.exe'; Url='https://github.com/ip7z/7zip/releases/download/26.06/7zr.exe'; Sha='e80db2dad715a6c5adabe292d31ed54e11f4e9b99ca349827b50573b175891bc' }
)

New-Item -ItemType Directory -Force $Root | Out-Null
try { Start-Transcript -Path (Join-Path $Root 'launcher.log') -Force | Out-Null } catch {}
$Host.UI.RawUI.WindowTitle = 'Legendary Upgrade'
Add-Type -Name W -Namespace RL -MemberDefinition '[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow(); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);'
function Set-Console($show) { [RL.W]::ShowWindow([RL.W]::GetConsoleWindow(), $(if ($show) { 5 } else { 0 })) | Out-Null }
function Say($m, $c = 'Gray') { Set-Console $true; Write-Host $m -ForegroundColor $c }   # the window starts hidden; anything worth reading shows it
function Wait-Key($m) { if (-not $NoLaunch) { Read-Host $m | Out-Null } }
function Get-Sha256($p) { (Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash.ToLower() }

# ---- the game command Steam substituted for %command% (after the #RLPACK marker in the launch options)
if (-not $GameCmd) {
    $cl = [Environment]::CommandLine; $i = $cl.IndexOf('#RLPACK')
    if ($i -ge 0) { $GameCmd = $cl.Substring($i + 7).Trim() }
}
if ($GameCmd -match '^\s*"([^"]+)"\s*(.*)$') { $Exe = $Matches[1]; $ExeArgs = $Matches[2] }
elseif ($GameCmd -match '^\s*(\S+)\s*(.*)$') { $Exe = $Matches[1]; $ExeArgs = $Matches[2] }
else { Say 'No game command found: the launch options must end with  #RLPACK %command%' Red; Wait-Key 'Press Enter to close'; exit 1 }
$GameDir = Split-Path -Parent $Exe
$LibDir = Join-Path $GameDir '.rcp_mods'
$StateFile = Join-Path $Root 'state.json'

function Get-Stamp {
    $o = [ordered]@{ pack = $PackId; game = $GameDir }
    foreach ($f in $Watched) { $i = Get-Item -LiteralPath (Join-Path $GameDir $f) -Force -ErrorAction SilentlyContinue
        $o[$f] = if ($i) { "$($i.Length)/$($i.LastWriteTimeUtc.Ticks)" } else { 'missing' } }
    ($o | ConvertTo-Json -Compress)
}
function Read-State {
    if (Test-Path $StateFile) { try { $s = Get-Content -Raw $StateFile | ConvertFrom-Json; if ($s.installed) { return $s } } catch {} }
    $null    # (launcher 1.0.x wrote only a stamp)
}
function Save-State { [ordered]@{ installed = $PackVersion; stamp = (Get-Stamp) } | ConvertTo-Json | Set-Content -LiteralPath $StateFile -Encoding UTF8 }
function Test-Stock($dir) {
    foreach ($f in $Files.Keys) { $p = Join-Path $dir $f
        if (-not (Test-Path -LiteralPath $p) -or (Get-Sha256 $p) -ne $Files[$f]) { return $false } }
    $true
}
function Start-Game {
    if ($NoLaunch) { Write-Host "(no launch) the game is started by its caller: $Exe $ExeArgs"; return }
    Set-Console $false    # hide this window; keep running (invisible) so Steam sees the game as running
    $sp = @{ FilePath = $Exe; WorkingDirectory = $GameDir; PassThru = $true }
    if ($ExeArgs) { $sp.ArgumentList = $ExeArgs }
    $p = Start-Process @sp
    $p.WaitForExit()
}
function Stop-WithError($m) {
    Say "`nERROR: $m" Red
    Say 'The game starts with its files as they are (game files are only replaced once a change is complete). Log: %LOCALAPPDATA%\RLMergedPack\launcher.log' Yellow
    Wait-Key 'Press Enter to continue'
    Start-Game; exit 1
}
function Get-Tools {
    $script:ToolDir = Join-Path $Root 'tools'; New-Item -ItemType Directory -Force $ToolDir | Out-Null
    foreach ($tool in $ToolDl) {
        $p = Join-Path $ToolDir $tool.Name
        if ((Test-Path $p) -and (Get-Sha256 $p) -eq $tool.Sha) { continue }
        Say "download $($tool.Name)  <-  $($tool.Url)"
        for ($try = 1; ; $try++) {
            try { Invoke-WebRequest -UseBasicParsing -UserAgent 'rl-modpack-rebuild' -Uri $tool.Url -OutFile "$p.part"; $h = Get-Sha256 "$p.part" } catch { $h = $_.Exception.Message }
            if ($h -eq $tool.Sha) { break }
            Remove-Item "$p.part" -ErrorAction SilentlyContinue
            if ($try -ge 3) { throw "SHA-256 mismatch for $($tool.Name) after 3 attempts" }
        }
        Move-Item -Force "$p.part" $p
    }
    $script:Py = Join-Path $ToolDir 'python\python.exe'
    if (-not (Test-Path $Py)) { Expand-Archive -LiteralPath (Join-Path $ToolDir 'python-3.13.17-embed-amd64.zip') -DestinationPath (Join-Path $ToolDir 'python') -Force }
}
function Invoke-Lib([string[]]$a) {     # tools\rcp_library.py; returns its exit code
    & $Py -I (Join-Path $Here 'tools\rcp_library.py') @a | ForEach-Object { Write-Host $_ }
    $LASTEXITCODE
}
function Test-PackInLibrary {           # every mod of this pack is in the library
    $m = Join-Path $LibDir 'mods.json'
    if (-not (Test-Path -LiteralPath $m)) { return $false }
    $t = Get-Content -Raw -LiteralPath $m
    foreach ($id in $PackMods) { if ($t -notmatch ('"RLMergedPack\.' + $id + '"')) { return $false } }
    $true
}

try {
    if (-not (Test-Path -LiteralPath $Exe)) { throw "game executable not found: $Exe" }

    # ---- a full backup made by launcher 1.0.x: those stock files go back first (that version kept no file history)
    $OldStock = Join-Path $GameDir '_RLMergedPack_stock'
    if (Test-Path -LiteralPath $OldStock) {
        if (Test-Stock $OldStock) {
            Say 'Putting back the stock files from _RLMergedPack_stock (the pack is now installed as separate mods)' Cyan
            foreach ($f in $Files.Keys) { Move-Item -Force -LiteralPath (Join-Path $OldStock $f) (Join-Path $GameDir $f) }
            Remove-Item -LiteralPath $OldStock -Recurse -Force; Remove-Item -LiteralPath $StateFile -ErrorAction SilentlyContinue
        } else { Say '_RLMergedPack_stock is incomplete: left as it is' Yellow }
    }

    if ($Uninstall) {
        Get-Tools
        if ((Invoke-Lib @('uninstall', $GameDir)) -ne 0) { throw 'removing the mods failed (see above)' }
        Remove-Item -LiteralPath $StateFile -ErrorAction SilentlyContinue
        Say 'Legendary Upgrade mods removed; the original game files are back.' Green; Wait-Key 'Press Enter to close'; exit 0
    }

    # ---- changes from the Mods tab (version.dll), or an apply that was cut off
    $hasPending = $Pending -and (Test-Path -LiteralPath $Pending)
    if ($hasPending -or (Test-Path -LiteralPath (Join-Path $LibDir 'rlpack_commit.json'))) {
        Say '== Applying mod changes' Cyan
        Get-Tools
        $a = @('apply', $GameDir); if ($hasPending) { $a += @('--pending', $Pending) }
        if ((Invoke-Lib $a) -ne 0) { throw 'applying the mod changes failed (see above)' }
        if (Read-State) { Save-State }
        Say 'Mod changes applied.' Green
    }
    if ($ApplyOnly) { try { Stop-Transcript | Out-Null } catch {}; exit 0 }

    # ---- installed and untouched since: straight to the game
    $st = Read-State
    if ($st -and $st.installed -eq $PackVersion -and $st.stamp -eq (Get-Stamp)) { Start-Game; exit 0 }

    Write-Host "Legendary Upgrade installer $LauncherVersion, game folder: $GameDir"
    Get-Tools
    if (($st -and $st.installed -eq $PackVersion) -or (Test-PackInLibrary)) {
        # installed before; the game files changed since (Steam restored them, or Rayman Control Panel applied mods)
        if ((Invoke-Lib @('check', $GameDir)) -ne 0) {
            Say '== The game files differ from the mod library: applying it again' Cyan
            if ((Invoke-Lib @('apply', $GameDir)) -ne 0) { throw 'applying the mod library failed (see above)' }
        }
        Save-State
    } else {
        # ---- build (downloads from GameBanana, patches, writes the mods, verifies hashes), then install
        Say "Legendary Upgrade $PackVersion" Cyan
        $Build = Join-Path $Root 'build'; $Out = Join-Path $Build 'RL_Merged_Pack'
        if (Test-Path $Build) { Remove-Item -Recurse -Force $Build }
        New-Item -ItemType Directory -Force $Build | Out-Null
        & $Py -I (Join-Path $Here 'build.py') --game $GameDir --out $Out `
            --cache (Join-Path $Root 'downloads') --seven-zip (Join-Path $ToolDir '7zr.exe')
        if ($LASTEXITCODE -ne 0) { throw 'building the pack failed (see above)' }
        Say "== Adding the mods to the game's mod library (.rcp_mods)" Cyan
        if ((Invoke-Lib @('install', $GameDir, $Out)) -ne 0) { throw 'installing the mods failed (see above)' }
        Remove-Item -Recurse -Force $Build
        Save-State
        Say "Pack installed. Each mod can be turned off in Rayman Control Panel's Mod Loader, or in the Mods tab (F1)." Green
    }
} catch {
    Stop-WithError $_.Exception.Message
}
try { Stop-Transcript | Out-Null } catch {}
Start-Game
