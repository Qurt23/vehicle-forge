"""Reviewed compatibility data shipped with Studio. Never load code from a detected folder."""
from dataclasses import dataclass

SCHEMA = 1
BUILD = "1.0.2.1"
TITLE = "e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993"
# Executable digest -> (display name, adapter ABI). A stock mod loader
# alone does not provide the synchronous startup notification.
HOSTS = {
    "a79a9490cac724d386887724b887bb587f528521071d3ada4071f54ad1e55f27": ("Series-X reference", 1),
    "67e17f06bf85b15328fcfb97b35b876db046d1caad3280dac6b161842b96ccc4": ("Vodka 0.7.2 stock", 0),
    "95bc96d7202220825bb21edc76c84002be176e8dc1d459b9d21a3e0f700b8b0a": ("Vodka 0.7.2 experimental", 1),
}
COMPONENTS = {
    "profiles/1.0.2.1.json":"c881e59533a9c485e1f3459d79f2eed6d903cb6b7ab73865c347aee8146101ca",
    "profiles/natives.1.0.2.1.json":"fd1de2d9742e298b86aff0492caf8dbc6498168b0c29307a128148e36fb4fcef",
    "vise_core.dll":"76860b4514374c4a779faab7d29697c83376d8101aeef291cb463b4540837419",
    "xinput1_4.dll":"a8afab6a8b546b4fb1b94a05036b9e624d8051060432ee12fa72ef387a085eb5",
    "plugins/vise-menu.asi":"c40cd34d52b61f81fcfbc9204bdc0c71b119b3879cf24cfd2087866c2d7d46a3",
    "plugins/vise-vfs.asi":"3b384acfabfe91dd6096c0fac5139d105c1a1b86248f6062beac7592b1fdbce0",
    "plugins/vehicle_runtime.asi":"2b6c10b8c5608701952bacc03ff929d2cb29c983919b1bf9ffc0d9c1ac985594",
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

    def validate(self, abi):
        if self.schema != 1 or self.game != BUILD or self.packages != (1,):
            raise ValueError("Incompatible manifest, title or package version")
        if self.adapter != abi or abi not in (0,1):
            raise ValueError("Unsupported startup adapter version")
        if self.runtime != COMPONENTS["plugins/vehicle_runtime.asi"] or self.vise != COMPONENTS["vise_core.dll"]:
            raise ValueError("Runtime or Vise Forge fingerprint mismatch")

    @property
    def capabilities(self):
        return ("profile", "package-v1", "startup-v1") if self.adapter else ("profile",)

PROFILES = {
    "Series-X reference": Manifest("1.2.5 local",1,"Reference host only"),
    "Vodka 0.7.2 stock": Manifest("0.7.2",0,"No synchronous startup notification"),
    "Vodka 0.7.2 experimental": Manifest("0.7.2",1,"In-game validation pending"),
}
