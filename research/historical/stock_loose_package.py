"""Run the loose stock metadata identity control in the isolated Series X runner."""

from local_paths import BIN, CDB, EVIDENCE, GAME, INDEX, PRIVATE, TRACE_RUNNER, TRIAL_RUNTIME, TRIAL_VFS, require_isolated
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import struct
import uuid
import zlib
from runner_diagnostics import archive_runner_output

from late_vehicle_package import directory, address
from metadata_control import u
from observe_late_packages import wait_for
from run_fragment_name_trials import launch, runner_pid, stop_runner



def phoenix_body():
    archive = (GAME/"packs.rpf")
    index = json.loads((INDEX/"packs.json").read_bytes())
    entry, = [row for row in index["entries"] if row.get("sub") == "7a" and row["usize"] == 130544]
    parts = []
    with archive.open("rb") as source:
        for offset, compressed, length in entry["streams"]:
            source.seek(offset)
            decoder = zlib.decompressobj()
            part = decoder.decompress(source.read(compressed))
            if len(part) != length or not decoder.eof or decoder.unused_data:
                raise ValueError("archive member mismatch")
            parts.append(part)
    body = b"".join(parts)
    blocks = directory(body)
    kind, root = address(u("I",body,32),blocks,56)
    count = u("I",body,root+44)
    if kind != 0xd25ffb01 or count != 34:
        raise ValueError(f"stock control identity mismatch: {kind:x}, {count}")
    return body,entry["id"]


def run(mapped=False, transfers=False, extended=False, control_body=None, leaf_control=False, relocation=None, schemas_only=False, unlinked=False, reserved=False, world_input=False, world_ready=False):
    require_isolated()
    if world_ready and not (extended and mapped and world_input):
        raise ValueError("world-ready trial requires mapped extended package and selection input")
    body, archive_id = phoenix_body()
    reference = json.loads((EVIDENCE/"late-package-module.json").read_bytes())["entries"][0]
    assert reference["name"] == "phoenix/vehicleinfostr" and reference["entrySize"] == len(body)
    v,p = reference["virtualDescriptor"],reference["physicalDescriptor"]
    version = ((v & 15)<<4) | (p & 15)
    if schemas_only or unlinked or reserved:
        from extend_stock_package import extend
        from verify_extended_package import decode_packages
        donor=(PRIVATE/"late-package-inputs-v1/single-record.bin").read_bytes()
        original=body
        body=extend(original,donor,schemas_only=schemas_only,link_vehicle=False,reserve_vehicle=reserved)
        a,b=decode_packages((original,body))
        if a["roots"]!=b["roots"] or any(b["instances"].get(k)!=records for k,records in a["instances"].items()) or not set(a["schema"]) < set(b["schema"]):
            raise ValueError("schema-only carrier changed the object graph or failed to extend schemas")
        v=len(body)
    if control_body is not None:
        if control_body != body:
            raise ValueError("round-trip control differs from stock")
        body = control_body
    if relocation:
        from stock_graph_relocation import relocate
        body = relocate(body,relocation)
    if leaf_control:
        from relocate_leaf import verified_leaf
        body = verified_leaf(body)
    if extended:
        from verify_extended_package import verify
        body = verify()
        v = len(body)
    payload = struct.pack("<4s4BII",b"RSC8",version,31,0,0,v,p)+body
    stream = BIN/"mods/stream"
    if any(stream.iterdir()):
        raise ValueError("isolation check failed")
    target = stream/"phoenix/vehicleinfostr.zmt"
    gate = PRIVATE/("control-gate-"+uuid.uuid4().hex)
    plugin = BIN/"plugins/vise-vfs.asi"
    original = plugin.read_bytes()
    experimental = (TRIAL_VFS).read_bytes() if mapped else None
    runner = BIN/"larp.exe"
    original_runner = runner.read_bytes() if transfers else None
    trace_runner = (TRACE_RUNNER).read_bytes() if transfers else None
    work = PRIVATE/("stock-package-"+uuid.uuid4().hex)
    work.mkdir()
    dbg = None
    launcher = None
    copied = {}
    stop_runner()
    runtime = BIN/"plugins/vehicle_runtime.asi"
    runtime_before = runtime.read_bytes() if world_ready else None
    runtime_test = (TRIAL_RUNTIME).read_bytes() if world_ready else None
    ready_report = {}
    ready_output = EVIDENCE/"world-ready-carrier.json"
    started_ms = time.time_ns() // 1_000_000
    pid = None
    try:
        if world_ready:
            runtime.write_bytes(runtime_test)
        if transfers:
            runner.write_bytes(trace_runner)
        if mapped:
            plugin.write_bytes(experimental)
            os.environ["VEHICLE_SDK_STOCK_PACKAGE_CONTROL"] = "1"
        if extended:
            fragments = sorted((PRIVATE/"name-trials-v2/medium_drawable").glob("*.zft"))
            if len(fragments)!=3: raise ValueError("missing fragment tiers")
            for src in fragments:
                data = src.read_bytes()
                dest = stream/src.name
                dest.write_bytes(data)
                copied[dest] = hashlib.sha256(data).digest()
        target.parent.mkdir()
        target.write_bytes(payload)
        os.environ["VEHICLE_SDK_LOAD_GATE"] = str(gate)
        if world_input:
            script = (BIN/"launch.ps1").read_text(encoding="utf-8-sig")
            anchor = "$env:LARP_CACHE_DIR ="
            selection = PRIVATE/"player-select.input"
            if script.count(anchor)!=1 or not selection.is_file():
                raise ValueError("isolated launcher or selection input missing")
            trial = BIN/(work.name+".ps1")
            with trial.open("x",encoding="utf-8-sig") as file:
                file.write(script.replace(anchor,"$env:LARP_INPUT_SCRIPT = $env:VEHICLE_SDK_SELECTION_INPUT\n"+anchor))
            copied[trial] = hashlib.sha256(trial.read_bytes()).digest()
            launcher = subprocess.Popen(["powershell","-NoProfile","-File",str(trial)],
                env=dict(os.environ,VEHICLE_SDK_SELECTION_INPUT=str(selection),**({"VEHICLE_SDK_WORLD_CONTROL":str(work/"world-controls")} if world_ready else {})),
                creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        else:
            launcher = launch()
        pid = wait_for(runner_pid)
        log = BIN/"vise.log"
        def events():
            return [s for s in log.read_text(errors="replace").splitlines() if "vehicleinfostr.zmt" in s and "[stream:" in s]
        bound = wait_for(events)
        if extended:
            wait_for(lambda:log.read_text(errors="replace").count("[stream:registered_addon]")>=3)
            if not any("strIdx=348729" in line for line in bound):
                raise ValueError("package did not bind to stock slot")
        trace = work/"debugger.log"
        if mapped and not world_ready:
            from model_dispatch import capture
            base = int(re.search(r"matched target image:.*?base=(0x[0-9A-Fa-f]+)",log.read_text(errors="replace")).group(1),16)
            state = capture(pid,base,None,True)["packageStreams"]["d68c48a3"]
            word,mask = state["loadedWord"],state["loadedMask"]
            cmd = work/"commands.txt"
            points = [
                (f"w 4 {word:x}", f'.printf "CONTROL_LOAD %x tid=%x\\n",((dwo({word:x}) & {mask:x})!=0),@$tid'),
                (f"e 1 {base+0x32cd65a:x}", '.if (dwo(@rsi)==0xd68c48a3) {.printf "CONTROL_OBJECT %x tid=%x\\n",(@r14!=0),@$tid}'),
                (f"e 1 {base+0x5457e60:x}", '.printf "CONTROL_ROOT %x tid=%x\\n",dwo(@rcx+2c),@$tid')]
            if relocation or schemas_only or unlinked or reserved:
                # Trace completion of each child in the known stock root.
                points.append((f"e 1 {base+0x5457eb0:x}",
                    '.if (@rsi==0x110) {.printf "CONTROL_VISIT %x tid=%x\\n",(@rbx / 8),@$tid}'))
            if extended:
                points = [points[-1],
                    (f"e 1 {base+0x32e4ad7:x}", '.printf "CONTROL_FACTORY %I64x tid=%x\\n",@rax,@$tid'),
                    (f"e 1 {base+0x32e4d82:x}", '.printf "CONTROL_ASSOC %I64x index=%x\\n",@rdi,dwo(@rbx+58)'),
                    (f"e 1 {base+0x32e4d8a:x}", '.printf "CONTROL_PUBLISH %I64x ok=%x\\n",@rdi,@al')]
            commands = ["sxd av","sxd gp","sxd eh","sxd 0x406d1388","sxd ld","sxd ud","sxd ct","sxd et"]
            for point,action in points:
                escaped = action.replace(chr(92), chr(92)*2).replace('"', chr(92)+'"')
                commands.append(f'ba {point} "{escaped};gc"')
            cmd.write_text("\n".join(commands+[".echo CONTROL_READY","g"])+"\n")
            dbg = subprocess.Popen([str(CDB),"-sins","-p",str(pid),"-cf",str(cmd),"-logo",str(trace)],creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_for(lambda: trace.exists() and "CONTROL_READY" in trace.read_text(errors="replace").splitlines(),45)
        if world_ready:
            controls=json.loads((EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]
            hashes={int(v["hash"],16) for v in controls}
            if len(hashes)!=327:raise ValueError("unexpected baseline")
            custom=0x6804b36d700c6f88
            def query(suffix):
                request=work/("world-controls"+suffix)
                tmp=work/"pending-controls"
                tmp.write_text("\n".join(f"{h:016x}" for h in sorted(hashes|{custom}))+"\n")
                tmp.replace(request)
                response=Path(str(request)+".results")
                def result():
                    if launcher.poll() is not None:raise RuntimeError("host launcher exited during native checks")
                    if not response.exists():return None
                    rows=response.read_text().splitlines()
                    if len(rows)!=328:return None
                    checks={int(h,16):(v=="1" and t=="1") for h,v,t in (r.split() for r in rows)}
                    if set(checks)!=(hashes|{custom}):raise ValueError("incomplete hash comparison")
                    return dict(utcMs=time.time_ns()//1000000,stockValid=sum(checks[h] for h in hashes),customValidVehicle=checks[custom])
                return wait_for(result,45)
            ready_report.update(pid=pid,work=str(work),bodySha256=hashlib.sha256(body).hexdigest())
            wait_for(lambda:"live tick active: ped=" in log.read_text(errors="replace"),100)
            ready_report["beforeRequest"]=query("")
            ready_output.write_text(json.dumps(ready_report,indent=2))
            if ready_report["beforeRequest"]["stockValid"]!=327:
                raise RuntimeError("stock baseline not ready; explicit request withheld")
            ready_report["requestGateUtcMs"]=time.time_ns()//1000000
        if world_ready:
            ready_output.write_text(json.dumps(ready_report,indent=2))
        gate.write_text("ready")
        def released():
            if "Phoenix release dispatched" in log.read_text(errors="replace"):
                return True
            code = launcher.poll()
            if code is not None:
                raise RuntimeError(f"runner ended before release (launcher 0x{code & 0xffffffff:08x})")
            return False
        wait_for(released)
        if world_ready:
            ready_report["afterRelease"]=query(".post")
            ready_output.write_text(json.dumps(ready_report,indent=2))
        lines = log.read_text(errors="replace").splitlines()
        result = dict(pid=pid,archiveId=archive_id,bodySha256=hashlib.sha256(body).hexdigest(),
                      identification="unique indexed type, decoded size and observed root count",rootChildren=35 if extended else 34,version=version,control=reference,binding=bound,
                      phoenix=[s for s in lines if "[vehicle-sdk] Phoenix" in s])
        if extended:
            from run_fragment_name_trials import capture as registry
            baseline = {v["hash"]:v["type"] for v in json.loads((EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]}
            if world_ready:
                result["nativeComparison"] = ready_report["afterRelease"]
            else:
                result["registry"] = registry(pid,baseline,require_paired=False)
            result["bindings"] = [s for s in lines if "[stream:registered_addon]" in s]
        if transfers:
            logs = BIN.parent/"logs"
            time.sleep(1)
            result["transfers"] = [s for f in (logs/"play.log",logs/"play.log.err") if f.exists()
                                   for s in f.read_text(errors="replace").splitlines() if "vehicle-sdk: metadata transfer" in s]
        if mapped and not world_ready:
            result["backingBeforeRequest"] = state
            stop_runner()
            dbg.wait(timeout=30)
            result["events"] = [s for s in trace.read_text(errors="replace").splitlines() if s.startswith(("CONTROL_ROOT ", "CONTROL_OBJECT ", "CONTROL_LOAD ", "CONTROL_VISIT ", "CONTROL_FACTORY ", "CONTROL_ASSOC ", "CONTROL_PUBLISH "))]
        filename = "extended-phoenix-runtime.json" if extended else "stock-loose-package-mapped.json" if mapped else "stock-loose-package-control.json"
        if world_ready:
            filename="world-ready-carrier-registry.json"
        elif world_input:
            filename="string-layout-world-runtime.json"
        if relocation:
            filename = f"stock-{relocation}-relocation-runtime.json"
        if reserved:
            filename = "stock-reserved-vehicle-runtime.json"
        if unlinked:
            filename = "stock-unlinked-vehicle-runtime.json"
        if schemas_only:
            filename = "stock-schema-union-runtime.json"
        if leaf_control:
            filename = "stock-relocated-leaf-runtime.json"
        if control_body is not None:
            filename = "stock-fixed-layout-runtime.json"
        (EVIDENCE/filename).write_text(json.dumps(result,indent=2))
        print(json.dumps(result))
    finally:
        if launcher is not None:
            try:
                diagnostic = archive_runner_output(BIN,work,launcher)
                (work/"runner-output.json").write_text(json.dumps(diagnostic,indent=2))
                if extended and pid is not None:
                    from registration_lifecycle import summarize
                    baseline = {v["hash"]:v["type"] for v in json.loads(
                        (EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]}
                    lifecycle = summarize(BIN,pid,baseline,"6804b36d700c6f88",started_ms)
                    lifecycle.update(pid=pid,bodySha256=hashlib.sha256(body).hexdigest())
                    (work/"registry-lifecycle.json").write_text(json.dumps(lifecycle,indent=2))
            except (OSError,ValueError,KeyError) as error:
                print(f"Could not archive runner output: {error}")
        stop_runner()
        if dbg is not None and dbg.poll() is None:
            dbg.wait(timeout=30)
        if world_ready:
            ready_output.write_text(json.dumps(ready_report,indent=2))
            if runtime.read_bytes()==runtime_test:runtime.write_bytes(runtime_before)
        if transfers and runner.read_bytes() == trace_runner:
            runner.write_bytes(original_runner)
        if mapped and plugin.read_bytes() == experimental:
            plugin.write_bytes(original)
        os.environ.pop("VEHICLE_SDK_STOCK_PACKAGE_CONTROL",None)
        if target.exists() and target.read_bytes()==payload:
            target.unlink()
            target.parent.rmdir()
        for path, digest in copied.items():
            if hashlib.sha256(path.read_bytes()).digest()==digest:
                path.unlink()
        gate.unlink(missing_ok=True)
        os.environ.pop("VEHICLE_SDK_LOAD_GATE",None)
        launch()


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mapped",action="store_true")
    parser.add_argument("--transfers",action="store_true")
    parser.add_argument("--extended",action="store_true")
    args = parser.parse_args()
    run(args.mapped or args.transfers or args.extended,args.transfers or args.extended,args.extended)
