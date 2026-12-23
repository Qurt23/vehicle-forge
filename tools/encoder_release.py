"""Reviewed Windows x64 image encoder. Never infer trust from a file in a ZIP."""
import hashlib
import json

PACKAGE = "compiler/prebuilt/windows-x64/vehicle-texture-encoder.exe"
SIZE = 1_390_592
SHA256 = "f9fcaa13195e50a9e0722256927f7535608a5e0baabd805f38f9966b157a2450"
SOURCE_ID = "322847238032ac3d30b43efeeb95f792c3e79398ce99a6e424d8d3be02635945"
TARGET = "x86_64-pc-windows-msvc"
NAME = "vehicle-texture-dictionary"
# The refactor moved the unchanged texture conversion code into encoding.rs.
# Only already installed verified builds for this exact predecessor may be reused.
PREVIOUS = "5d281e497eeb72ddff31cdfc5e0941c91106a2c31bda48df304ad2587206f7f2"


def source_id(inputs):
    config = [1, inputs, TARGET, NAME, "release", "locked", "default-features"]
    return hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
