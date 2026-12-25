"""Assemble a private review candidate. Never upload, sign or grant launch consent."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import zipfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from vehicle_runtime import player, player_component as component, source_player as source


def package(target, directory, *, notices=None):
    """Export only the verified executable, runtime manifest, dependencies and notices."""
    record = source.cached(target)
    root = source._cache(target)
    names = {name: root / name for name in component.package_names(target)}
    if notices is not None:
        for name in component.NOTICES:
            path = notices / Path(name).name
            player.regular(path)
            if not path.is_file() or not 0 < path.stat().st_size <= 2 * 1024**2:
                raise ValueError("Missing or invalid notice " + name)
            names[name] = path
    directory.mkdir(exist_ok=True, parents=True)
    dest = directory / component.filename(target)
    if dest.exists():
        raise FileExistsError(dest)
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        path = Path(tmp) / dest.name
        with zipfile.ZipFile(path, "x") as z:
            for name, file in sorted(names.items()):
                player.regular(file)
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        candidate = component.Pin(record["recipe"], record["host"], record["manifest"],
                                  player.digest(path), path.stat().st_size, notices=notices is not None)
        component.extract(target, candidate, path, Path(tmp) / "Player", lambda: False)
        path.rename(dest)
    return candidate


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=source.RECIPES)
    parser.add_argument("directory", type=lambda p: Path(p).resolve())
    parser.add_argument("--notices", type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    print(json.dumps(vars(package(**vars(args))), indent=2))
