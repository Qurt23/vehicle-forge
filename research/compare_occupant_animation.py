"""Compare local native occupant captures against decoded animation and vehicle bind data.

This diagnostic measures differences. It does not derive or apply compensation offsets.
"""
import argparse
import json
from pathlib import Path
import sys

import mmh3
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/p) for p in ("studio","compiler","research",".")]
from glb_geometry import read_glb, rows
from occupant_pose_readback import samples
from offline_passenger import model_body_scale, sample_reference, scaled_joints
from reference_data import extract

TORSO=("SKEL_Pelvis","SKEL_Spine_Root","SKEL_Spine0","SKEL_Spine1","SKEL_Spine2","SKEL_Spine3",
       "SKEL_L_Clavicle","SKEL_R_Clavicle","SKEL_Head")
LIMBS=("SKEL_L_Hand","SKEL_R_Hand","SKEL_L_Foot","SKEL_R_Foot")
LENGTHS=tuple((f"SKEL_{side}_{a}",f"SKEL_{side}_{b}") for side in ("L","R")
              for a,b in (("UpperArm","Forearm"),("Forearm","Hand"),("Thigh","Calf"),("Calf","Foot")))


def native_points(points):
    return {name:np.asarray(p)[[0,2,1]]*[1,-1,1] for name,p in points.items()}


def torso_fit(source, target):
    """Proper rigid transform, fitted only to the torso; hands and feet are held out."""
    if np.linalg.matrix_rank(source-source.mean(0))<2:
        raise ValueError("Insufficient torso landmarks")
    a,b=source.mean(0),target.mean(0)
    u,_,v=np.linalg.svd((source-a).T@(target-b))
    if np.linalg.det(u@v)<0:u[:,-1]*=-1
    rotation=u@v
    return rotation,b-a@rotation


def score_pose(reference, actual):
    names=[name for name in TORSO if name in reference and actual.get(name) is not None]
    if len(names)<3 or any(actual.get(name) is None or name not in reference for name in LIMBS):
        raise ValueError("Incomplete native pose landmarks")
    src=np.array([reference[name] for name in names]);dst=np.array([actual[name] for name in names])
    rotation,offset=torso_fit(src,dst)
    torso=np.sqrt(np.mean(np.sum((src@rotation+offset-dst)**2,axis=1)))
    limbs=np.array([reference[name] for name in LIMBS])@rotation+offset
    residual=np.linalg.norm(limbs-np.array([actual[name] for name in LIMBS]),axis=1)
    return torso,residual


def clip_poses(path,style,role,scale):
    doc,blob=read_glb(path)
    animation,=doc["animations"]
    duration=max(rows(doc,blob,s["input"],"SCALAR",{5126})[-1][0] for s in animation["samplers"])
    times=np.linspace(0,duration,max(2,int(round(duration*30))+1))
    return [native_points(scaled_joints(sample_reference(path,style,role,animation=animation["name"],time=time),scale))
            for time in times]


def compare(observations, reference, phases, bind, role):
    raw=[];aligned=[];best=[];scale_ratios=[];displacements={}
    for observation in observations:
        actual=observation["occupants"][role]["joints"]
        if actual.get("origin") is None:raise ValueError("Missing native occupant origin")
        aligned.append(score_pose(reference,actual)[1])
        origin=np.asarray(actual["origin"])
        raw.append(np.linalg.norm(np.array([reference[name]+origin-actual[name] for name in LIMBS]),axis=1))
        # Even choosing the best phase from the observed torso is an optimistic
        # bound. It is not a prediction of which clip the game will select.
        best.append(min((score_pose(pose,actual) for pose in phases),key=lambda result:result[0])[1])
        for a,b in LENGTHS:
            if actual.get(a) is not None and actual.get(b) is not None and a in reference and b in reference:
                length=np.linalg.norm(reference[a]-reference[b])
                if length>0:scale_ratios.append(float(np.linalg.norm(np.asarray(actual[a])-actual[b])/length))
        for name,position in observation["vehicleJoints"].items():
            if name in bind and position is not None:
                displacements.setdefault(name,[]).append(np.asarray(position)-bind[name])
    return {"samples":len(observations),"limbs":LIMBS,"medianErrorsMetres":{
                "referenceAtEntityOrigin":np.median(raw,axis=0).tolist(),
                "referenceAlignedToTorso":np.median(aligned,axis=0).tolist(),
                "bestPhaseAlignedToTorso":np.median(best,axis=0).tolist()},
            "medianLimbLengthRatio":float(np.median(scale_ratios)) if scale_ratios else None,
            "medianVehicleJointDisplacementMetres":{name:np.median(values,axis=0).tolist() for name,values in displacements.items()}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log",required=True,type=Path)
    parser.add_argument("--model-hash",required=True)
    parser.add_argument("--fragment",required=True,type=Path)
    parser.add_argument("--style",required=True)
    parser.add_argument("--role",choices=("driver","passenger"),required=True)
    parser.add_argument("--character",required=True)
    parser.add_argument("--ped-index",required=True,type=Path)
    parser.add_argument("--reference",required=True,type=Path)
    parser.add_argument("--phase-clip",type=Path)
    parser.add_argument("--min-speed",type=float,default=0.)
    args=parser.parse_args()
    character_hash=f"{mmh3.hash64(args.character.lower(),signed=False)[0]:016x}"
    selected=[s for s in samples(args.log) if s["vehicle"].lower()==args.model_hash.lower()
              and s["occupants"].get(args.role) and s["occupants"][args.role]["model"].lower()==character_hash
              and s["speed"]>=args.min_speed]
    if not selected:raise ValueError("No matching native observations")
    _,scale=model_body_scale(args.ped_index,args.character)
    reference=native_points(scaled_joints(sample_reference(args.reference,args.style,args.role),scale))
    phases=[reference]
    if args.phase_clip:phases+=clip_poses(args.phase_clip,args.style,args.role,scale)
    bind={b["name"]:np.asarray(b["pivot"]) for b in extract(args.fragment)["drawable"]["skeleton"]}
    print(json.dumps(compare(selected,reference,phases,bind,args.role),indent=2))


if __name__=="__main__":main()
