"""Developer-only preparation of a private offline test pack. No downloads or builds."""
import argparse
from pathlib import Path
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vehicle_runtime import managed_player, player


def pack(target, source, output):
    source = source.absolute()
    output = output.absolute()
    files = managed_player.inventory(target, source / managed_player.MANIFEST)
    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Keep the output separate from the input.")
    output.mkdir(exist_ok=True, parents=True)
    path = output / managed_player.archive(target).name
    if path.exists():
        raise FileExistsError(path)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        draft = Path(temp) / path.name
        with zipfile.ZipFile(draft, "x", zipfile.ZIP_DEFLATED) as z:
            for name, checksum in sorted(files.items()):
                src = source / name
                if not player.exact(src, checksum):
                    raise ValueError("Unexpected input for " + name)
                z.writestr(zipfile.ZipInfo(name), src.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
        test = Path(temp) / "verify"
        test.mkdir()
        managed_player.unpack(target, draft, test, lambda: False)
        draft.rename(path)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=managed_player.INVENTORIES)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(pack(args.target, args.source, args.output))
