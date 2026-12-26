"""Read the supported stock resources through existing verified local readers."""
import hashlib
import json
from pathlib import Path
import stat


ARCHIVES = ("common.rpf", "levels.rpf", "packs.rpf", "data.rpf")
STARTUP_CONSENT_REQUIRED = ("Confirm authorized resource processing before reading the protected "
                            "stock startup META/XML, or select an existing authorized file.")


def file_stamp(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info,"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Expected ordinary original game file {path.name}")
    return [info.st_size,info.st_mtime_ns,info.st_ctime_ns,info.st_dev,info.st_ino]


def source_digest(path):
    """Hash the actual source bytes consumed by the supported readers on network shares."""
    name=path.name.casefold()
    if name=="data.rpf":
        from handling_catalog import original
        return hashlib.sha256(original(path)).hexdigest()
    if name not in ("levels.rpf","packs.rpf"):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").hexdigest()
    manifests=Path(__file__).parent
    specs=json.loads((manifests/"streams.json").read_text(encoding="utf-8"))
    ranges=[(entry["offset"],entry["stored"]) for spec in specs.values()
            if spec["archive"]==name for entry in spec["streams"]]
    if name=="levels.rpf":
        catalog=json.loads((manifests/"catalog-prefix.json").read_text(encoding="utf-8"))
        ranges.extend((entry["offset"],entry["stored"]) for entry in catalog["streams"])
    else:
        from metadata_control import ENTRY,STORED
        ranges.append((ENTRY,STORED))
    digest=hashlib.sha256()
    with path.open("rb") as stream:
        for offset,size in sorted(set(ranges)):
            stream.seek(offset)
            data=stream.read(size)
            if len(data)!=size:
                raise ValueError(f"Incomplete supported resource in {path.name}")
            digest.update(data)
    return digest.hexdigest()


def remote_path(path):
    return str(path).startswith("\\\\")


def source_stamp(path):
    stamp=file_stamp(path)
    if not remote_path(path):
        return stamp
    # Some shared filesystems assign a transient inode to every open. Keep
    # stable metadata and prove the relevant contents instead of trusting it.
    content=source_digest(path)
    if file_stamp(path)[:4]!=stamp[:4]:
        raise ValueError(f"Original {path.name} changed during preparation.")
    return stamp[:4]+[content]


class LocalGameResources:
    """One read-only provider for the explicitly supported build and resource set.

    The clear/authorized SixNG reader supplies the stock changeset; the existing
    measured stream readers supply the catalog, fragments and handling dataset.
    No directory-wide extraction or arbitrary protected resource access is added.
    """
    def __init__(self,title,*,home=None):
        from game_resources import home as configured_home
        self.title=Path(title).absolute()
        self.home=home or configured_home()
        file_stamp(self.title)

    def verify_title(self):
        from vehicle_runtime.compatibility import TITLE
        with self.title.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=TITLE:
                raise ValueError("The game executable does not match supported title build 1.0.2.1. Select the compatible original game files.")

    def archive(self,name):
        if name not in ARCHIVES:
            raise ValueError("Unsupported stock archive")
        path=self.title.with_name(name)
        if not path.is_file():
            raise ValueError(f"Missing original {name} beside the selected game executable.")
        file_stamp(path)
        return path

    def snapshot(self):
        files={"title":source_stamp(self.title),"directory":str(self.title.parent)}
        for name in ARCHIVES:
            path=self.title.with_name(name)
            files[name]=source_stamp(path) if path.exists() else None
        return files

    def _origin(self,archive):
        return {"title":str(self.title),"titleStamp":source_stamp(self.title),
                "archive":archive,"archiveStamp":source_stamp(self.archive(archive))}

    def _cache_folder(self):
        import workspace_paths
        from game_resources import check_output
        folder=workspace_paths.root(self.home)/"GameData"/"VerifiedInputs"
        check_output(folder)
        return folder

    def input_current(self,path,archive,*,allow_unbound=True):
        sidecar=Path(path).with_suffix(Path(path).suffix+".source.json")
        if not sidecar.exists():
            return allow_unbound
        try:
            file_stamp(sidecar)
            info=json.loads(sidecar.read_text(encoding="utf-8"))
            if info=={"manual":True}:
                return allow_unbound
            return info==self._origin(archive)
        except (OSError,ValueError,TypeError):
            return False

    def _read_cached(self,archive,hashes,suffix,validate,*,allow_unbound=True):
        folder=self._cache_folder()
        for expected in hashes:
            path=folder/(expected+suffix)
            if not path.is_file():
                continue
            try:
                file_stamp(path)
                if not self.input_current(path,archive,allow_unbound=allow_unbound):
                    continue
                validate(path)
            except (OSError,ValueError,TypeError):
                continue
            return path
        return None

    def _remember(self,path,archive,before):
        from game_resources import write_json
        if self._origin(archive)!=before:
            raise ValueError(f"Original {archive} changed during preparation. Retry with the unchanged game files.")
        write_json(path.with_suffix(path.suffix+".source.json"),before)
        return path

    def cached_changeset(self):
        from reference_data import changeset_checksums,CHANGESET_CANONICAL_SHA,validated_changeset
        return self._read_cached("common.rpf",[*changeset_checksums().values(),CHANGESET_CANONICAL_SHA],
                                 ".meta",validated_changeset)

    def restore_changeset(self, content, snapshot):
        """Re-cache an indexed stock copy only while its original files still match."""
        from reference_data import changeset_from_bytes
        from provider_inputs import materialize
        before = self._origin("common.rpf")
        if not isinstance(snapshot, dict) or snapshot != self.snapshot():
            raise ValueError("Original resources changed since preparation.")
        data = changeset_from_bytes(content)
        path = materialize(data, hashlib.sha256(data).hexdigest(), ".meta")
        return self._remember(path, "common.rpf", before)

    def changeset(self,*,authorized_protected_read=False):
        from sixng_clear_changeset import ProtectedArchive,stock_entry
        from provider_inputs import materialize
        from reference_data import validated_changeset
        cached=self.cached_changeset()
        if cached is not None:
            return cached,"Reused a verified workspace startup META/XML."
        before=self._origin("common.rpf")
        try:
            with self.archive("common.rpf").open("rb") as stream:
                data=stock_entry(stream)
        except ProtectedArchive:
            if authorized_protected_read is not True:
                raise ValueError(STARTUP_CONSENT_REQUIRED)
            from native_changeset import prepare_protected_changeset
            path=Path(prepare_protected_changeset(self.title))
            data=validated_changeset(path)
            message="Prepared and verified the stock startup XML with the integrated SixNG reader."
        else:
            message="Prepared the verified stock startup changeset from clear common.rpf."
        path=materialize(data,hashlib.sha256(data).hexdigest(),".meta")
        return self._remember(path,"common.rpf",before),message

    def cached_catalog(self):
        from reference_data import CATALOG_SHA,catalog_checksums,validated_input
        verify=lambda path:validated_input(path,catalog_checksums().values(),"component catalog")
        return (self._read_cached("levels.rpf",catalog_checksums().values(),".psin",verify)
                or self._read_cached("levels.rpf",(CATALOG_SHA,),".pso",verify))

    def catalog(self):
        from provider_inputs import catalog_from_levels
        cached=self.cached_catalog()
        if cached is not None:
            return cached,"Reused a verified workspace component catalog."
        before=self._origin("levels.rpf")
        path=catalog_from_levels(self.archive("levels.rpf"))
        return self._remember(path,"levels.rpf",before),"Prepared the verified component catalog prefix from levels.rpf."

    def reference_sections(self,name,spec=None):
        from resource_packer import ResourcePacker
        if spec is None:
            layout=json.loads(Path(__file__).with_name("streams.json").read_text(encoding="utf-8"))
            if name not in layout:
                raise ValueError("Unsupported stock reference resource")
            spec=layout[name]
        _,sections=ResourcePacker.extract_streams(self.archive(spec["archive"]),spec)
        return sections

    def stock_identities(self):
        from reference_data import stock_index
        return stock_index(self.archive("packs.rpf"))

    def cached_handling(self):
        from handling_catalog import STOCK
        def verify(path):
            if path.stat().st_size>4*1024**2 or hashlib.sha256(path.read_bytes()).hexdigest()!=STOCK:
                raise ValueError("Cached stock handling catalog failed verification")
        return self._read_cached("data.rpf",(STOCK,),".handling",verify,allow_unbound=False)

    def handling(self):
        from handling_catalog import original,STOCK
        from provider_inputs import materialize
        cached=self.cached_handling()
        if cached is not None:
            data=cached.read_bytes()
            if hashlib.sha256(data).hexdigest()!=STOCK:
                raise ValueError("Cached stock handling catalog changed")
            return data
        before=self._origin("data.rpf")
        data=original(self.archive("data.rpf"))
        path=materialize(data,STOCK,".handling")
        self._remember(path,"data.rpf",before)
        return data
