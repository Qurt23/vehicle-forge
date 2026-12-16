import io, unittest, zipfile
from package_security import check_members

class Packages(unittest.TestCase):
    def verify(self, *entries):
        with zipfile.ZipFile(io.BytesIO(), "w") as archive:
            archive.writestr("vehicle.json", "{}")
            for item in entries:
                archive.writestr(item, b"example")
            check_members(archive)

    def test_valid(self):
        self.verify("assets/body.glb", "assets/maps/body.png")

    def test_unsafe(self):
        for name in ("assets/../body.glb", "assets/CON.glb", "assets/a.exe", "C:/bad.glb",
                     "assets/a:stream.png", "assets/a./b.bin", "assets//x.bin", "assets/a\\b.bin"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify(name)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.verify("assets/a.glb", "assets/A.glb")

    def test_link(self):
        link = zipfile.ZipInfo("assets/a.glb")
        link.external_attr = 0o120777 << 16
        with self.assertRaises(ValueError):
            self.verify(link)
