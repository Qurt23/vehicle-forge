"""Build the three private Phoenix reference tiers from a local GLB and optionally drive them."""

from local_paths import GAME, INDEX, PRIVATE
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from visual_geometry_marker import marker

# Shader families from SixNG's public vehicle material classification.
SURFACE_GROUPS = {
    "paint": ("4aa38282",),
    "body-lods-and-decals": ("476ac73a","4d2b05e7","469ebe36"),
    "glass-and-lamps": ("389206d1","bd71bdbf","fa9cc069","5a693bbe","03b27476"),
    "standard-trim": ("412da645",),
}
BODY_SHADERS = tuple(shader for group in SURFACE_GROUPS.values() for shader in group)


def compile_base_color(source, appearance, output, tool_dir):
    """Compile the shared UV0 base color of the visible body into a private dictionary."""
    from glb_geometry import read_geometry_source
    from vehicle_scene import collect
    doc, data = read_geometry_source(source)
    return _compile_body_color(collect(doc, data, appearance["configuration"])[1],
                               appearance["sourceAppearance"], output, tool_dir)


def _compile_body_color(surfaces, appearance, output, tool_dir):
    textures = set()
    for _, _, _, _, material, role in surfaces:
        if role != "body":
            continue
        info = material.get("pbrMetallicRoughness", {}).get("baseColorTexture", {})
        if "index" not in info or info.get("texCoord", 0) != 0 or info.get("extensions"):
            raise ValueError("the reference body requires a base-color texture using untransformed UV0")
        textures.add(info["index"])
    if len(textures) != 1:
        raise ValueError("the reference shader requires one shared body base-color texture")
    texture = appearance["textures"][textures.pop()]
    image = appearance["images"][texture["source"]]
    name = "color_" + image["sha256"][:16]
    directory = output / "base-color"
    import build_events
    build_events.run_tool([tool_dir / "vehicle-texture-dictionary.exe", output / image["path"],
                    name, directory], check=True)
    return directory, tool_dir / "embed-color.exe", "346394ea", True, True, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("destination",type=Path,help="new private output directory")
    parser.add_argument("--native-test",action="store_true")
    parser.add_argument("--config", type=Path, help="vehicle import JSON")
    parser.add_argument("--base-color-tools", type=Path,
                        help="embed the source body base-color texture using the experimental reference shader binding")
    parser.add_argument("--model-id", help="emit privately named fragments for independent registration")
    args = parser.parse_args()
    if args.model_id and args.native_test:
        parser.error("the replacement test harness requires reference-named resources")
    config=json.loads(args.config.read_bytes()) if args.config else {}
    source=args.source.resolve(strict=True)
    dest=args.destination.resolve()
    if dest.exists():
        raise FileExistsError(dest)
    manifest={"source":source.name,"sourceSHA256":hashlib.sha256(source.read_bytes()).hexdigest(),
              "reference":"Phoenix","physics":"retained reference","tiers":{}}
    manifest["configuration"]=config
    with TemporaryDirectory(dir=dest.parent) as temp:
        out=Path(temp)/"vehicle"
        out.mkdir()
        from material_sources import store_materials
        manifest["sourceAppearance"]=store_materials(source,out)
        materials=manifest["sourceAppearance"].get("materials",[])
        complex_materials=args.base_color_tools and (args.model_id or len(materials)>1 or any(
            "baseColorTexture" not in m.get("pbrMetallicRoughness",{}) for m in materials))
        if args.model_id:
            import re
            if (not complex_materials or not re.fullmatch(r"[a-z0-9_]+", args.model_id)
                    or args.model_id == "phoenix"):
                raise ValueError("independent export requires a distinct model ID and the complex drawable writer")
            manifest["modelId"] = args.model_id
        binding=None
        if complex_materials:
            from reference_fragment import ReferenceFragment
            from complex_drawable import DrawableWriter
            from native_materials import MaterialCompiler
            from glb_geometry import read_geometry_source
            doc,binary=read_geometry_source(source)
            from automotive import plan
            rows=plan(doc,config.get("material_overrides"))
            if config.get("import_mode","auto")!="manual":
                from complex_drawable import compatible_samplers
                for index,row in enumerate(rows):
                    material,notes=compatible_samplers(doc["materials"][index],row)
                    doc["materials"][index]=material
                    manifest["sourceAppearance"]["materials"][index]=material
                    for note in notes:
                        row["notes"].append(note)
                        print("Warning:",row["name"],note,flush=True)
            manifest["sourceAppearance"]["automotive"]=rows
            for name,grid in (("phoenix_hi.zft",0),("phoenix_mid.zft",.025),("phoenix.zft",.08)):
                ref,=(p for p in (PRIVATE/"models/levels").glob("*/model.json")
                      if p.parent.name.rsplit("_",1)[0]==Path(name).stem)
                reference=json.loads(ref.read_bytes())
                fragment=ReferenceFragment(PRIVATE/"stored-reference"/name)
                compiler=MaterialCompiler(fragment,reference["drawable"],out/"textures",
                    args.base_color_tools.resolve()/"vehicle-texture-dictionary.exe")
                import build_events
                tier = {"phoenix_hi.zft":"High", "phoenix_mid.zft":"Medium", "phoenix.zft":"Base"}[name]
                build_events.stage(tier + " LOD · Materials and textures")
                base=compiler.compile(manifest["sourceAppearance"],out)
                build_events.stage(tier + " LOD · Geometry")
                count=DrawableWriter(fragment,base).replace(doc,binary,config,reference,grid)
                if args.model_id:
                    original = Path(name).stem
                    target = args.model_id + original.removeprefix("phoenix")
                    fragment.rename_vehicle(original, target)
                    name = target + ".zft"
                payload=fragment.finish()
                (out/name).write_bytes(payload)
                manifest["tiers"][name]={"bytes":len(payload),"geometries":count,
                    "materialSlotBase":base,"sha256":hashlib.sha256(payload).hexdigest()}
            (out/"automotive.json").write_text(json.dumps(rows,indent=2))
        else:
            binding = compile_base_color(source, manifest, out, args.base_color_tools.resolve()) if args.base_color_tools else None
            for name in ("phoenix.zft","phoenix_hi.zft","phoenix_mid.zft"):
                data,levels=marker(name,chassis_source=source,retire_shaders=BODY_SHADERS,config=config)
                if binding:
                    from reference_texture_trial import attach
                    reference, = (p for p in (PRIVATE/"models").rglob("model.json")
                                  if p.parent.name.rsplit("_", 1)[0] == Path(name).stem)
                    data = attach(data, json.loads(reference.read_bytes())["drawable"], *binding)
                (out/name).write_bytes(data)
                manifest["tiers"][name]={"bytes":len(data),"lods":levels,"sha256":hashlib.sha256(data).hexdigest()}
        panels = config.get("reference_damage_panels", [])
        attachments = config.get("reference_visual_attachments", [])
        if (panels or attachments) and not args.model_id:
            from attachment_geometry_trial import compile_damage_panels
            counts = compile_damage_panels(INDEX/"levels.json",
                                          GAME/"levels.rpf", "phoenix", panels,
                                          out/"attachments", exact_attachments=attachments)
            manifest["damagePanels"] = {name: {"geometryCount": count,
                    "sha256": hashlib.sha256((out/"attachments"/(name+".zft")).read_bytes()).hexdigest()}
                    for name, count in counts.items()}
        (out/"import.json").write_text(json.dumps(manifest,indent=2))
        out.rename(dest)
    if args.native_test:
        from stock_playable_world import run
        run(chassis_source=source,airfield=True,retire_shaders=BODY_SHADERS,
            expected_tiers=manifest["tiers"],config=config,
            compiled_package=dest if complex_materials else None,
            appearance_only=bool(complex_materials),manual_drive=bool(complex_materials),
            attachment_trial=dest/"attachments" if panels or attachments else None,
            experimental_texture=(dest/"base-color", *binding[1:]) if binding else None,
            report_tag="compiled_base_color" if binding else None)


if __name__=="__main__":
    main()
