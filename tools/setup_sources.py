"""Local acquisition of documented source prerequisites for the setup wizard."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from vehicle_runtime.local_pairing import RUNNER_PROFILES
from vehicle_runtime.compatibility import COMPONENTS
from project import digest
from .runner_architecture import inspect_source


def git(*args):
    try:
        return subprocess.check_output(["git","--no-replace-objects",*map(str,args)],
                                       text=True,encoding="utf-8",stderr=subprocess.STDOUT,
                                       creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError("Source preparation failed. Check the connection or choose a compatible local source folder.\n"+
                         (exc.output or "").strip()[-1000:]) from exc


def checkout(parent,name,url,revision=None):
    target=parent/name
    if target.exists():
        if revision and git("-C",target,"rev-parse","HEAD")!=revision:
            raise ValueError(f"{name} source folder does not match the selected release. Choose a matching local checkout.")
        git("-C",target,"rev-parse","HEAD")
        return target
    with tempfile.TemporaryDirectory(prefix=".source-",dir=parent) as temp:
        stage=Path(temp)/"checkout"
        git("clone","--no-checkout","--",url,stage)
        git("-C",stage,"checkout","--detach",revision or "HEAD")
        if revision and git("-C",stage,"rev-parse","HEAD")!=revision:
            raise ValueError("Downloaded source did not match the supported release")
        stage.rename(target)
    return target


def verified_profiles(path):
    if not path:
        return False
    return all((Path(path)/Path(name).name).is_file()
               and digest(Path(path)/Path(name).name)==checksum
               for name,checksum in COMPONENTS.items() if name.startswith("profiles/"))


def prepare_sources(parent,target,runner=None,vise=None,inputs=None,profiles=None,*,needs_inputs=True):
    parent=Path(parent)
    parent.mkdir(parents=True,exist_ok=True)
    if target=="larp-city":
        raise ValueError("LARP City still requires the existing reference runner configuration.")
    if not shutil.which("git"):
        raise ValueError("Install Git for Windows, restart Studio and click Prepare again.")
    if runner is None:
        url=("https://github.com/CheatoOfficial/pascalvodka.git" if target.startswith("pascal")
             else "https://github.com/skuza-oss/vodka.git")
        runner=checkout(parent,target,url,RUNNER_PROFILES[target][0])
    runner=Path(runner)
    detected,revision,_=inspect_source(runner)
    if detected!=target or revision!=RUNNER_PROFILES[target][0]:
        raise ValueError("Choose source files for the selected runner version.")
    if vise is None:
        vise=checkout(parent,"vise-forge","https://github.com/zexrox/vise-forge.git")
    vise=Path(vise)
    if not (vise/"adapters/startup/dispatcher.hpp").is_file():
        raise ValueError("Vise Forge source is incomplete. Choose its public source checkout in Advanced options.")
    if needs_inputs:
        import json
        manifest=json.loads((vise/"tools/native-headers.json").read_text(encoding="utf-8"))
        if inputs is None:
            inputs=checkout(parent,"vise-authorized","https://github.com/letilav0/VISE.git",manifest["revision"])
        inputs=Path(inputs)
        if not verified_profiles(profiles):
            # Reuse the official importer with its existing pinned fingerprint checks.
            subprocess.run([sys.executable,str(vise/"tools/import_profiles.py"),str(inputs)],
                           check=True,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            profiles=Path(os.environ["LOCALAPPDATA"])/"ViseForge"/"profiles"
            if not verified_profiles(profiles):
                raise ValueError("Required verified Vise Forge title profiles are unavailable. Choose authorized local inputs.")
    ensure_rust_target(runner)
    return runner,vise,inputs,profiles

def build_environment():
    """Find already installed build tools using their normal Windows locations."""
    env=dict(os.environ,PYTHONUNBUFFERED="1",PYTHONIOENCODING="utf-8")
    folders=[Path.home()/".cargo/bin"]
    program_files=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))
    folders.extend((program_files/"Git/cmd",program_files/"CMake/bin"))
    installer=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft Visual Studio/Installer/vswhere.exe"
    if installer.is_file():
        try:
            root=subprocess.check_output([str(installer),"-latest","-products","*","-property","installationPath"],
                                         text=True,encoding="utf-8",creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)).strip()
            if root:
                folders.append(Path(root)/"Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin")
        except (OSError,subprocess.CalledProcessError):
            pass
    env["PATH"]=os.pathsep.join([str(path) for path in folders if path.is_dir()]+[env.get("PATH","")])
    return env

def ensure_rust_target(source):
    """Reuse the pinned toolchain, installing only missing official Rust inputs."""
    import tomllib
    env=build_environment()
    rustup=shutil.which("rustup",path=env["PATH"])
    if not rustup:
        # The existing preflight also supports an independently installed Rust compiler.
        return
    config=Path(source)/"rust-toolchain.toml"
    if not config.is_file():
        return
    toolchain=tomllib.loads(config.read_text(encoding="utf-8"))["toolchain"]
    channel=toolchain["channel"]
    target="x86_64-pc-windows-msvc"
    options=dict(env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    installed=subprocess.check_output([rustup,"toolchain","list"],text=True,**options)
    if not any(line.split()[0]==channel or line.split()[0].startswith(channel+"-")
               for line in installed.splitlines() if line.strip()):
        command=[rustup,"toolchain","install",channel,"--profile","minimal","--target",target]
        for component in toolchain.get("components",[]):
            command.extend(("--component",component))
        subprocess.run(command,check=True,**options)
        return
    targets=subprocess.check_output([rustup,"target","list","--installed","--toolchain",channel],
                                    text=True,**options)
    if target not in targets.split():
        subprocess.run([rustup,"target","add","--toolchain",channel,target],check=True,**options)
