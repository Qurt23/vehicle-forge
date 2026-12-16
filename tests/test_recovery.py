import itertools
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import project
from fit_scene import auto_fit, inspect_scene
from complex_drawable import compatible_samplers


def scene(count=4,scale=1,merged=False):
    doc=dict(nodes=[],scenes=[dict(nodes=[0])],meshes=[],accessors=[],bufferViews=[],
             materials=[{},dict(alphaMode="BLEND")])
    data=bytearray()
    doc["nodes"].append(dict(name="frame",children=[],scale=[-scale,scale,scale]))
    def add(vertices,material=0):
        i=len(doc["meshes"])
        doc["nodes"][0]["children"].append(i+1)
        doc["nodes"].append(dict(name=f"n{i}",mesh=i))
        doc["meshes"].append(dict(primitives=[dict(attributes=dict(POSITION=i),material=material)]))
        doc["accessors"].append(dict(bufferView=i,componentType=5126,count=len(vertices),type="VEC3"))
        doc["bufferViews"].append(dict(buffer=0,byteOffset=len(data),byteLength=12*len(vertices)))
        data.extend(np.asarray(vertices,dtype="<f4").tobytes())
    add(list(itertools.product([-.963,.963],[0,1.284],[-2.16,2.16])))
    add(list(itertools.product([-1.605,1.605],[0],[-2.194,2.194])),1)
    groups=[]
    for x,z in list(itertools.product([-.767,.767],[-1.22,1.22]))[:count]:
        groups.append([(x+d,.324+.324*np.sin(t),z+.324*np.cos(t))
                       for d in (-.115,.115) for t in np.arange(48)*np.pi/24])
    if merged:
        add(sum(groups,[]))
        doc["meshes"][-1]["name"]="tire"
    else:
        for group in groups:add(group)
    return doc,memoryview(data)


class Recovery(unittest.TestCase):
    def setUp(self):
        self.cfg=dict(orientation=[0,0,0,1],wheel_source="native",wheels={})

    def test_synthetic_shared_placeholder_and_ground_plane(self):
        doc,data=scene()
        self.cfg["wheels"]={k:dict(node="frame",point=[0]*3) for k in ("lf","rf","lr","rr")}
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home=project.Path(tmp.name)
        (home/"reference-v1.json").write_text(__import__("json").dumps({"stock":["%016x"%i for i in range(327)]}))
        doc.update(asset=dict(version="2.0"),buffers=[dict(uri="scene.bin",byteLength=len(data))])
        (home/"scene.bin").write_bytes(data)
        src=home/"untitled.gltf"
        project.save(src,doc)
        env=patch.multiple(project,HOME=home,LIB=home/"Installed")
        env.start()
        self.addCleanup(env.stop)
        p=project.new(src)
        p["config"].update(self.cfg)
        with self.assertRaises(project.WheelConfigurationError):
            project.validate(p)
        with patch.object(project,"validate",wraps=project.validate) as check:
            fixed,_,notes=project.preflight(p)
        self.assertEqual(check.call_count,2)
        project.validate(fixed)
        self.assertEqual(len({w["node"] for w in fixed["config"]["wheels"].values()}),4)
        self.assertEqual(self.cfg["wheels"]["lf"]["node"],"frame")
        report=inspect_scene(doc,data,fixed["config"])
        self.assertAlmostEqual(np.ptp(report["bounds"],axis=0)[0],1.926,5)
        self.assertEqual(report["method"],"individual hubs")
        self.assertTrue(report["ground_planes"])
        self.assertEqual(len(report["seats"]),2)
        p["config"]["import_mode"]="manual"
        with self.assertRaises(project.WheelConfigurationError):
            project.preflight(p)

    def test_nested_mirrored_and_merged(self):
        for scale in (.001,1,1000):
            for merged in (False,True):
                fit=auto_fit(*scene(4,scale,merged),self.cfg)
                self.assertEqual(len(fit["wheels"]),4)
                self.assertEqual(len({w["node"] for w in fit["wheels"].values()}),1 if merged else 4)

    def test_missing_and_partial(self):
        for n in (0,1,3):
            fit=auto_fit(*scene(n),self.cfg)
            self.assertEqual(len(fit["anchor_only"]),4-n)

    def test_orthogonal_import_axes(self):
        for axis in range(3):
            doc,data=scene()
            q=[0.,0.,0.,2**-.5]
            q[axis]=q[3]
            doc["nodes"][0]["rotation"]=q
            fit=auto_fit(doc,data,self.cfg)
            self.assertEqual(fit["recovery_method"],"individual hubs")
            lo,hi=inspect_scene(doc,data,fit)["bounds"]
            np.testing.assert_allclose(np.subtract(hi,lo),[1.926,1.284,4.32],atol=1e-5)

    def test_joined_body_and_wheels_are_not_hidden(self):
        doc,data=scene(4,merged=True)
        doc["meshes"][0]["primitives"].extend(doc["meshes"][2]["primitives"])
        doc["nodes"][0]["children"].remove(3)
        report=inspect_scene(doc,data,self.cfg)
        self.assertEqual(len(report["wheels"]),4)
        self.assertNotIn("n0",report["wheel_meshes"])

    def test_conflicting_uv_keeps_source(self):
        pbr=dict(baseColorTexture=dict(index=1),metallicRoughnessTexture=dict(index=2,texCoord=1),metallicFactor=.3)
        result,notes=compatible_samplers(dict(pbrMetallicRoughness=pbr),dict(shader="paint"))
        self.assertTrue(notes)
        self.assertIn("metallicRoughnessTexture",pbr)
        self.assertEqual(result["pbrMetallicRoughness"],dict(baseColorTexture=dict(index=1),metallicFactor=.3))
