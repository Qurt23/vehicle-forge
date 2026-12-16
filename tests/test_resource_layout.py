import unittest
from resource_layout import Section


class ResourceLayoutTests(unittest.TestCase):
    def test_native_minimums(self):
        virtual=Section(0x50000000)
        for name,size in (("fragment drawable",0xd0),("composite collision",0xa0),("shader group",32)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                virtual.allocate(size,name)

    def test_adjacent_objects_and_array_elements(self):
        virtual=Section(0x50000000)
        first=virtual.allocate(32,"array")
        second=virtual.allocate(16,"next")
        with self.assertRaises(ValueError):
            virtual.pointer(first+32,second)
        with self.assertRaises(ValueError):
            virtual.put(first.element(0,16)+12,"Q",1)
        with self.assertRaises(ValueError):
            virtual.pointer(first,second+16)

    def test_overwritten_physical_reference(self):
        virtual=Section(0x50000000)
        graphics=Section(0x60000000)
        desc=virtual.allocate(16,"descriptor")
        data=graphics.allocate(16,"buffer")
        virtual.pointer(desc,data)
        virtual.put(desc,"Q",0)
        with self.assertRaises(ValueError):
            virtual.finish()
