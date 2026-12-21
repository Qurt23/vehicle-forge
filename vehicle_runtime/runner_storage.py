"""Reuse a verified launcher profile while keeping Forge startup resources isolated."""
import os
from pathlib import Path
import tempfile
import shutil
from contextlib import ExitStack

from project import digest, load, save
from .library import ordinary_path
from . import runners
from .package_storage import scan, copy_verified


def identity(executable):
    checksum = digest(executable)
    name, _ = runners.HOSTS.get(checksum, (None, 0))
    spec = runners.PROFILES.get(name)
    if spec:
        return spec.profile_id
    local = runners.approval(executable, checksum)
    return local["runner"] if local else None


def launcher_storage(executable, original_game):
    """Use launcher paths only when its executable and game match verified inputs."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    try:
        config = load(Path(appdata)/"app.skuza.vodka/launcher-config.json")
        paths = config["paths"]
        launcher = Path(paths["larpExe"])
        if not launcher.is_absolute():
            return None
        ordinary_path(launcher)
        target = identity(executable)
        if not target or target != identity(launcher):
            return None
        original_game = original_game.resolve(strict=True)
        if Path(paths["gameDir"]).resolve(strict=True) != original_game:
            return None
        cache = Path(paths["cacheDir"])
        data = Path(paths["dataDir"])
        for path in (cache, data):
            if not path.is_absolute():
                return None
            ordinary_path(path)
            if not path.is_dir() or path.is_relative_to(original_game) or original_game.is_relative_to(path):
                return None
        return launcher, cache, data, config
    except (OSError, ValueError, TypeError, KeyError):
        return None


def inventory(folder):
    if not folder.exists():
        return {}
    return {rel.as_posix():digest(path) for path,rel,info in scan(folder,Path()) if info is not None}


def check_previous_saves(private, data, marker):
    title = Path(runners.PROVIDER).parts[1]
    ordinary_path(marker, missing=True)
    local = inventory(private/title/"saves")
    if not local:
        return local
    current = inventory(data/title/"saves")
    if marker.is_file():
        previous = load(marker)
        if previous == {"data":str(data),"privateSaves":local}:
            return local  # The old private copy is unchanged since switching to the shared saves.
    if any(current.get(name) != checksum for name,checksum in local.items()):
        raise ValueError("Studio and the launcher contain different savegames. Back up both save folders and reconcile them with the launcher's save manager before continuing.")
    return local


OWNER = ".vehicleforge-provider.json"


def publish_provider(source, destination):
    """Publish only Forge's managed provider namespace in the canonical data directory."""
    expected = inventory(source)
    if not expected or OWNER in expected:
        raise ValueError("Invalid private startup provider")
    # Create only the path beneath the validated launcher data directory.
    for folder in reversed((destination.parent,*destination.parent.parents)):
        ordinary_path(folder, missing=True)
        if not folder.exists():
            folder.mkdir()
    ordinary_path(destination, missing=True)
    if destination.exists():
        actual = inventory(destination)
        owner = destination/OWNER
        if not owner.is_file():
            raise ValueError("Existing Vise add-on provider belongs to another installation. Back it up and remove that provider before launching through Studio.")
        actual.pop(OWNER)
        if load(owner) != {"schema":1,"files":actual}:
            raise ValueError("Existing Vise add-on provider has changed. Back it up before replacing it.")
        if actual == expected:
            return
    temp = Path(tempfile.mkdtemp(prefix=".forge-provider-",dir=destination.parent))
    pending, backup = temp/"incoming", temp/"previous"
    committed = False
    try:
        for path,rel,info in scan(source,Path()):
            target = pending/rel
            if info is None:
                target.mkdir()
            else:
                copy_verified(path,target)
        if inventory(pending) != expected:
            raise ValueError("Startup provider verification failed")
        save(pending/OWNER,{"schema":1,"files":expected})
        with ExitStack() as transaction:
            if destination.exists():
                def restore():
                    if backup.exists():
                        backup.rename(destination)
                transaction.callback(restore)
                destination.rename(backup)
            def undo():
                if not pending.exists() and destination.exists():
                    destination.rename(pending)
            transaction.callback(undo)
            pending.rename(destination)
            transaction.pop_all()
            committed = True
    finally:
        if committed or not backup.exists():
            # Keep the original managed provider if rollback itself could not finish.
            shutil.rmtree(temp,ignore_errors=True)


def apply_launcher_settings(config, env, launcher):
    """Map verified launcher presentation options; keep startup and plugin policies separate."""
    launch = config.get("launch", {})
    for key, name, default in (("rt","LARP_RT","hardware"),
                               ("resolution","LARP_RESOLUTION","default"),
                               ("dlssPreset","LARP_DLSS_PRESET","default"),
                               ("gameLanguage","LARP_GAME_LANGUAGE","auto"),
                               ("subrenderWorkers","LARP_SUBRENDER_WORKERS",None),
                               ("mipBias","LARP_MIP_BIAS",None),
                               ("keptMipsMb","LARP_KEPT_MIPS_MB",None),
                               ("dstorageCacheGb","LARP_DSTORAGE_CACHE_GB",None)):
        value = launch.get(key,default)
        if type(value) in (str,int,float) and value not in ("", "default", "auto"):
            env[name] = str(value)
    for key, name, default in (("ultrawide","LARP_ULTRAWIDE",False),
                               ("lazyPipelines","LARP_LAZY_PIPELINES",False),
                               ("perfOverlay","LARP_PERF_OVERLAY",False)):
        value = launch.get(key, default)
        if isinstance(value,bool):
            env[name] = "1" if value else "0"
    for key,name,active in (("vsync","LARP_VSYNC",True),
                            ("asyncCompute","LARP_ASYNC_COMPUTE",False),
                            ("hidePipelineBanner","LARP_HIDE_PIPELINE_BANNER",True)):
        if launch.get(key) is active:
            env[name] = "1" if active else "0"
    if launch.get("allowTearing") is False:
        env["LARP_NO_TEARING"] = "1"
    for key,name in (("bindings","LARP_MNK_BINDINGS"),("shaderReplace","LARP_SHADER_REPLACE")):
        path = Path(config["paths"].get(key) or ".")
        if path.is_absolute() and path.exists():
            ordinary_path(path)
            env[name] = str(path)
    # The prepared bridge may live in a different folder from the stock executable.
    # Reuse the stock installation's optional renderer and input dependencies.
    for name,folder,file in (("LARP_DLSS_PATH","dlss","nvngx_dlss.dll"),
                             ("LARP_FSR_PATH","fsr","amd_fidelityfx_loader_dx12.dll"),
                             ("LARP_XESS_PATH","xess","libxess.dll"),
                             ("LARP_STREAMLINE_DIR","streamline","sl.interposer.dll"),
                             ("LARP_SDL_PATH","","SDL3.dll")):
        path = launcher.parent/folder
        if (path/file).is_file():
            ordinary_path(path/file)
            env.setdefault(name,str(path))
    replacement = launcher.parent/"shader-replace"
    if replacement.is_dir():
        ordinary_path(replacement)
        env.setdefault("LARP_SHADER_REPLACE",str(replacement))


def reuse(executable, original_game, env, idle, provider):
    private = Path(env["LARP_DATA_DIR"])
    marker = private.parent/"shared-player-data.json"
    ordinary_path(marker, missing=True)
    storage = launcher_storage(executable, original_game)
    if storage is None:
        if marker.exists():
            raise ValueError("The matching VODKA launcher data is unavailable. Reconnect its storage or restore the matching executable and game paths in the launcher before starting Studio's game.")
        return provider
    launcher, cache, data, config = storage
    idle({"process": launcher.name})
    if private == data:
        raise ValueError("Runner session must retain a separate Forge startup snapshot")
    local = check_previous_saves(private,data,marker)
    shared_provider = data.joinpath(*Path(runners.PROVIDER).parts[1:])
    publish_provider(provider,shared_provider)
    save(marker,{"data":str(data),"privateSaves":local})
    env["LARP_DATA_DIR"] = str(data)
    env["LARP_CACHE_DIR"] = str(cache)
    apply_launcher_settings(config,env,launcher)
    print("Using existing launcher saves, settings and cache. Forge startup snapshot remains private.",flush=True)
    return shared_provider
