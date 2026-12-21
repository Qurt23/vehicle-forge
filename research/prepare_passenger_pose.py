"""Prepare local front-occupant reference poses with a source-built SixNG CLI.

Only generated joint coordinates go into the selected workspace. None of the
original resources or exported GLB files are committed or bundled.
"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ("studio","compiler","research",".")]
from game_resources import detect_title, write_json
from offline_passenger import LAYOUTS, cache_path, clip_name, sample_reference


def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sixng",required=True,type=Path,help="Locally built SixNG CLI")
    parser.add_argument("--game-data",required=True,type=Path,help="Authorized local original game directory")
    parser.add_argument("--work",required=True,type=Path,help="Local SixNG index workspace")
    args=parser.parse_args()
    title=detect_title(args.game_data)
    work=args.work.resolve()
    work.mkdir(parents=True,exist_ok=True)
    cmd=[str(args.sixng.resolve(strict=True)),"--game",str(title.parent),"--work",str(work),"--quiet"]
    for archive in ("anim","packs"):
        subprocess.run([*cmd,"index",archive],check=True)
    for style in sorted(set(LAYOUTS.values())):
        for role in ("passenger","driver"):
            with tempfile.TemporaryDirectory(dir=work) as temporary:
                glb=Path(temporary)/"occupant.glb"
                clip=clip_name(style,role)
                subprocess.run([*cmd,"outfit","player_story000_01","-o",str(glb),"--anim-only","--clip",clip],check=True)
                record=dict(build="1.0.2.1",clip=clip,character="player_story000_01",
                            sha256=hashlib.sha256(glb.read_bytes()).hexdigest(),joints=sample_reference(glb,style,role))
                write_json(cache_path(style,role),record)
                print("Prepared",style,role,"reference with",len(record["joints"]),"native joints",flush=True)


if __name__=="__main__":run()
