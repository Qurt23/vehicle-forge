"""Read the launcher's live presentation policy without writing into its installation."""
import ctypes
import os
from pathlib import Path
import tempfile

from .library import ordinary_path
from project import digest, load, save


def display_pixels():
    """Physical primary display size, independent of the Studio window's DPI scale."""
    if os.name == "nt":
        user = ctypes.WinDLL("user32")
        gdi = ctypes.WinDLL("gdi32")
        user.GetDC.restype = ctypes.c_void_p
        dc = ctypes.c_void_p(user.GetDC(None))
        if dc:
            try:
                width, height = (gdi.GetDeviceCaps(dc, n) for n in (118, 117))
                if width > 0 and height > 0:
                    return width, height
            finally:
                user.ReleaseDC(None, dc)
    return None


def automatic_resolution(console, display):
    """Match launcher Auto policy, including the Series S pixel budget."""
    if not display or console not in ("series-s", "series-x"):
        return None
    width, height = display
    cap = 3840 * 2400 if console == "series-x" else 2560 * 1440
    sizes = ((3840, 2400), (3840, 2160), (3440, 1440), (2560, 1600), (2560, 1440),
             (1920, 1200), (1920, 1080), (1680, 1050), (1664, 936), (1280, 800), (1280, 720))
    sizes = [(w * height == h * width, w * h, f"{w}x{h}") for w, h in sizes
             if w <= width and h <= height and w * h <= cap]
    return max(sizes)[2] if sizes else "1280x720"


def options(config):
    """Only supported Play switches. No shell, arbitrary arguments or title paths."""
    from .launcher_link import checked_options
    lmb = "lmbConfig" in config
    launch = config.get("launch", {})
    result = []
    console = launch.get("console")
    if console is not None:
        result.extend(("--console", console))
    for key, switch in (("streamBudget", "--stream-budget"), ("cardBudget", "--card-budget")):
        amount = launch.get(key)
        if amount is not None:
            if type(amount) is not int or not 0 <= amount <= 0xffffffff:
                raise ValueError("Check memory budgets in the selected launcher.")
            if amount or not lmb:
                result.extend((switch, str(amount)))
    result.append("--")
    if not lmb and launch.get("skipIntro", True) is True:
        result.append("-skipToIIS")
    return checked_options(result)


def apply_vodka(launch, env):
    """Read only fields controlled by the launcher. Keep unrelated inherited values."""
    resolution = launch.get("resolution")
    wide = launch.get("ultrawide") is True and resolution in (None, "default")
    if resolution == "default" or (resolution is None and launch.get("console") and not wide):
        if wide:
            env.pop("LARP_RESOLUTION", None)
        else:
            size = automatic_resolution(launch.get("console", "series-x"), display_pixels())
            if size:
                env["LARP_RESOLUTION"] = size
    elif isinstance(resolution, str) and resolution:
        env["LARP_RESOLUTION"] = resolution
    if "ultrawide" in launch or resolution:
        env["LARP_ULTRAWIDE"] = str(int(wide))
    for key, name in (("rt","RT"), ("dlssPreset","DLSS_PRESET"), ("gameLanguage","GAME_LANGUAGE"),
                      ("subrenderWorkers","SUBRENDER_WORKERS"), ("mipBias","MIP_BIAS"),
                      ("keptMipsMb","KEPT_MIPS_MB"), ("dstorageCacheGb","DSTORAGE_CACHE_GB"),
                      ("dsLightbar","DS_LIGHTBAR"), ("dsTriggerStrength","DS_TRIGGER_STRENGTH")):
        if key in launch:
            value = launch[key]
            if type(value) in (str,int,float) and value not in ("", "default", "auto", "dynamic") and not (
                    key == "subrenderWorkers" and value == 0):
                env["LARP_" + name] = str(value)
            else:
                env.pop("LARP_" + name, None)
    for key, name in (("lazyPipelines","LAZY_PIPELINES"), ("perfOverlay","PERF_OVERLAY"),
                      ("rainFix","RAIN_FIX")):
        if isinstance(launch.get(key), bool):
            env["LARP_" + name] = str(int(launch[key]))
    for key, name, active, value in (
            ("vsync","VSYNC",True,"1"), ("asyncCompute","ASYNC_COMPUTE",False,"0"),
            ("hidePipelineBanner","HIDE_PIPELINE_BANNER",True,"1"),
            ("allowTearing","NO_TEARING",False,"1"), ("noLetterbox","NO_LETTERBOX",True,"1"),
            ("weatherFix","WEATHER_FIX",True,"1"), ("dsTriggers","DS_TRIGGERS",False,"0"),
            ("dsHaptics","DS_HAPTICS",False,"0")):
        if launch.get(key) is active:
            env["LARP_" + name] = value
        elif key in launch:
            env.pop("LARP_" + name, None)
    control = launch.get("dsInput")
    if control == "auto":
        env.pop("LARP_DUALSENSE", None)
        env.pop("LARP_DS_SDL", None)
    if control in ("native", "sdl"):
        env["LARP_DUALSENSE"] = "native" if control == "native" else "auto"
        env["LARP_DS_SDL"] = "0" if control == "native" else "1"
    if launch.get("gpuCrashDiagnostics") is True:
        env["LARP_D3D12_DRED"] = "1"


def sync_settings(source, destination):
    """Refresh a single isolated settings file. Keep game-side edits until the source changes."""
    from .package_storage import copy_verified
    if not source.exists():
        return
    ordinary_path(source)
    if not source.is_file():
        raise ValueError('Choose an ordinary launcher settings file.')
    if source.stat().st_size > 4 * 1024**2:
        raise ValueError("Unexpected launcher settings size.")
    for path in reversed((destination.parent, *destination.parent.parents)):
        ordinary_path(path, missing=True)
        if not path.exists():
            path.mkdir()
    receipt = destination.with_name(destination.name + ".source.json")
    for item in (destination, receipt):
        ordinary_path(item, missing=True)
        if item.exists() and (item.stat().st_nlink != 1 or not item.is_file()):
            raise ValueError("Choose unlinked private settings files.")
    if destination.resolve() == source.resolve():
        raise ValueError("Keep the launcher configuration outside the private session.")
    checksum = digest(source)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        pending = Path(tmp)
        if destination.exists():
            last = load(receipt).get("source") if receipt.exists() else None
            if last == checksum:
                return
            current = digest(destination)
            if current != checksum and current != last:
                # The player changed its own preferences. Save them before importing
                # a newer launcher configuration. Never write into the original folder.
                previous = destination.with_name(destination.name + "." + current + ".previous")
                ordinary_path(previous, missing=True)
                if not previous.exists():
                    copy_verified(destination, pending / "previous")
                    (pending / "previous").rename(previous)
                if digest(previous) != current:
                    raise ValueError("Private setting backup failed verification.")
        copy_verified(source, pending / "settings")
        if digest(pending / "settings") != checksum:
            raise ValueError("The launcher settings changed during startup. Retry Play.")
        save(pending / "receipt", {"source": checksum})
        (pending / "settings").replace(destination)
        (pending / "receipt").replace(receipt)
