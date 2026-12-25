"""Reviewed compatibility data shipped with Studio. Never load code from a detected folder."""
from dataclasses import dataclass

SCHEMA = 1
BUILD = "1.0.2.1"
TITLE = "e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993"
# Executable digest -> (display name, adapter ABI). A stock mod loader
# alone does not provide the synchronous startup notification.
HOSTS = {
    "815b6ab5012f08f1cb6d917ce56204da7303aa794b2c5ef74b22354ab74ecb87": ("Vodka 0.9.0 stock", 0),
    "b5c223483973cadf346830588501bda7d236e008aa8fbc70b55db7ea39efda3d": ("LARP More Better stock", 0),
    "cde07a26fa27976267251d26699509898adb6dcdcd6ea228aff314637f8909b7": ("LARP More Better stock", 0),
    "a79a9490cac724d386887724b887bb587f528521071d3ada4071f54ad1e55f27": ("Series-X reference", 1),
    "67e17f06bf85b15328fcfb97b35b876db046d1caad3280dac6b161842b96ccc4": ("Vodka 0.7.2 stock", 0),
    # Official v0.8.1 Windows ZIP, verified against upstream SHA256SUMS.txt.
    # This is stock identification only; it has no ABI-1 startup support.
    "f48d913f99a127c7f398f8f8f375a77fc6ed1d9192754c05b188052cdefda0a5": ("Vodka 0.8.1 stock", 0),
    "95bc96d7202220825bb21edc76c84002be176e8dc1d459b9d21a3e0f700b8b0a": ("Vodka 0.7.2 experimental", 1),
}
COMPONENTS = {
    "profiles/1.0.2.1.json":"c881e59533a9c485e1f3459d79f2eed6d903cb6b7ab73865c347aee8146101ca",
    "profiles/natives.1.0.2.1.json":"fd1de2d9742e298b86aff0492caf8dbc6498168b0c29307a128148e36fb4fcef",
    "vise_core.dll":"6dde559cc5b1b11b9a94a8ce256750c8125f276e8097022418c3300466a6a12a",
    "xinput1_4.dll":"12e2b41cc2c9d49f9cccad7ed1dbf13fb4f847eeb8dd3801e89e411ddc3db280",
    "plugins/vise-menu.asi":"c65e105baf77ba8b41abb56adc1ad0b9a9a221f6a595b6acb4316562708e4449",
    "plugins/vise-vfs.asi":"8b973c325b0a6afe81a0a61ff74b8587943c4aa9c0f04c523a3dedc8658a5797",
    "plugins/vehicle_runtime.asi":"75ba768b05bcc548297048473162faa94871213d9dcaecb4f4539b47a245788d",
}


# Full Release x64 set verified together on the authorized Vodka ABI-1 host.
VODKA_NATIVE_HOST = "95bc96d7202220825bb21edc76c84002be176e8dc1d459b9d21a3e0f700b8b0a"
VODKA_NATIVE_PAIR = {
    "vise_core.dll": "b024f7e564b289f529e4fca433b9c5845edee03ff202bdd0dbe428a36a01cdf4",
    "xinput1_4.dll": "4b4ae6ff8d6b224c52bffdfcb4ab7b1b1fca79363134d32e96500c1bf02f4083",
    "plugins/vise-menu.asi": "5b90cf5506c0d617e442d6fb7a169ea326292cae0f6912504e051c1e48c0da86",
    "plugins/vise-vfs.asi": "3b4d3364d08e80aef054761d24e4dda0416db3997b28c286867e496369224cb4",
    "plugins/vehicle_runtime.asi": "cb09b6fec560128e3e6c6ffcafef81573ea779f58cd105621facc9f9b3fe00d4",
    "profiles/1.0.2.1.json": "c881e59533a9c485e1f3459d79f2eed6d903cb6b7ab73865c347aee8146101ca",
    "profiles/natives.1.0.2.1.json": "fd1de2d9742e298b86aff0492caf8dbc6498168b0c29307a128148e36fb4fcef",
}


@dataclass(frozen=True)
class Manifest:
    version: str
    adapter: int
    limitations: str
    schema: int = SCHEMA
    game: str = BUILD
    packages: tuple = (1,)
    runtime: str = COMPONENTS["plugins/vehicle_runtime.asi"]
    vise: str = COMPONENTS["vise_core.dll"]
    profile_id: str = ""
    archive_overlay: bool = False

    def validate(self, abi):
        if self.schema != 1 or self.game != BUILD or self.packages != (1,):
            raise ValueError("Incompatible manifest, title or package version")
        if self.adapter != abi or abi not in (0,1) or (self.archive_overlay and abi != 1):
            raise ValueError("Unsupported startup adapter version")
        if self.runtime != COMPONENTS["plugins/vehicle_runtime.asi"] or self.vise != COMPONENTS["vise_core.dll"]:
            raise ValueError("Runtime or Vise Forge fingerprint mismatch")

    @property
    def capabilities(self):
        caps = ("profile", "package-v1", "startup-v1") if self.adapter else ("profile",)
        return caps + ("archive-overlay-v1",) if self.archive_overlay else caps

PROFILES = {
    "Vodka 0.9.0 stock": Manifest("0.9.0",0,"Prepare the startup integration",profile_id="vodka-0.9.0"),
    "LARP More Better stock": Manifest("0.8.1",0,"Prepare the startup integration",profile_id="lmb-0.8.1"),
    "Series-X reference": Manifest("1.2.5 local",1,"LARP City adapter only",profile_id="larp-city"),
    "Vodka 0.7.2 stock": Manifest("0.7.2",0,"No synchronous startup notification",profile_id="vodka-072"),
    "Vodka 0.8.1 stock": Manifest("0.8.1",0,"No synchronous startup notification",profile_id="vodka-0.8.1"),
    "Vodka 0.7.2 experimental": Manifest("0.7.2",1,"In-game validation pending",profile_id="vodka-072"),
}
