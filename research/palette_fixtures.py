"""Generate original synthetic fixtures for import and material experiments."""
from pathlib import Path
import numpy as np
import trimesh as t
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

def examples(out):
    out.mkdir(parents=True)
    for merged in (False,True):
        scene=t.Scene()
        rotate=t.transformations.rotation_matrix(np.pi/2,[1,0,0])
        scene.graph.update(frame_to="frame",matrix=rotate if merged else np.eye(4))
        def add(mesh,key,color):
            mesh.visual=TextureVisuals(uv=np.zeros((len(mesh.vertices),2)),material=PBRMaterial(name=key,baseColorFactor=color))
            scene.add_geometry(mesh,node_name=key,geom_name=key,parent_node_name="frame")
        def box(size,xyz):
            return t.creation.box(size).apply_translation(xyz)
        length=5.1 if merged else 3.8
        add(box([1.8,.58,length],[0,.62,0]),"a",[42,114,200,255])
        add(box([1.55,.65 if merged else .45,length*.45],[0,1.08,.14]),"b",[57,62,70,255])
        if merged:
            for i,x in enumerate((-.4,.4)):
                add(box([.37,.6,.35],[x,.85,.2]),f"seat{i}",[61,50,45,255])
        wheels=[]
        for x in (-.81,.81):
            for z in (-.31*length,.31*length):
                wheel=t.creation.cylinder(.32,.23,sections=32)
                wheel.apply_transform(t.transformations.rotation_matrix(np.pi/2,[0,1,0]))
                wheels.append(wheel.apply_translation([x,.32,z]))
        for i,mesh in enumerate([t.util.concatenate(wheels)] if merged else wheels):
            add(mesh,f"tire{i}",[16,16,16,255])
        scene.export(str(out/("nested_wagon.glb" if merged else "compact_coupe.glb")),include_normals=True)

if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for generated GLBs")
    examples(parser.parse_args().output)
