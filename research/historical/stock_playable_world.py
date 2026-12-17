"""Verify world readiness with an entered stock Phoenix and the full stock hash set."""

from local_paths import BIN, CDB, EVIDENCE, FFMPEG, GAME, PRIVATE, TRACE_RUNNER, TRIAL_MENU, TRIAL_RUNTIME, require_isolated
import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path
from run_fragment_name_trials import stop_runner, runner_pid, launch

from observe_late_packages import wait_for
from model_dispatch import capture


def run(package_lifetime=False, stock_coverage=False, owned_definition=False, factory_decisions=False, association_probe=False, startup_order=False, fragment_readiness=False, chassis_source=None, chassis_only=False, airfield=False, retire_shaders=(), drive_samples=False, camera_sweep=False, expected_tiers=None, config=None, report_tag=None, brake_trial=False, experimental_texture=None, capture_draws=False, attachment_trial=None, manual_drive=False, stationary_inspection=False, appearance_only=False, compiled_package=None):
    if stationary_inspection and (drive_samples or manual_drive):
        raise ValueError('stationary inspection cannot be combined with driving')
    if fragment_readiness:
        startup_order=True
    if startup_order:
        package_lifetime=True
    if association_probe:
        factory_decisions=True
    if factory_decisions:
        owned_definition=True
    if owned_definition:
        package_lifetime=True
    if stock_coverage:
        package_lifetime=True
    require_isolated()
    if any((BIN/"mods/stream").iterdir()):
        raise ValueError("stock isolated runner required")
    work=PRIVATE/("world-control-"+uuid.uuid4().hex)
    work.mkdir()
    menu=BIN/"plugins/vise-menu.asi"
    runtime=BIN/"plugins/vehicle_runtime.asi"
    trial=BIN/(work.name+".ps1")
    launcher=(BIN/"launch.ps1").read_text(encoding="utf-8-sig")
    anchor="$env:LARP_CACHE_DIR ="
    selection=PRIVATE/"player-select.input"
    if launcher.count(anchor)!=1 or not selection.is_file():
        raise ValueError("unexpected launcher or missing input")
    controls = selection.read_text()
    selection = work/"inspection.input"
    selection.write_text(controls)
    if chassis_source:
        selection.write_text(controls.rstrip()+"\n"+
            "52s trigger r 0.4\n55s trigger r 0\n55s trigger l 0.6\n56s trigger l 0\n"
            "58s stick r 0.55 0\n61s stick r 0 0\n63s stick r -0.5 0\n"
            "65s stick r 0 0\n68s stick r 0 0.7\n70s stick r 0 0\n")
    if chassis_source and airfield:
        with selection.open("a") as controls_file:
            for start in (80, 104, 128):
                controls_file.write(
                    f"{start}s stick r 0.6 0\n{start+2}s stick r 0 0\n"
                    f"{start+5}s stick r 0.6 0\n{start+7}s stick r 0 0\n"
                    f"{start+10}s stick r 0 0.7\n{start+12}s stick r 0 0\n"
                    f"{start+14}s trigger r 0.55\n{start+15}s stick l 0.4 0\n{start+17}s stick l 0 0\n{start+17}s trigger r 0\n"
                    f"{start+17}s trigger l 0.65\n{start+19}s trigger l 0\n")
    if stationary_inspection:
        schedule=(PRIVATE/"player-select.input").read_text().rstrip()+"\n"
        for start in (55,68,81,94):
            schedule+=f"{start}s stick r 0.30 0\n{start+2}s stick r 0 0\n"
        selection.write_text(schedule)
    if brake_trial:
        schedule=(PRIVATE/"player-select.input").read_text().rstrip()+"\n"
        for start in (55,68,81,94):
            if brake_trial == "pulse":
                schedule+=(f"{start}s trigger r 0.8\n{start+4}s trigger r 0\n"
                           f"{start+5}s trigger l 0.35\n{start+6}s trigger l 0\n")
            else:
                schedule+=(f"{start}s trigger r 0.55\n{start+2}s trigger r 0\n"
                           f"{start+3}s trigger l 0.7\n{start+5}s trigger l 0\n")
        selection.write_text(schedule)
    if manual_drive:
        # Neutral script inputs return control to the physical controller.
        schedule = (PRIVATE/"player-select.input").read_text().rstrip() + "\n"
        for start in (60, 82):
            schedule += (f"{start}s trigger r 0.65\n{start+2}s stick l 0.35 0\n"
                         f"{start+4}s stick l 0 0\n{start+4}s trigger r 0\n"
                         f"{start+5}s trigger l 0.75\n{start+10}s trigger l 0\n")
        schedule += "95s stick r 0.40 0\n97s stick r 0 0\n100s stick r 0.42 0\n102s stick r 0 0\n"
        selection.write_text(schedule)
    if appearance_only:
        # Only the existing pulses for entering the profile screen are needed.
        selection.write_text((PRIVATE/"player-select.input").read_text())
    original=[p.read_bytes() for p in (menu,runtime)]
    replacements=[(TRIAL_MENU).read_bytes(),
                  (TRIAL_RUNTIME).read_bytes()]
    baseline=json.loads((EVIDENCE/"registry-stock-world.json").read_bytes())["vehicles"]
    hashes=[f"{int(v['hash'],16):016x}" for v in baseline]
    if len(set(hashes))!=327:raise ValueError("unexpected baseline")
    output=EVIDENCE/"stock-playable-world.json"
    if package_lifetime:
        output=EVIDENCE/"stock-phoenix-package-lifetime.json"
    if stock_coverage:
        output=EVIDENCE/"stock-fragment-initialization-coverage.json"
    if owned_definition:
        output=EVIDENCE/"owned-vehicle-info-native.json"
    from contextlib import ExitStack
    resources=ExitStack()
    if factory_decisions:
        output=EVIDENCE/"owned-vehicle-factory-native.json"
    if association_probe:
        output=EVIDENCE/"fragment-lookup-at-factory.json"
    if startup_order:
        output=EVIDENCE/('stock-fragment-module-readiness.json' if fragment_readiness else 'stock-stream-initialization-order.json')
    debugger=None
    result=dict(work=str(work),baselineCount=len(hashes))
    gate=work/"spawn"
    request=work/"world-controls"
    stock_log=BIN/"vise.log"
    if chassis_source:
        from visual_geometry_marker import marker
        prepared = ({name: ((compiled_package/name).read_bytes(), []) for name in
                    ("phoenix.zft","phoenix_hi.zft","phoenix_mid.zft")} if compiled_package else
                    {name: marker(name,chassis_source=chassis_source,chassis_only=chassis_only,retire_shaders=retire_shaders,config=config) for name in
                    ("phoenix.zft","phoenix_hi.zft","phoenix_mid.zft")})
        if experimental_texture is not None:
            from reference_texture_trial import attach
            for name,(payload,levels) in prepared.items():
                reference, = (p for p in (PRIVATE/"models").rglob("model.json")
                              if p.parent.name.rsplit("_",1)[0] == Path(name).stem)
                drawable=json.loads(reference.read_bytes())["drawable"]
                prepared[name]=(attach(payload,drawable,*experimental_texture),levels)
        import hashlib
        result["sourceSHA256"] = hashlib.sha256(chassis_source.read_bytes()).hexdigest()
        result["tierSHA256"] = {name: hashlib.sha256(payload).hexdigest()
                                for name,(payload,_) in prepared.items()}
        if expected_tiers is not None and result["tierSHA256"] != {
                name:row["sha256"] for name,row in expected_tiers.items()}:
            raise ValueError("native test resources differ from the compiled package")
        report_name = "imported-reference-chassis.json"
        if chassis_only:
            report_name = "imported-chassis-only.json"
        elif airfield:
            report_name = "imported-airfield.json"
        if retire_shaders:
            report_name = "imported-groups-"+"-".join(retire_shaders)+".json"
        if chassis_source.stem != "sdk_test_vehicle_001":
            report_name = chassis_source.stem+"-"+report_name
        if drive_samples:
            report_name = chassis_source.stem+"-driving.json"
        if camera_sweep:
            report_name = chassis_source.stem+"-camera-distance.json"
        if report_tag:
            if not report_tag.isidentifier():raise ValueError("invalid test label")
            report_name=Path(report_name).stem+"-"+report_tag+".json"
        output = EVIDENCE/report_name
    stop_runner()
    try:
        if chassis_source:
            if chassis_only or airfield:
                import shutil
                host_path = BIN/"larp.exe"
                backup = work/"original-runner.exe"
                shutil.copyfile(host_path,backup)
                resources.callback(shutil.copyfile,backup,host_path)
                shutil.copyfile(TRACE_RUNNER,host_path)
            result["geometryLevels"] = {}
            for name,(payload,levels) in prepared.items():
                dest = BIN/"mods/stream"/name
                with dest.open("xb") as file:
                    resources.callback(dest.unlink,missing_ok=True)
                    file.write(payload)
                result["geometryLevels"][name] = levels
        if attachment_trial:
            if not chassis_source:
                raise ValueError("attachment trial requires a staged vehicle")
            import hashlib
            result["attachmentHashes"] = {}
            for attachment in attachment_trial.glob("*.zft"):
                data = attachment.read_bytes()
                dest = BIN/"mods/stream"/attachment.name
                with dest.open("xb") as file:
                    resources.callback(dest.unlink,missing_ok=True)
                    file.write(data)
                result["attachmentHashes"][attachment.name] = hashlib.sha256(data).hexdigest()
        if owned_definition:
            from owned_vehicle_info import stage
            resources.enter_context(stage())
        for path,data in zip((menu,runtime),replacements):path.write_bytes(data)
        with trial.open("x",encoding="utf-8-sig") as file:
            options = "$env:LARP_INPUT_SCRIPT = $env:VEHICLE_SDK_SELECTION_INPUT\n"
            if capture_draws:
                options += "$env:LARP_CAPTURE = $env:VEHICLE_SDK_DRAW_DIR\n"
                options += "$env:LARP_CAPTURE_FRAMES = '1500,2100,2700,3300'\n"
            if os.environ.get("VEHICLE_SDK_SHADER_SAVE"):
                options += "$env:LARP_SHADER_SAVE = $env:VEHICLE_SDK_SHADER_SAVE\n"
            if os.environ.get("VEHICLE_SDK_WATCH_PICKS"):
                options += "$env:LARP_WATCH_PICKS = $env:VEHICLE_SDK_WATCH_PICKS\n"
            if os.environ.get("VEHICLE_SDK_PRIVATE_GAME"):
                if Path(os.environ["VEHICLE_SDK_PRIVATE_GAME"]).resolve(strict=True) != GAME:
                    raise ValueError("The launch override must use the same scratch game directory")
                game_anchor = "$title = Join-Path $gameDir"
                if launcher.count(game_anchor) != 1:
                    raise ValueError("private game root anchor missing")
                launcher = launcher.replace(game_anchor, "$gameDir = $env:VEHICLE_SDK_PRIVATE_GAME\n"+game_anchor)
            file.write(launcher.replace(anchor,options+anchor))
        env=dict(os.environ,VEHICLE_SDK_SELECTION_INPUT=str(selection),VEHICLE_SDK_WORLD_CONTROL=str(request),
                 VEHICLE_SDK_INSPECTION_GATE=str(gate))
        if capture_draws:
            capture_dir = work/"draws"
            capture_dir.mkdir()
            env["VEHICLE_SDK_DRAW_DIR"] = str(capture_dir)
            result["drawCapture"] = str(capture_dir)
        if chassis_source:
            if stationary_inspection:
                env["VEHICLE_SDK_TEXTURE_INSPECTION"]="1"
            else:
                env.pop("VEHICLE_SDK_TEXTURE_INSPECTION", None)
            if manual_drive and not appearance_only:
                env["VEHICLE_SDK_MANUAL_DRIVE"] = "1"
                reference, = (PRIVATE/"models/levels").glob("phoenix_hi_*/model.json")
                skeleton = json.loads(reference.read_bytes())["drawable"]["skeleton"]
                bones = {bone["name"]: bone["index"] for bone in skeleton}
                env["VEHICLE_SDK_DRIVE_WHEELS"] = ",".join(str(bones["wheel_"+suffix]) for suffix in ("lf","rf","lr","rr"))
            if appearance_only:
                env["VEHICLE_SDK_MANUAL_DRIVE"]="1"
            if brake_trial:env["VEHICLE_SDK_BRAKE_TRIAL"]="1"
            if drive_samples:
                env["VEHICLE_SDK_DRIVE_SAMPLES"] = "1"
            if camera_sweep:
                export, = (PRIVATE/"models/levels").glob("phoenix_hi_*/model.json")
                skeleton = json.loads(export.read_bytes())["drawable"]["skeleton"]
                wheel, = (b for b in skeleton if b["name"]=="wheel_lf")
                env["VEHICLE_SDK_INSPECTION_WHEEL"] = str(wheel["index"])
            if airfield:
                env["VEHICLE_SDK_ROAD_INSPECTION"] = "1"
            env["VEHICLE_SDK_LOAD_GATE"] = str(gate)
            env["VEHICLE_SDK_PHOENIX_READ_TRACE"] = "1"
        if package_lifetime:
            env.pop("VEHICLE_SDK_INSPECTION_GATE")
            env["VEHICLE_SDK_LOAD_GATE"]=str(gate)
        game_launch=subprocess.Popen(["powershell","-NoProfile","-File",str(trial)],
                         env=env,creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        result["pid"]=wait_for(runner_pid)
        (PRIVATE/"stock-startup-session.json").write_text(json.dumps(dict(pid=result["pid"],startMs=time.time_ns()//1000000)))
        if startup_order:
            match=wait_for(lambda:re.search(r"matched target image:.*?base=(0x[0-9a-fA-F]+)",stock_log.read_text(errors="replace")),30)
            base=int(match[1],16)
            singleton=base+0x07bc7fc0
            vtable=base+0x0631cdd0
            trace=work/"order.log"
            commands=work/"order.commands"
            def state(label):
                return (f'.if (poi({singleton:x})==0) {{.echo ORDER_{label}_ABSENT}} '
                        f'.else {{.if (poi(poi({singleton:x}))=={vtable:x}) {{.echo ORDER_{label}_READY}} '
                        f'.else {{.echo ORDER_{label}_OTHER}}}}')
            def point(spec,action):
                return 'ba '+spec+' "'+action.replace('"',chr(92)+'"')+'"'
            # The pinned module getter indexes this native array by collection file type.
            fragment_slot = base + 0x55aeca2 + 0x209bd6e + 3 * 8
            first_type = (f'.printf "ORDER_FILE type=%x fragmentModule=%p thread=%x\\n", '
                          f'@eax,poi({fragment_slot:x}),@$tid;gc')
            first_alloc = (f'.if (@rbx==poi({fragment_slot:x})) {{'
                           '.printf "ORDER_FRAGMENT_ALLOC local=%x hash=%p thread=%x\\n", '
                           'dwo(@r13),@r12,@$tid;bc 1};gc')
            if fragment_readiness:
                # Arm the allocation observer only after the native registration routine
                # selects type 3. Other archive types can allocate thousands of entries.
                select_fragment = (f'.if ((@rip=={base+0x55aeca6:x}) & '
                                   f'(poi(@rsp)=={base+0x258e259:x})) '
                                   '{.echo ORDER_FRAGMENT_SELECTED;bc 3;be 1};gc')
                probes = [point(f'e 1 /1 {base+0x0258e252:x}',first_type),
                          point(f'e 1 {base+0x0258e33a:x}',first_alloc),
                          point(f'e 1 /1 {base+0x032e4ad7:x}', '.printf "ORDER_FACTORY_FIRST thread=%x",@$tid;gc'),
                          point(f'r 8 {fragment_slot:x}',select_fragment), 'bd 1']
            else:
                probes = [point(f'w 8 {singleton:x}',state("RAW_WRITE")+';gc'),
                          point(f'e 1 /1 {base+0x0258e220:x}',state("FIRST_FILE_CALL")+';gc'),
                          point(f'e 1 {base+0x032e4ad7:x}','.if (@rax==0x7d409a35dad5745b) {'+state("PHOENIX_FACTORY")+'};gc')]
            commands.write_text("\n".join([state("ATTACH"), *probes,
                "bl",".echo ORDER_OBSERVER_READY","g"])+"\n")
            debugger=subprocess.Popen([str(CDB),"-sins","-p",str(result["pid"]),
                "-cf",str(commands),"-logo",str(trace)],creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_for(lambda:trace.exists() and "ORDER_OBSERVER_READY" in trace.read_text(errors="replace").splitlines(),30)
        if factory_decisions:
            match=wait_for(lambda:re.search(r"matched target image:.*?base=(0x[0-9a-fA-F]+)",stock_log.read_text(errors="replace")),30)
            base=int(match[1],16)
            commands=work/"factory.commands"
            trace=work/"factory.log"
            points=[
                (0x32e4ad7,"rax",'SDK_FACTORY %I64x', '@rax'),
                (0x32e4d82,"rdi",'SDK_ASSOC %I64x %x','@rdi,dwo(@rbx+58)'),
                (0x32e4d8a,"rdi",'SDK_PUBLISH %I64x %x','@rdi,@al')]
            cmds=[]
            for rva,reg,fmt,args in points:
                action=f'.if ((@{reg}==0x6804b36d700c6f88) or (@{reg}==0x7d409a35dad5745b)) {{.printf "{fmt}\\n",{args}}};gc'
                if association_probe and reg=="rax":
                    action=action.removesuffix(";gc")+';.if (@rax==0x6804b36d700c6f88) {.echo LOOKUP_PAUSED} .else {gc}'
                escaped=action.replace(chr(92),chr(92)*2).replace('"',chr(92)+'"')
                cmds.append(f'ba e 1 {base+rva:x} "{escaped}"')
            commands.write_text("\n".join(cmds+["bl",".echo FACTORY_OBSERVER_READY","g"])+"\n")
            debugger=subprocess.Popen([str(CDB),"-sins","-p",str(result["pid"]),
                "-cf",str(commands),"-logo",str(trace)],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            wait_for(lambda:trace.exists() and "FACTORY_OBSERVER_READY" in trace.read_text(errors="replace").splitlines(),30)
            if association_probe:
                targets=(0x7d409a35dad5745b,0x4892be1f9e76de37,0x6804b36d700c6f88)
                def lookups():
                    state=capture(result["pid"],base,{"vehicles":[]},fragment_hashes=targets)
                    return dict(utcMs=time.time_ns()//1000000,keys=state["fragmentLookups"],
                                bindings=[line for line in stock_log.read_text(errors="replace").splitlines()
                                          if "[stream:registered_addon]" in line and "sdk_test_vehicle" in line])
                wait_for(lambda:"LOOKUP_PAUSED" in trace.read_text(errors="replace").splitlines(),90)
                result["atFactory"]=lookups()
                debugger.stdin.write(b"g\n")
                debugger.stdin.flush()
                wait_for(lambda:len([l for l in stock_log.read_text(errors="replace").splitlines()
                                    if "[stream:registered_addon]" in l and "sdk_test_vehicle" in l])==4,90)
                result["afterRegistration"]=lookups()
        if package_lifetime:
            def timestamp():
                return time.time_ns()//1000000
            def residency():
                base=int(re.search(r"matched target image:.*?base=(0x[0-9a-fA-F]+)",stock_log.read_text(errors="replace"))[1],16)
                state=capture(result["pid"],base,None,True)
                package=state["packageStreams"].get("d68c48a3")
                return dict(utcMs=timestamp(),loaded=package["loaded"] if package else None,
                            stream=package["stream"] if package else None,
                            observedInputs=state["observedInputs"],
                            phoenixWrapperKeys=state["packageKeys"].get("7d409a35dad5745b"))
            def native(path):
                temp=work/"pending"
                temp.write_text("\n".join(hashes+["6804b36d700c6f88"])+"\n")
                begin=timestamp()
                temp.replace(path)
                response=Path(str(path)+".results")
                wait_for(lambda:response.exists() and len(response.read_text().splitlines())==328,45)
                values={int(h,16):(int(v),int(t)) for h,v,t in (s.split() for s in response.read_text().splitlines())}
                return dict(beginUtcMs=begin,endUtcMs=timestamp(),stockValid=sum(values[int(h,16)]==(1,1) for h in hashes),
                            phoenix=values[0x7d409a35dad5745b],banshee=values[0x4892be1f9e76de37],custom=values[0x6804b36d700c6f88])
            wait_for(lambda:"live tick active: ped=" in stock_log.read_text(errors="replace"),100)
            result["before"]=native(request)
            result["residency"]=[residency()]
            if stock_coverage:
                base=int(re.search(r"matched target image:.*?base=(0x[0-9a-fA-F]+)",stock_log.read_text(errors="replace"))[1],16)
                site=base+0x01427e33
                commands=work/"coverage.commands"
                trace=work/"coverage.log"
                commands.write_text(f".fnent {site:x}\nba e 1 /1 {site:x} \".echo STOCK_SITE_VISITED;gc\"\nbl\n.echo STOCK_COVERAGE_READY\ng\n")
                debugger=subprocess.Popen([str(CDB),"-sins","-p",str(result["pid"]),
                    "-cf",str(commands),"-logo",str(trace)],creationflags=subprocess.CREATE_NO_WINDOW,
                    stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                wait_for(lambda:trace.exists() and "STOCK_COVERAGE_READY" in trace.read_text(errors="replace").splitlines(),30)
            result["gateUtcMs"]=timestamp()
            gate.touch()
            end=time.monotonic()+75
            while time.monotonic()<end:
                result["residency"].append(residency())
                if "Phoenix release dispatched" in stock_log.read_text(errors="replace"):
                    result["modelReleaseObservedUtcMs"]=timestamp()
                    break
                time.sleep(.1)
            if "modelReleaseObservedUtcMs" not in result:
                raise RuntimeError("model release not observed")
            def unloaded():
                sample=residency()
                result["residency"].append(sample)
                return sample if sample["loaded"] is False else None
            result["unloadedBeforePostCheck"]=wait_for(unloaded,30)
            result["after"]=native(Path(str(request)+".post"))
            result["residency"].append(residency())
            if owned_definition:
                result["streamEvents"]=[l for l in stock_log.read_text(errors="replace").splitlines() if "[stream:" in l and "sdk_test_vehicle_001" in l]
            result["modelEvents"]=[l for l in stock_log.read_text(errors="replace").splitlines() if "[vehicle-sdk] Phoenix" in l]
            if stock_coverage:
                text=trace.read_text(errors="replace")
                result["siteVisited"]="STOCK_SITE_VISITED" in text.splitlines()
                result["debuggerMessages"]=[line for line in text.splitlines() if any(key in line.lower() for key in
                    ("beginaddress","endaddress","syntax error","unable to","couldn't","could not","breakpoint 0","invalid expression"))]
            return
        if chassis_source:
            def bindings_ready():
                lines = stock_log.read_text(errors="replace").splitlines()
                return all(any(name in line and ("[stream:replaced_late]" in line or
                    "[stream:intercepted_at_mount]" in line) for line in lines) for name in prepared)
            wait_for(bindings_ready,90)
        gate.touch()
        def entered_event():
            code=game_launch.poll()
            if code is not None:
                result["launcherExitCode"]=code
                raise RuntimeError(f"runner launcher ended before vehicle entry: {code:#x}")
            return next((s for s in stock_log.read_text(errors="replace").splitlines()
                         if "Spawned & entered SDK inspection Phoenix" in s),None)
        event=wait_for(entered_event,150)
        result.update(entered=event,enteredObservedUtcMs=time.time_ns()//1000000)
        temp=work/"pending"
        temp.write_text("\n".join(hashes+["6804b36d700c6f88"])+"\n")
        temp.replace(request)
        path=Path(str(request)+".results")
        wait_for(lambda:path.exists() and len(path.read_text().splitlines())==328,45)
        checks={f"{int(h,16):016x}":[v=="1",t=="1"] for h,v,t in (s.split() for s in path.read_text().splitlines())}
        result.update(stockValidVehicles=sum(checks[h]==[True,True] for h in hashes),checks=checks,
                      completedUtcMs=time.time_ns()//1000000)
        if chassis_source:
            result["streamEvents"] = [s for s in stock_log.read_text(errors="replace").splitlines()
                                      if "[stream:" in s and "phoenix" in s.lower()]
        if capture_draws:
            # Let the spawn transition finish before capturing the native draw lists.
            time.sleep(24)
            (capture_dir/"now").touch()
        def stable_slots():
            rows=[]
            for sample in BIN.glob(f"vehicle-registry-{result['pid']}-[0-9]*.json"):
                try: row=json.loads(sample.read_bytes())
                except (OSError,ValueError): continue
                if row["utcMs"]<result["enteredObservedUtcMs"] or row["sample"]>=1000: continue
                vehicles={f"{int(v['hash'],16):016x}":v["slot"] for v in row["vehicles"] if v["type"]==5}
                rows.append((row["utcMs"],row["readFailures"]==0 and set(hashes)<=vehicles.keys(),vehicles))
            latest=sorted(rows)[-3:]
            if len(latest)==3 and all(r[1] for r in latest):
                return [dict(utcMs=t,slots=slots) for t,_,slots in latest]
        try: result["stableSlots"]=wait_for(stable_slots,5 if chassis_source else 145)
        except RuntimeError: result["stableSlots"]=[]
        time.sleep(2)
        capture_tool = FFMPEG
        if chassis_source:
            video = output.with_suffix(".mp4")
            subprocess.run([str(capture_tool),"-loglevel","error","-y","-filter_complex",
                "gfxcapture=window_title=^Americas:window_exe=larp,hwdownload,format=bgra,scale=960:-2,fps=8",
                "-an","-t","48","-c:v","libx264","-pix_fmt","yuv420p",str(video)],timeout=70,check=True)
            return
        subprocess.run([str(capture_tool),"-v","error","-y","-filter_complex",
            "gfxcapture=window_title=^Americas:window_exe=larp,hwdownload,format=bgra,scale=960:-2",
            "-frames:v","1",str(output.with_suffix(".jpg"))],timeout=20,check=True)
    finally:
        if chassis_source:
            if camera_sweep:
                result["cameraSamples"]=[line for line in stock_log.read_text(errors="replace").splitlines() if "SDK_VIEW phase=" in line]
                result["wheelSamples"]=[line for line in stock_log.read_text(errors="replace").splitlines()
                                         if "SDK_WHEEL t=" in line]
            if drive_samples:
                result["driveSamples"]=[line for line in stock_log.read_text(errors="replace").splitlines()
                                        if "SDK_DRIVE t=" in line]
            paths = [BIN.parent/"logs/play.log", BIN.parent/"logs/play.log.err"]
            if brake_trial:
                result["pedalEvents"]=[line for path in paths if path.is_file() for line in path.read_text(errors="replace").splitlines() if "SDK_PAD " in line]
            result["completedReads"] = [line for path in paths if path.is_file()
                for line in path.read_text(errors="replace").splitlines()
                if "loose Phoenix ReadFile completed" in line]
        if startup_order and (work/"order.log").exists():
            result["order"]=[line for line in (work/"order.log").read_text(errors="replace").splitlines() if line.startswith("ORDER_")]
        if factory_decisions and (work/"factory.log").exists():
            result["factoryEvents"]=[l for l in (work/"factory.log").read_text(errors="replace").splitlines()
                                     if l.startswith(("SDK_FACTORY ","SDK_ASSOC ","SDK_PUBLISH "))]
        if capture_draws:
            logs = [BIN.parent/"logs/play.log",BIN.parent/"logs/play.log.err"]
            result["archiveReads"] = [line for log_path in logs if log_path.is_file()
                                      for line in log_path.read_text(errors="replace").splitlines()
                                      if "SDK_DRAW_RESOURCE" in line]
        if os.environ.get("VEHICLE_SDK_WATCH_PICKS"):
            trace_file = work/"texture-picks.log"
            with trace_file.open("w") as trace:
                for source in (BIN.parent/"logs/play.log",BIN.parent/"logs/play.log.err"):
                    if source.is_file():
                        with source.open(errors="replace") as log:
                            trace.writelines(line for line in log if "picks watch" in line or "SDK_STORE_PAGE_READ" in line)
            result["texturePicks"] = str(trace_file)
        output.write_text(json.dumps(result,indent=2))
        if debugger is not None and debugger.poll() is None:
            debugger.terminate()
            debugger.wait(timeout=20)
        if manual_drive and result.get("entered") and runner_pid() == result["pid"]:
            print("Manual inspection active, PID", result["pid"], flush=True)
            while runner_pid() == result["pid"]:
                time.sleep(5)
        else:
            stop_runner()
        for path,old,new in zip((menu,runtime),original,replacements):
            if path.read_bytes()==new:path.write_bytes(old)
        resources.close()
        trial.unlink(missing_ok=True)
        if not manual_drive:
            launch()


if __name__=="__main__":run()
