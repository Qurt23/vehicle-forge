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
    "vise_core.dll":"9397e752b1808c39361481203b04b1f105840e6a07cde5bd9d93d30eacfa8b66",
    "xinput1_4.dll":"d5e6acccc196633fca84abe5745420c22f2fef16d52be068658704d4c2959e2e",
    "plugins/vise-menu.asi":"6fbb69566f726863a828bcf7be787fc099f0cc16d2d8956312b64bc6deea0c69",
    "plugins/vise-vfs.asi":"622181c334dcb398aa08657271cbb266ab8f07b6b7ca0d8af9b8714eb3bc9f90",
    "plugins/vehicle_runtime.asi":"2085ddcfc22ff2bbccd0319e0acbc0c876dbbc753326d915faf41bf60a0dd4c1",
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
