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
    "vise_core.dll":"6dde559cc5b1b11b9a94a8ce256750c8125f276e8097022418c3300466a6a12a",
    "xinput1_4.dll":"12e2b41cc2c9d49f9cccad7ed1dbf13fb4f847eeb8dd3801e89e411ddc3db280",
    "plugins/vise-menu.asi":"c65e105baf77ba8b41abb56adc1ad0b9a9a221f6a595b6acb4316562708e4449",
    "plugins/vise-vfs.asi":"8b973c325b0a6afe81a0a61ff74b8587943c4aa9c0f04c523a3dedc8658a5797",
    "plugins/vehicle_runtime.asi":"75ba768b05bcc548297048473162faa94871213d9dcaecb4f4539b47a245788d",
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
    "Series-X reference": Manifest("1.2.5 local",1,"LARP City adapter only"),
    "Vodka 0.7.2 stock": Manifest("0.7.2",0,"No synchronous startup notification"),
    "Vodka 0.7.2 experimental": Manifest("0.7.2",1,"In-game validation pending"),
}
