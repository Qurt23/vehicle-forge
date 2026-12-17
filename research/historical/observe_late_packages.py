"""Observe the engine's package dispatcher during a delayed stock Phoenix model request."""

from local_paths import BIN, CDB, EVIDENCE, GAME, PRIVATE, require_isolated
import json
import os
import re
import shutil
import subprocess
import time
import uuid
from run_fragment_name_trials import digest, install, runner_pid, stop_runner, launch


def wait_for(check, seconds=100):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=check()
        if value: return value
        time.sleep(.5)
    raise RuntimeError("observation timed out")

def run(single_package=False, stock_payload=False, first=False, watch_records=False):
    work=PRIVATE/("late-package-"+uuid.uuid4().hex)
    work.mkdir()
    gate=work/"request"
    source=PRIVATE/"stored-reference/phoenix.zft"
    stream=BIN/"mods/stream/sdk_test_vehicle_001.zft"
    if any(stream.parent.iterdir()) or digest(source)!="3916a4c9ad1d2895df6ddf2d15dc09703413092404a65a82739e13886763a2ee":
        raise ValueError("unexpected private input")
    require_isolated()
    log=BIN/"vise.log"
    dbg=None
    owned = []
    stop_runner()
    try:
        if single_package:
            prepared=PRIVATE/"late-package-inputs-v1"
            pkg=prepared/"sdk_vehicle_package.zmt"
            import struct
            from late_vehicle_package import standalone, DONOR, DONOR_STORED
            import zlib
            with (GAME/"packs.rpf").open("rb") as f:
                f.seek(DONOR)
                original=zlib.decompress(f.read(DONOR_STORED))
            payload=standalone(original)
            if pkg.read_bytes()!=struct.pack("<4s4BII",b"RSC8",3,31,0,0,len(payload),3)+payload:
                raise ValueError("metadata differs from validated single-record input")
            if stock_payload:
                from stock_loose_package import phoenix_body
                body, _ = phoenix_body()
                pkg = work/"sdk_vehicle_package.zmt"
                pkg.write_bytes(struct.pack("<4s4BII",b"RSC8",3,31,0,0,len(body),3)+body)
            if first:
                from late_vehicle_package import prepare
                ordered=work/"ordered"
                prepare((GAME/"packs.rpf"),ordered,first=True)
                install("trigger-first",ordered/"trigger.zlib")
            else:
                install("trigger",prepared/"trigger.zlib")
            for src in [pkg,*sorted((PRIVATE/"name-trials-v2/medium_drawable").glob("*.zft"))]:
                dest=stream.parent/src.name
                if dest.exists():raise FileExistsError(dest)
                shutil.copyfile(src,dest)
                owned.append((dest,digest(src)))
        else:
            install("inline")
            shutil.copyfile(source,stream)
            owned.append((stream,digest(source)))
        os.environ["VEHICLE_SDK_LOAD_GATE"]=str(gate)
        if watch_records:
            # The stock launcher clears LARP_* before starting the game.
            # Keep its Series X options and deliver the fixture input in the child.
            launcher=(BIN/"launch.ps1").read_text(encoding="utf-8-sig")
            anchor="$env:LARP_CACHE_DIR ="
            if launcher.count(anchor)!=1:
                raise ValueError("unrecognized inspection launcher")
            input_script=PRIVATE/"player-select.input"
            if not input_script.is_file():
                raise ValueError("inspection input missing")
            trial=BIN/(work.name+".ps1")
            text=launcher.replace(anchor,"$env:LARP_INPUT_SCRIPT = $env:VEHICLE_SDK_INSPECTION_INPUT\n"+anchor)
            with trial.open("x",encoding="utf-8-sig") as file:
                file.write(text)
            owned.append((trial,digest(trial)))
            subprocess.Popen(["powershell","-NoProfile","-File",str(trial)],
                             env=dict(os.environ,VEHICLE_SDK_INSPECTION_INPUT=str(input_script)),
                             creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        else:
            launch()
        time.sleep(5)
        pid=wait_for(runner_pid)
        def vise():return log.read_text(encoding="utf-8",errors="replace")
        wait_for(lambda:vise().count("[stream:registered_addon]") >= (4 if single_package else 1))
        base=int(re.search(r"matched target image:.*?base=(0x[0-9A-Fa-f]+)",vise()).group(1),16)
        cmds=work/"observe.txt"
        bp=[(0xe49260,'.printf "SDK_MODEL %I64x tid=%x\\n",@rcx,@$tid'),
            (0x32cd5c0,'.printf "SDK_PACKAGE %x flags=%x tid=%x\\n",dwo(@rdx),@r8b,@$tid'),
            (0x5457e60,'.printf "SDK_ROOT %x tid=%x\\n",dwo(@rcx+2c),@$tid'),
            (0x32e4ad7,'.printf "SDK_CHILD %I64x tid=%x\\n",@rax,@$tid')]
        # CDB command quotes require a second escape level inside breakpoint commands.
        lines=["sxd av","sxd gp","sxd eh","sxd 0x406d1388","sxd ld","sxd ud","sxd ct","sxd et"]
        if single_package:
            keys="((dwo(@rsi)==0xa2e4750e) or (dwo(@rsi)==0xd68c48a3))"
            bp=[(0x32cd5c0,'.printf "SDK_PACKAGE %x flags=%x tid=%x\\n",dwo(@rdx),@r8b,@$tid'),
                (0x32cd615,'.if '+keys+' {.printf "SDK_PACKAGE_SLOT %x local=%x\\n",dwo(@rsi),@r9d}'),
                (0x32cd65a,'.if '+keys+' {.printf "SDK_PACKAGE_OBJECT %x present=%x\\n",dwo(@rsi),(@r14!=0)}'),
                (0x32e4ad7,'.printf "SDK_CHILD %I64x tid=%x\\n",@rax,@$tid')]
        if single_package:
            from model_dispatch import capture as inspect
            states = inspect(pid,base,None,wrapper_probe=True)["packageStreams"]
            bp = bp[2:]
            if stock_payload:
                # The native helper resolves an active streaming record by global index.
                indices = [states[k]["stream"] for k in ("d68c48a3","a2e4750e")]
                cond = "((@edi & 0x0fffffff)==0x%x or (@edi & 0x0fffffff)==0x%x)" % tuple(indices)
                bp[1] = (0x528d916, '.if '+cond+' {.printf "SDK_STREAM_RECORD %x present=%x flags=%x tid=%x\\n",@edi,(@rax!=0),@esi,@$tid}')

            for key in ("d68c48a3","a2e4750e"):
                word = states[key]["loadedWord"]
                mask = states[key]["loadedMask"]
                action = f'.printf "SDK_LOADBIT {key} value=%x tid=%x\\n",((dwo({word:x}) & {mask:x})!=0),@$tid;gc'
                escaped = action.replace(chr(92),chr(92)*2).replace('"',chr(92)+'"')
                lines.append(f'ba w 4 {word:x} "{escaped}"')
        if watch_records:
            bp=[]
            lines=[cmd for cmd in lines if not cmd.startswith("ba ")]
            # Observe the completed record copy only when its key is one of the
            # two stream indices resolved for this particular host session.
            target_ids=[states[k]["stream"] for k in ("d68c48a3","a2e4750e")]
            condition=" or ".join(f"((dwo(@r13+@rbx*8)&0xfffffff)==0x{v:x})" for v in target_ids)
            bp=[(0x258ba6e,'.if ('+condition+') {.printf "SDK_RECORD_APPEND index=%x count=%x tid=%x\\n",(dwo(@r13+@rbx*8)&0xfffffff),dwo(@r12+4),@$tid}')]
        for rva,action in bp:
            escaped=action.replace(chr(92),chr(92)*2).replace('"',chr(92)+'"')
            opcode="bp" if watch_records else "ba e 1"
            lines.append(f'{opcode} {base+rva:x} "{escaped};gc"')
        # A separate echo statement appears only after breakpoint installation.
        lines.extend(["bl",".echo SDK_DEBUGGER_READY","g"])
        cmds.write_text("\n".join(lines)+"\n")
        dbglog=work/"debugger.log"
        dbg=subprocess.Popen([str(CDB),"-sins","-p",str(pid),
                             "-cf",str(cmds),"-logo",str(dbglog)],creationflags=subprocess.CREATE_NO_WINDOW,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        def debugtext():return dbglog.read_text(errors="replace") if dbglog.exists() else ""
        wait_for(lambda:"SDK_DEBUGGER_READY" in debugtext().splitlines(),45)
        def backing():
            from model_dispatch import capture as inspect
            state = inspect(pid, base, None, wrapper_probe=True)
            return state["packageStreams"]
        if single_package:
            before = backing()
        gate.write_text("ready")
        def released():
            if not runner_pid():
                raise RuntimeError("host exited during package observation")
            return "Phoenix release dispatched" in vise()
        wait_for(released)
        if single_package:
            from run_fragment_name_trials import capture
            baseline={v["hash"]:v["type"] for v in json.loads((EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]}
            after = backing()
            (EVIDENCE/("producer-backing.json" if watch_records else "priority-first-backing.json" if first else "stock-additional-backing.json" if stock_payload else "late-package-backing.json")).write_text(json.dumps(
                dict(pid=pid,beforeModelRequest=before,afterModelRelease=after),indent=2))
            try:
                world=capture(pid,baseline,timeout=15 if watch_records else 30 if first else 160,require_paired=not stock_payload)
            except TimeoutError as error:
                world=dict(pid=pid,error=str(error))
            (EVIDENCE/("producer-world.json" if watch_records else "priority-first-world.json" if first else "stock-additional-world.json" if stock_payload else "late-vehicle-world.json")).write_text(json.dumps(world,indent=2))
        time.sleep(5)
        output=EVIDENCE
        (output/("producer-bindings.log" if watch_records else "priority-first.log" if first else "stock-additional-request.log" if stock_payload else "late-vehicle-request.log" if single_package else "late-package-request.log")).write_text(vise(),encoding="utf-8")
        stop_runner()
        dbg.wait(timeout=30)
        events=[line for line in debugtext().splitlines() if re.match(r"^SDK_(RECORD_APPEND|STREAM_RECORD|LOADBIT|MODEL|PACKAGE|PACKAGE_SLOT|PACKAGE_OBJECT|ROOT|CHILD|ASSOC|PUBLISH) ",line)]
        result=dict(pid=pid,modelRequestAfterBinding=True,debuggerReadyBeforeRequest=True,events=events)
        (output/("producer-request.json" if watch_records else "priority-first.json" if first else "stock-additional-request.json" if stock_payload else "late-vehicle-request.json" if single_package else "late-package-request.json")).write_text(json.dumps(result,indent=2))
        print(json.dumps(result),flush=True)
    finally:
        stop_runner()
        if dbg and dbg.poll() is None: dbg.wait(timeout=30)
        for path,expected in owned:
            if digest(path)!=expected: raise ValueError("unexpected trial file change")
            path.unlink()
        install("stock")
        os.environ.pop("VEHICLE_SDK_LOAD_GATE",None)
        launch()

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--single-package",action="store_true")
    parser.add_argument("--stock-payload",action="store_true")
    args = parser.parse_args()
    run(args.single_package or args.stock_payload,args.stock_payload)
