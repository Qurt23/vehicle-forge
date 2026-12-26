"""Build the startup inputs from installed packages, using only local reference data."""
import struct,zlib,hashlib,shutil
import xml.etree.ElementTree as ET
from .core import HOME,load,digest,model_hash,save
from reference_data import stock_ids, environment, validated_changeset
from pathlib import Path
from metadata_control import ENTRY,STORED,hash32
from metadata_append import BASE_SHA,pad_deflate
from startup_family import extend
from component_catalog import link_donor_info
from .library import discover, installed
from .package_storage import storage_id

def original(env):
    with Path(env["archive"]).open("rb") as f:
        f.seek(ENTRY)
        data=f.read(STORED)
    body=zlib.decompress(data)
    if hashlib.sha256(body).hexdigest()!=BASE_SHA:raise ValueError("Unexpected local donor build")
    return body,data

def valid_stream(packed, body):
    """Bound cache expansion and require the complete expected startup body."""
    if len(packed) != STORED:
        return False
    decoder = zlib.decompressobj()
    try:
        return (decoder.decompress(packed,len(body)+1) == body and
                decoder.eof and not decoder.unused_data)
    except zlib.error:
        return False


def compressed_body(cache, checksum, body):
    import tempfile
    from .library import ordinary_path
    cache.mkdir(exist_ok=True)
    ordinary_path(cache)
    dest = cache/(checksum+".deflate")
    ordinary_path(dest,missing=True)
    if dest.exists() and dest.stat().st_size == STORED:
        packed = dest.read_bytes()
        if valid_stream(packed,body):
            return packed
    import zopfli.zlib
    for iterations in (2,5,12):
        encoded=zopfli.zlib.compress(body,numiterations=iterations)
        if len(encoded)<=STORED-25:break
    with tempfile.TemporaryDirectory(dir=cache,prefix=".compress-") as work:
        pending = Path(work)/dest.name
        pending.write_bytes(pad_deflate(encoded,STORED))
        packed = pending.read_bytes()
        if not valid_stream(packed,body):
            raise ValueError("Startup compression readback failed. Check free space and retry.")
        pending.replace(dest)
    return packed


def compile_set(out,profile=None):
    profile=profile or HOME
    return _assemble(out, profile, list(discover(profile)))


def check_capacity(profile, current, source, incoming):
    """Dry-run exactly the proposed set against the bound title, without staging."""
    if not (profile / "multi-host.json").is_file():
        return None
    model = incoming["modelId"]
    proposed = [r for r in current if r["modelId"] != model] + [incoming]
    return _assemble(None, profile, proposed, replacement=(model, source))


def _assemble(out, profile, rows, *, replacement=None):
    measuring = replacement is not None
    from .stock_player import LAYERED_SCOPE
    config = profile / "multi-host.json"
    layered = config.is_file() and load(config).get("transport") == LAYERED_SCOPE
    env = environment(HOME, layered=True) if layered else environment(HOME)
    stock,packed=original(env)
    entries=sorted(rows,key=lambda m:m["modelId"])
    identities={s.zfill(16) for s in stock_ids(HOME)}
    if len(identities)!=327:raise ValueError("Invalid local stock index")
    filters={m["modelId"]:m.get("omitVisuals",[]) for m in entries}
    layouts={m["modelId"]:m.get("occupantLayout") for m in entries}
    classes={m["modelId"]:m.get("vehicleClass") for m in entries}
    keys=set()
    years={m["modelId"]:m["modelYear"] for m in entries if "modelYear" in m}
    from .library import session_labels
    localized, labels_data = session_labels(entries)
    handling=set()
    overrides={}
    packages=[]
    imported_wheels={row["modelId"]:row["importedWheelAssembly"] for row in entries
                     if "importedWheelAssembly" in row}
    donor_wheels={row["modelId"] for row in entries if row.get("donorWheelCatalog")==1}
    resources=[]
    catalogs={}
    from donor_profiles import package_profile,check_inputs
    donors={r["modelId"]:package_profile(r) for r in entries}
    for donor in {r["donor"] for r in entries if r.get("retainDonorWindows")}:
        check_inputs(donor,env["archive"])
    staged={}
    catalog_data=None
    for row in entries:
        name=row["modelId"]
        donor=donors[name]
        source=replacement[1] if measuring and name==replacement[0] else installed(profile)/name
        # Older installations may pass their original file hashes but still
        # carry an undersized transform palette. Reject before staging.
        from native_preflight import check_package
        if not measuring:
            check_package(source,name)
        info=name+"_vehicleinfostr"
        suffixes=["","_hi","_mid","_vehicleinfostr"]
        if row.get("privateHandlingInfo"):
            from handling_info import clone
            if (source/(name+"_handlinginfo.zmt")).read_bytes()!=clone(Path(env["archive"]),name,donor):
                raise ValueError("Incompatible private handling dependency: "+name)
            handling.add(name)
            overrides[name]=row.get("handlingOverrides",{})
            suffixes.insert(3,"_handlinginfo")
        for suffix in suffixes:
            stem=name+suffix
            meta=suffix.endswith("info") or stem==info
            hashval=("%08x"%hash32(stem)) if meta else model_hash(stem)
            if hashval in identities or not int(hashval,16) or stem in keys:
                raise ValueError("Duplicate or reserved resource: "+stem)
            identities.add(hashval)
            keys.add(stem)
            filename=stem+(".zmt" if meta else ".zft")
            # Build verification already covered the fragments. Only the small
            # metadata files participate in allocation. Never stage meshes here.
            if measuring and not meta:
                continue
            data=(source/filename).read_bytes()
            if data[:5]!=(b"RSC8\x03" if meta else b"RSC8b") or len(data)!=16+sum(x&~15 for x in struct.unpack_from("<II",data,8)):
                raise ValueError("Invalid resource: "+filename)
            if not meta:
                from fragment_names import name_fields,drawable_name_field
                section=data[16:16+(struct.unpack_from("<I",data,8)[0]&~15)]
                if any(fn(section)[0]!=stem for fn in (name_fields,drawable_name_field)):
                    raise ValueError("Internal fragment name mismatch: "+stem)
            elif stem==info and hashval!=row["infoKey"]:raise ValueError("Wrong linked info key")
            staged[filename]=(source/filename,row["files"][filename])
            if hashlib.sha256(data).hexdigest()!=row["files"][filename]:raise ValueError("Changed package during staging")
            resources.append((filename,hashval))
        if row.get("retainDonorWindows"):
            from startup_package import info_resource
            from donor_profiles import info_path
            if data!=info_resource(info_path(Path(env["catalog"]).parent,donor).read_bytes(),name,donor):
                raise ValueError("Wrong vehicle info clone for "+donor)
        from component_catalog import donor_catalog
        if donor not in catalogs:
            catalogs[donor]=donor_catalog(donor,env.get("archive"),Path(env["catalog"]))
        linked=link_donor_info(data,catalogs[donor],name,donor)
        from native_materials import srgb
        colors=[r["linear"][:3] for r in row.get("materials",[]) if r.get("nativePart")==36]
        rgb=row.get("paintRGB",[srgb(c) for c in colors[0]] if colors else None)
        packages.append((name,info,linked,rgb))
        if measuring:
            continue
        arguments=dict(donor=donor,imported_wheels={name:imported_wheels[name]} if name in imported_wheels else {},localized=localized,years=years,handling=handling & {name},layouts=layouts,filters=filters,classes=classes,vehicle_info=info,own_body=True,early_info=linked,paint_rgb=rgb)
        if name in donor_wheels:
            arguments["donor_wheels"]={name}
        single=extend(stock,name,**arguments)
        if hashlib.sha256(single).hexdigest()!=row["startupBody"]:
            # Older installed packages retain their original verified metadata.
            # Reconstruct the exact legacy body solely for the integrity check.
            previous=extend(stock,name,**arguments,_legacy_plate_attachments=True)
            if hashlib.sha256(previous).hexdigest()!=row["startupBody"]:
                previous=extend(stock,name,**arguments,_legacy_plate=True)
                if hashlib.sha256(previous).hexdigest()!=row["startupBody"]:
                    if name not in handling or row.get("handlingOverrides") or row.get("handlingRevision"):
                        raise ValueError("Rebuilt metadata does not match package: "+name)
                    old=extend(stock,name,**arguments,_legacy_plate=True,_legacy_handling=True)
                    if hashlib.sha256(old).hexdigest()!=row["startupBody"]:
                        raise ValueError("Unknown legacy handling metadata: "+name)
    from startup_component import StartupCapacityError
    space = {"models": len(packages)}
    try:
        body=stock if not packages else extend(
            stock, packages[0][0], donor=donors, imported_wheels=imported_wheels, donor_wheels=donor_wheels,
            localized=localized, years=years, handling=handling, layouts=layouts,
            filters=filters, own_body=True, early_info=packages[0][2],
            _packages=packages, classes=classes, space=space)
    except StartupCapacityError as exc:
        raise StartupCapacityError(
            f"These {len(packages)} add-ons exceed the runner's startup metadata capacity. "
            f"Remove an add-on from this profile or select a smaller library. {exc}."
        ) from exc
    if measuring:
        return space
    from handling_info import validate_binding,validate_presets
    for name,*_ in packages:
        validate_binding(body,name,name in handling)
        if name in handling:validate_presets(body,name)
    checksum=hashlib.sha256(body).hexdigest()
    if packages:
        import workspace_paths
        packed=compressed_body(workspace_paths.root(HOME)/"Compression",checksum,body)
    elif not valid_stream(packed,body):
        raise ValueError("Startup compression readback failed")
    if handling:
        import handling_catalog
        from local_game_resources import LocalGameResources
        catalog_data=handling_catalog.extend(LocalGameResources(env["title"],home=HOME).handling(),handling,overrides,donors=donors)
    if layered:
        from .layered_startup import PATCH, instructions
        startup_file = out / PATCH
        xml = instructions([r["modelId"] for r in entries], handling)
    else:
        from .stock_vfs import CHANGESET
        startup_file = out / CHANGESET
        base=validated_changeset(env["changeset"])
        tree=ET.fromstring(base)
        listing=tree.find("fileList")
        if tree.findtext("id")!="core_vehicle_nonrpf" or len(listing)!=7 or base.count(b"</fileList>")!=1:
            raise ValueError("Expected unmodified stock changeset")
        if handling:
            original_path=b"$(target)/data/vehiclehandling"
            if base.count(original_path)!=1 or not any(
                x.findtext("fileType")=="HANDLING_FILE" and
                x.findtext("filename")==original_path.decode() for x in listing):
                raise ValueError("Missing stock HANDLING_FILE declaration")
            base=base.replace(original_path,b"common:/sdk_addons/vehiclehandling")
        declarations=[]
        for n,h in resources:
            if n.endswith(".zft"):
                declarations.append(f"<Item><filename>common:/sdk_addons/{n}</filename><fileType>STREAMING_FILE</fileType></Item>".encode())
        xml=base.replace(b"</fileList>",b"\n".join(declarations)+b"</fileList>")
        if len(ET.fromstring(xml).find("fileList"))!=7+3*len(packages):raise ValueError("Wrong declaration count")
    # No package or startup output until the whole mixed set validates.
    from .package_storage import require_space
    required = sum(src.stat().st_size for src, _ in staged.values())
    require_space(out if out.exists() else out.parent,
                  required + len(packed) + len(labels_data) + len(catalog_data or b"") + len(xml) + 1024**2,
                  "startup vehicle resources")
    target=out/"sdk_addons"
    target.mkdir(parents=True)
    for filename,(src,digest_expected) in staged.items():
        shutil.copyfile(src,target/filename)
        if digest(target/filename)!=digest_expected:
            raise ValueError("Package changed during copy: "+filename)
    if catalog_data is not None:
        (target/"vehiclehandling.zmt").write_bytes(catalog_data)
    (out/"vehicles.lang").write_bytes(labels_data)
    (out/"startup.deflate").write_bytes(packed)
    (out/"resources.tsv").write_text("".join(f"{n}\t{h}\n" for n,h in resources),encoding="ascii")
    startup_file.parent.mkdir(parents=True)
    startup_file.write_bytes(xml)
    from .package_status import revision
    staged_files={p.relative_to(out).as_posix():digest(p) for p in out.rglob("*") if p.is_file()}
    from startup_family import PLATE_POLICY
    save(out/"index.json",dict(**({"layeredVfs": True} if layered else {}),platePolicy=PLATE_POLICY,donors=donors,packageStore=storage_id(profile),stagedFiles=staged_files,body=checksum,revisions={r["modelId"]:revision(r) for r in entries},models=[r["modelId"] for r in entries],handlingRevision=2 if handling else None,handling=overrides,handlingDigest=hashlib.sha256(catalog_data).hexdigest() if handling else None))
    return checksum
