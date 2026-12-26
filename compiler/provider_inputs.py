"""Read only recognized, already exposed provider data. No native container decoder."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zipfile

# Verified split of the baseline PSIN. The second boundary describes a suffix,
# not a claim about a particular native archive layout.
PREFIX = "1559ef868c5caaf406f3ad77e7f1ae658080b71c56e11e29614a0b2121d041de"
SUFFIX = "ce1f47d75a1bc6232778f8d2a84ea3d2c9a3e7d8cbc38e49dc6ef0f4204f31fd"


def sixng_installation():
    """Locate a CLI without executing anything from the game directory."""
    roots = [os.environ.get("SIXNG_HOME"), *os.get_exec_path(),
             str(Path.home() / ".cargo" / "bin")]
    for root in roots:
        if root and Path(root).is_absolute():
            exe = Path(root) / "sixng.exe"
            if exe.is_file():
                return exe
    return None


def sixng_stock_export(directory):
    """Consume only the known stock entry of an authorized SixNG output tree."""
    from reference_data import validated_changeset

    folder = Path(directory)
    if not folder.is_absolute():
        raise ValueError("Select an absolute SixNG output directory")
    root = folder.resolve(strict=True)
    common = root / "toc_files" / "common"
    index = common / "index.jsonl"
    xml = common / "000012290.xml"
    for path in (index, xml):
        if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
            raise ValueError("Invalid SixNG output path")
    if index.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Unexpected SixNG index size")
    with index.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if isinstance(row, dict) and row.get("row") == 173 and (
                row.get("file"), row.get("offset"), row.get("unpacked"), row.get("check")
            ) == (xml.name, 0x12290, 1590, "inflated"):
                data = validated_changeset(xml)
                return materialize(data, hashlib.sha256(data).hexdigest(), ".meta")
    raise ValueError("Missing supported SixNG stock entry")


def fetch_stock_changeset(port, *, authorized_provider_port=None):
    """Request only the stock logical resource from an opted-in local host."""
    from http.client import HTTPConnection
    from reference_data import CHANGESET_LIMIT, changeset_from_bytes

    if authorized_provider_port != port:
        raise ValueError("Confirm authorization before contacting the local stock provider")
    if not port.isascii() or not port.isdecimal() or len(port) > 5 or not 1 <= int(port) <= 65535:
        raise ValueError("Invalid local stock provider port")
    connection = HTTPConnection("127.0.0.1", int(port), timeout=5)
    try:
        connection.request("GET", "/v1/stock/1.0.2.1/common/changesets/ccs_core_vehicle_nonrpf.meta",
                           headers={"Accept": "application/xml", "Connection": "close"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError(f"Local stock provider returned HTTP {response.status}")
            length = response.getheader("Content-Length", "")
            if (response.getheader("Transfer-Encoding") is not None
                    or response.getheader("Content-Encoding", "identity") != "identity"
                    or not length.isascii() or not length.isdecimal()
                    or not 1 <= int(length) <= CHANGESET_LIMIT):
                raise ValueError("Expected bounded uncompressed XML with Content-Length")
            data = response.read(int(length))
            if len(data) != int(length):
                raise ValueError("Incomplete stock provider response")
    finally:
        connection.close()
    changeset_from_bytes(data)
    return materialize(data, hashlib.sha256(data).hexdigest(), ".meta")


def catalog_from_levels(archive):
    """Read the fixed, unencrypted catalog streams for the supported title build."""
    from resource_packer import ResourcePacker

    layout = json.loads(Path(__file__).with_name("catalog-prefix.json").read_text(encoding="utf-8"))
    _, sections = ResourcePacker.extract_streams(archive, layout)
    return materialize(b"".join(sections), PREFIX, ".psin")


def materialize(data, digest, suffix):
    from game_resources import check_output, home
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("The reconstructed input does not match the supported build.")
    import workspace_paths
    folder = workspace_paths.root(home()) / "GameData" / "VerifiedInputs"
    check_output(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (digest + suffix)
    if path.is_file() and not path.is_symlink() and path.stat().st_size == len(data) and path.read_bytes() == data:
        return path
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        pending = Path(tmp.name)
    try:
        pending.write_bytes(data)
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)
    return path


class ExposedInputs:
    def __init__(self):
        from reference_data import CATALOG_SHA, changeset_checksums
        self.changesets = changeset_checksums()
        self.expected = {581576: CATALOG_SHA, 458752: PREFIX, 122824: SUFFIX, **self.changesets}
        self.parts = {}
        self.compatible_xml = None

    def inspect(self, size, stream):
        key = self.expected[size]
        if key in self.parts:
            return
        data = stream.read(size + 1)
        if len(data) == size and hashlib.sha256(data).hexdigest() == key:
            self.parts[key] = data

    def bundle(self, path):
        # Plain provider exports only. Never unpack names to disk, read protected
        # members, follow entries as filesystem paths or recurse into archives.
        if path.stat().st_size > 64 * 1024**2:
            return
        from reference_data import CHANGESET_NAMES, CHANGESET_LIMIT, changeset_from_bytes

        with zipfile.ZipFile(path) as archive:
            if len(archive.filelist) > 4096:
                return
            budget = 32 * 1024**2
            for item in archive.infolist():
                named_xml = (item.filename.rsplit("/", 1)[-1].casefold() in CHANGESET_NAMES
                             and 0 < item.file_size <= CHANGESET_LIMIT)
                if item.flag_bits & 1 or item.is_dir() or (item.file_size not in self.expected and not named_xml):
                    continue
                if item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    continue
                budget -= item.file_size + item.compress_size
                if budget < 0:
                    break
                with archive.open(item) as stream:
                    if named_xml:
                        try:
                            self.compatible_xml = changeset_from_bytes(stream.read(CHANGESET_LIMIT+1))
                        except ValueError:
                            pass
                    else:
                        self.inspect(item.file_size, stream)

    def startup_bytes(self):
        for key in self.changesets.values():
            if key in self.parts:
                return self.parts[key]
        return self.compatible_xml

    def complete(self, matches, notes):
        catalog = self.expected[581576]
        xml = next((key for key in self.changesets.values() if key in self.parts), None)
        if not matches["catalog"] and catalog not in self.parts:
            if PREFIX in self.parts and SUFFIX in self.parts:
                self.parts[catalog] = self.parts[PREFIX] + self.parts[SUFFIX]
                notes.append("Reassembled both verified catalog sections.")
            elif PREFIX in self.parts:
                catalog = PREFIX
                notes.append("The verified 458,752-byte catalog prefix supplies all linker data.")
            elif SUFFIX in self.parts:
                notes.append("The catalog suffix alone has no linker data. Supply the verified prefix or complete PSO.")
        if xml is None and self.compatible_xml is not None:
            xml = hashlib.sha256(self.compatible_xml).hexdigest()
            self.parts[xml] = self.compatible_xml
        catalog_extension = ".psin" if catalog == PREFIX else ".pso"
        for field, key, suffix in (("catalog", catalog, catalog_extension), ("changeset", xml, ".meta")):
            if not matches[field] and key in self.parts:
                matches[field].append(materialize(self.parts[key], key, suffix))
                notes.append("Verified and cached " + field + " from authorized local inputs.")


def selected_export(path):
    """Read only stock startup bytes, including from an ordinary provider ZIP."""
    from reference_data import validated_changeset
    import zlib
    path = Path(path)
    if path.suffix.casefold() != ".zip":
        return validated_changeset(path)
    exposed = ExposedInputs()
    try:
        exposed.bundle(path)
    except (EOFError, RuntimeError, zipfile.BadZipFile, zlib.error) as exc:
        raise ValueError("Unreadable provider ZIP. Choose an authorized original META/XML.") from exc
    data = exposed.startup_bytes()
    if not data:
        raise ValueError("No matching original startup META/XML in this ZIP. Select the readable stock export.")
    return data


def remember_export(content):
    """Keep an independent, verified export distinct from an archive-bound read."""
    from game_resources import write_json
    from reference_data import changeset_from_bytes
    data = changeset_from_bytes(content)
    path = materialize(data, hashlib.sha256(data).hexdigest(), ".meta")
    origin = path.with_suffix(".meta.source.json")
    write_json(origin, {"manual": True})
    return path
