import struct
import unittest
from bind_matrix import write_bind_matrix

class BindMatrixTest(unittest.TestCase):
    def test_column_stride_and_preserved_words(self):
        template = bytes(range(64))
        columns = [(1,0,0), (0,1,0), (0,0,1), (2,-3,4)]
        out = write_bind_matrix(template, columns)
        for i, col in enumerate(columns):
            self.assertEqual(struct.unpack_from("<3f",out,16*i), col)
            self.assertEqual(out[16*i+12:16*i+16],template[16*i+12:16*i+16])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            write_bind_matrix(bytes(63), [(0,0,0)]*4)
        with self.assertRaises(ValueError):
            write_bind_matrix(bytes(64), [(float("nan"),0,0)]*4)
