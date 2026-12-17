"""Run prebuilt private name controls in fresh isolated Series X sessions."""

from local_paths import BIN, EVIDENCE, PRIVATE, require_isolated
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from install_block_trial import install

LABELS = ("control", "base", "base_drawable", "high", "high_drawable", "medium", "medium_drawable")


def powershell(statement):
    return subprocess.check_output(["powershell", "-NoProfile", "-Command", statement],
                                   text=True, creationflags=subprocess.CREATE_NO_WINDOW,
                                   env=dict(os.environ, VEHICLE_FORGE_RESEARCH_EXE=str(BIN/"larp.exe"))).strip()


def runner_pid():
    value = powershell(r"""Get-Process larp -ErrorAction SilentlyContinue |
        Where-Object Path -eq $env:VEHICLE_FORGE_RESEARCH_EXE |
        Select-Object -ExpandProperty Id
        exit 0""")
    return int(value) if value else None


def stop_runner():
    pid = runner_pid()
    if pid:
        powershell(fr"""$p=Get-Process -Id {pid} -ErrorAction SilentlyContinue
            if ($null -eq $p -or $p.HasExited) {{exit 0}}
            if($p.Path -ne $env:VEHICLE_FORGE_RESEARCH_EXE){{throw 'process changed'}}
            Stop-Process -InputObject $p
            $p.WaitForExit()""")


def launch():
    require_isolated()
    selection = PRIVATE/"player-select.input"
    source = (BIN/"launch.ps1").read_text(encoding="utf-8-sig")
    anchor = "$env:LARP_CACHE_DIR ="
    if not selection.is_file() or source.count(anchor)!=1:
        raise ValueError("isolated launcher or selection input missing")
    # The runner intentionally clears inherited LARP_* values before this line.
    source = source.replace(anchor,"$env:LARP_INPUT_SCRIPT = $env:VEHICLE_SDK_SELECTION_INPUT\n"+anchor)
    with tempfile.NamedTemporaryFile(mode="w",dir=BIN,prefix="sdk-launch-",suffix=".ps1",
                                     encoding="utf-8-sig",delete=False) as copy:
        copy.write(source)
    env = dict(os.environ,VEHICLE_SDK_SELECTION_INPUT=str(selection),VEHICLE_SDK_SESSION_LAUNCHER=str(Path(copy.name).resolve()))
    # Keep PSScriptRoot inside the isolated bin directory. The wrapper retains
    # the launcher's exit status and owns only its uniquely named script.
    command = ("try { & $env:VEHICLE_SDK_SESSION_LAUNCHER; $code=$LASTEXITCODE } "
               "finally { Remove-Item -LiteralPath $env:VEHICLE_SDK_SESSION_LAUNCHER }; exit $code")
    try:
        return subprocess.Popen(["powershell","-NoProfile","-Command",command],
                                env=env,cwd=BIN,creationflags=subprocess.CREATE_NO_WINDOW,
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError:
        Path(copy.name).unlink(missing_ok=True)
        raise


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(pid, baseline, timeout=160, *, require_paired=True):
    end = time.monotonic()+timeout
    while time.monotonic()<end:
        dirs = list(BIN.glob(f"vehicle-registry-{pid}-paired-*.json"))
        for file in sorted(dirs, key=lambda p:p.stat().st_mtime, reverse=True):
            try:
                pair = json.loads(file.read_bytes())
                snap = json.loads((BIN/f"vehicle-registry-{pid}-{pair['after']}.json").read_bytes())
            except (FileNotFoundError,json.JSONDecodeError):
                continue
            if (not snap["profileMatched"] or not snap["layoutReadable"] or
                    not snap["bansheePresent"] or snap["readFailures"]):
                continue
            hashes = {v["hash"]:v["type"] for v in snap["vehicles"]}
            if not set(baseline)<=hashes.keys():
                continue
            log = (BIN/"vise.log").read_text(encoding="utf-8",errors="replace")
            entries = [line for line in log.splitlines() if "[stream:registered_addon]" in line]
            if len(entries) < 3: continue
            return dict(pid=pid,sample=snap["sample"],vehicleCount=len(hashes),
                        added=sorted(hashes.keys()-baseline.keys()),
                        missingStock=sorted(baseline.keys()-hashes.keys()),
                        changedStockType=sum(baseline[h]!=hashes[h] for h in baseline),
                        native=pair["native"],registration=entries)
        if not require_paired:
            for file in sorted(BIN.glob(f"vehicle-registry-{pid}-[0-9]*.json"),
                               key=lambda p:p.stat().st_mtime,reverse=True):
                try:
                    snap = json.loads(file.read_bytes())
                except (FileNotFoundError,json.JSONDecodeError):
                    continue
                if not snap["profileMatched"] or not snap["layoutReadable"] or snap["readFailures"] or not snap["bansheePresent"]:
                    continue
                hashes = {v["hash"]:v["type"] for v in snap["vehicles"]}
                if not baseline.keys() <= hashes.keys():
                    continue
                return dict(pid=pid,sample=snap["sample"],vehicleCount=len(hashes),
                            added=sorted(hashes.keys()-baseline.keys()),missingStock=[],
                            changedStockType=sum(baseline[h]!=hashes[h] for h in baseline),
                            native=None)
        time.sleep(1)
    raise TimeoutError(f"no complete world snapshot with three bindings for process {pid}")


def run(variants, report):
    require_isolated()
    stream_dir = BIN/"mods/stream"
    if any(stream_dir.iterdir()) or report.exists():
        raise ValueError("requires an empty private stream directory and new report path")
    baseline = {v["hash"]:v["type"] for v in json.loads(
        (EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]}
    manifest = json.loads((variants/"manifest.json").read_bytes())
    if set(manifest) != {"sdk_test_vehicle_001"+tier for tier in ("","_hi","_mid")}:
        raise ValueError("unexpected variant filenames")
    owned = {}
    results=[]
    def retire():
        for dest,expected in list(owned.items()):
            if digest(dest)!=expected: raise ValueError("trial stream file changed")
            dest.unlink()
            del owned[dest]
    # An already running scratch process can still own the archive.
    stop_runner()
    try:
        install("inline")
        for label in LABELS:
            sources = sorted((variants/label).glob("*.zft"))
            if len(sources)!=3: raise ValueError("three verified tier files required")
            for src in sources:
                dest=stream_dir/src.name
                if dest.exists(): raise FileExistsError(dest)
                expected=digest(src)
                if expected not in manifest[src.stem]["sha256"]:
                    raise ValueError("input file differs from the generated trial manifest")
                shutil.copyfile(src,dest)
                owned[dest]=expected
            process=launch()
            for _ in range(25):
                pid=runner_pid()
                if pid: break
                time.sleep(1)
            if not pid: raise RuntimeError("private runner unavailable")
            result=capture(pid,baseline)
            results.append(dict(label=label,**result))
            report.write_text(json.dumps(results,indent=2))
            print(label,pid,result["vehicleCount"],flush=True)
            stop_runner()
            process.wait(timeout=20)
            retire()
    finally:
        stop_runner()
        retire()
        install("stock")
        launch()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variants",type=Path)
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    run(args.variants,args.report)
