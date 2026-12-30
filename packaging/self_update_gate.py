"""The installer as the app itself runs it to update, in a clean Windows Sandbox (docs/app-updates.md F5).

    .venv/Scripts/python packaging/self_update_gate.py <older installer> <newer installer>

Both must be 0.6.0 or later, or built from the same source. The Sandbox has no
network. Each round starts the installer with /REOPEN while the app is open:
an update, going back, a failure halfway through the files, an app that never
closes, and an installer that is killed, then repaired by the next update and,
killed again, by an installer started by hand. After every round the app must
be open and its files whole.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from sandbox_gate import SANDBOX_INSTALLER, SANDBOX_RESULTS, RUN_SCRIPT, _logon, _mapped, wait_for, wait_for_sandbox_to_close

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_SECONDS = 900
STEPS = "steps.ps1"
# each round: what its line must say
EXPECTED = (
    "installed: exit 0; old; whole; open; nothing left behind",
    "update: exit 0; new; whole; open; nothing left behind",
    "going back: exit 0; old; whole; open; nothing left behind",
    "failed halfway: exit 5; old; whole; open; nothing left behind",
    "app never closed: exit 7; old; whole; open; nothing left behind",
    "after a killed one: exit 0; new; whole; open; nothing left behind",
    "by hand after a killed one: exit 0; old; whole; open; nothing left behind",
    "uninstalled: exit 0; program folder gone",
)

SCRIPT = r"""
$R = '@RESULTS@'; $W = "$env:TEMP\gate"; $App = "$env:LOCALAPPDATA\Programs\EasyAcross"; $Exe = "$App\EasyAcross.exe"
New-Item -ItemType Directory -Force $W | Out-Null
Copy-Item '@FROM@\old.exe', '@FROM@\new.exe' $W
$Quiet = '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/NOCLOSEAPPLICATIONS'
$Update = $Quiet + "/REOPEN=`"$Exe`""
function Note($text) { Add-Content -Encoding utf8 "$R\checks.txt" $text }
function Open-App { if (-not (Get-Process EasyAcross -ErrorAction Ignore)) { Start-Process $Exe }; Start-Sleep 12 }
function Close-App { Get-Process EasyAcross -ErrorAction Ignore | Stop-Process -Force; Start-Sleep 1 }
function Start-Setup($which, $switches, $log) { Start-Process "$W\$which.exe" -ArgumentList ($switches + "/LOG=$R\$log.log") -PassThru }
# every file and its size, the uninstaller's own left out: it differs with each install
function Get-Files { (Get-ChildItem $App -Recurse -File | Where-Object Name -NotLike 'unins*' | ForEach-Object { $_.FullName.Substring($App.Length) + ' ' + (Get-FileHash $_.FullName).Hash } | Sort-Object) -join "`n" }
function Note-State($round, $code) {
    $files = Get-Files; $kind = if ($files -eq $script:Old) { 'old; whole' } elseif ($files -eq $script:New) { 'new; whole' } else { 'MIXED' }
    $open = if (Get-Process EasyAcross -ErrorAction Ignore) { 'open' } else { 'NOT OPEN' }
    $left = if ((Test-Path "$App\_before_update") -or (Test-Path "$App\_remove")) { 'FILES LEFT BEHIND' } else { 'nothing left behind' }
    Note "${round}: exit $code; $kind; $open; $left"
    if ($kind -eq 'MIXED') { foreach ($one in 'Old', 'New') { Compare-Object ((Get-Variable $one -Scope Script -ValueOnly) -split "`n") ($files -split "`n") | Select-Object -First 5 | ForEach-Object { Note "  against $($one.ToLower()): $($_.SideIndicator) $($_.InputObject)" } } }
}
function Round($round, $which) {
    $setup = Start-Setup $which $Update $round.Replace(' ', '_'); Start-Sleep 2; Close-App
    $setup.WaitForExit(); Start-Sleep 12; Note-State $round $setup.ExitCode
}
function Kill-Halfway($which) {  # stopped once the old program is aside and the new one is half there
    $setup = Start-Setup $which $Update 'killed'; Start-Sleep 1; Close-App
    for ($n = 0; $n -lt 3000 -and (-not (Test-Path "$App\_internal\*") -or -not (Test-Path "$App\_before_update\_internal")); $n++) { Start-Sleep -Milliseconds 20 }
    Get-Process | Where-Object { $_.Path -like "$env:TEMP\*" -and $_.Path -ne $PSHOME } | Stop-Process -Force; Start-Sleep 2; Close-App
    if (-not (Test-Path "$App\_before_update")) { Note 'the installer was killed too late' }
}
# what each version looks like, installed by hand
(Start-Setup 'new' $Quiet 'first_new').WaitForExit(); $script:New = Get-Files
$first = Start-Setup 'old' $Quiet 'first_old'; $first.WaitForExit()
Remove-Item -Recurse -Force "$App\_internal", "$App\*.exe" -Exclude 'unins*' -ErrorAction Ignore
$first = Start-Setup 'old' $Quiet 'first_old'; $first.WaitForExit(); $script:Old = Get-Files
if ($script:Old -eq $script:New) { Note 'the two versions hold the same files: nothing to tell apart' }
Open-App; Note-State 'installed' $first.ExitCode
Round 'update' 'new'
Round 'going back' 'old'
# a folder in a new file's place, made once the old program is aside: the installer cannot write that file
$block = Start-Job { param($App) while (-not (Test-Path "$App\_before_update\THIRD-PARTY-NOTICES.txt")) { Start-Sleep -Milliseconds 5 }; New-Item -ItemType Directory "$App\THIRD-PARTY-NOTICES.txt" } -ArgumentList $App
Start-Sleep 5; Round 'failed halfway' 'new'; Remove-Job -Force $block
$setup = Start-Setup 'new' $Update 'never_closed'; $setup.WaitForExit(); Start-Sleep 3; Note-State 'app never closed' $setup.ExitCode
Kill-Halfway 'new'; $setup = Start-Setup 'new' $Update 'after_killed'; $setup.WaitForExit(); Start-Sleep 12; Note-State 'after a killed one' $setup.ExitCode
Kill-Halfway 'old'; $setup = Start-Setup 'old' $Quiet 'by_hand'; $setup.WaitForExit(); Open-App; Note-State 'by hand after a killed one' $setup.ExitCode
Close-App; $gone = Start-Process "$App\unins000.exe" -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -PassThru; $gone.WaitForExit()
for ($n = 0; $n -lt 30 -and (Test-Path $App); $n++) { Start-Sleep 1 }
Note ("uninstalled: exit $($gone.ExitCode); program folder " + $(if (Test-Path $App) { 'STILL THERE' } else { 'gone' }))
"""


def steps() -> str:
    return SCRIPT.replace("@RESULTS@", SANDBOX_RESULTS).replace("@FROM@", SANDBOX_INSTALLER)


def run_script() -> str:
    return ("@echo off\nrem Written by packaging/self_update_gate.py; runs inside Windows Sandbox.\n"
            f"powershell -NoProfile -ExecutionPolicy Bypass -File {SANDBOX_RESULTS}\\{STEPS} > {SANDBOX_RESULTS}\\output.txt 2>&1\n"
            f"> {SANDBOX_RESULTS}\\done.txt echo done\nshutdown /s /t 0\n")


def config(installers: Path, results: Path) -> str:
    return ("<Configuration>\n  <Networking>Disable</Networking>\n  <AudioInput>Disable</AudioInput>\n  <MappedFolders>\n"
            + _mapped(installers, SANDBOX_INSTALLER, True) + _mapped(results, SANDBOX_RESULTS, False)
            + "  </MappedFolders>\n" + _logon() + "</Configuration>\n")


def verdict(results: Path) -> tuple[str, bool]:
    path = results / "checks.txt"
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.is_file() else []
    missing = [f"expected: {line}" for line in EXPECTED if line not in lines]
    return "\n".join([*lines, *missing]), lines == list(EXPECTED)


def main() -> int:
    if len(sys.argv) != 3 or not all(Path(name).is_file() for name in sys.argv[1:]):
        print("Name an older installer and a newer one")
        return 1
    results, installers = ROOT / ".tmp" / "self-update-gate", ROOT / ".tmp" / "self-update-installers"
    for folder in (results, installers):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)
    for name, inside in zip(sys.argv[1:], ("old.exe", "new.exe")):
        shutil.copyfile(name, installers / inside)
    (results / STEPS).write_text(steps(), encoding="utf-8-sig", newline="\r\n")
    (results / RUN_SCRIPT).write_text(run_script(), encoding="ascii", newline="\r\n")
    wsb = results / "update.wsb"
    wsb.write_text(config(installers, results), encoding="utf-8")
    subprocess.Popen(["WindowsSandbox.exe", str(wsb)])
    print("Windows Sandbox started: the app's own updates, the good and the bad ones ...", flush=True)
    if not wait_for(results / "done.txt", TIMEOUT_SECONDS):
        print(f"Timed out after {TIMEOUT_SECONDS} s; see {results}")
        return 1
    report, passed = verdict(results)
    print(report + "\n" + wait_for_sandbox_to_close() + f"\nself-update check: {'passed' if passed else 'FAILED'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
