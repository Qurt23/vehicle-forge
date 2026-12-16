import math
import unittest
from vehicle_scene import IDENTITY, affine, compose, point


class VehicleTransformTests(unittest.TestCase):
    def test_column_major_matrix_and_nested_trs_agree(self):
        parent = affine({"rotation":[0,0,math.sqrt(0.5),math.sqrt(0.5)],"translation":[3,4,0]})
        child = affine({"translation":[2,0,0],"scale":[2,1,-1]})
        matrix = compose(parent,child)
        self.assertEqual(tuple(round(x,6) for x in point(matrix,(1,1,1))),(2,8,-1))
        flat = [matrix[row][col] for col in range(4) for row in range(4)]
        self.assertEqual(affine({"matrix":flat}),matrix)

    def test_rejects_matrix_with_trs(self):
        with self.assertRaises(ValueError):
            affine({"matrix":[x for row in IDENTITY for x in row],"scale":[1,1,1]})
