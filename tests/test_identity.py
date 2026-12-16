import unittest
from vehicle_identity import detect,full_name,valid_year,migrate
from project import model_hash
from identity_text import labels

class VehicleIdentity(unittest.TestCase):
    def test_filename(self):
        d,s=detect({},'free_orbit_comet.glb')
        self.assertEqual(d['model'],'orbit_comet')
        self.assertEqual(d['name'],'Orbit Comet')
        self.assertNotIn('modelYear',d)
        self.assertIn('Inferred',s['manufacturer'])

    def test_native_labels(self):
        d=dict(name="Example Motors T",manufacturer="Example Motors",modelYear="2023")
        self.assertEqual(list(labels("example_t",d).values()),["Example Motors","T (2023)"])
        d["name"]="Custom Edition"
        self.assertEqual(list(labels("example_t",d).values()),["Example Motors","Custom Edition (2023)"])
        self.assertFalse(labels("example_t",d).keys() & labels("example_b",d).keys())

    def test_explicit(self):
        d,s=detect(dict(asset=dict(extras=dict(vehicle=dict(make='Example Motors',model='A1',trim='R'))),
                        nodes=[dict(extras=dict(modelYear=2020))]),'free_test_car.glb')
        self.assertEqual(full_name(d),'Example Motors A1 R')
        self.assertEqual(d['modelYear'],'2020')
        self.assertIn('nodes',s['modelYear'])
        self.assertRaises(ValueError,valid_year,'20.5')

    def test_stable_keys(self):
        d=dict(name='Example Motors T',manufacturer='Example Motors',model='example_t')
        migrate(d)
        before=labels(d['model'],d)
        h=model_hash(d['model'])
        d['name']='Changed'
        after=labels(d['model'],d)
        self.assertEqual(before.keys(),after.keys())
        self.assertNotEqual(before,after)
        self.assertEqual(h,model_hash(d['model']))
        self.assertEqual(d['modelName'],'T')
