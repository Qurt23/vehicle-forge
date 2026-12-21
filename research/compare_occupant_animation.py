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
from glb_geometry import read_glb
from occupant_pose_readback import samples
from occupant_pose import CHAINS
from offline_passenger import model_body_scale, sample_reference, scaled_joints, sample_sequence
from reference_data import extract

TORSO=("SKEL_Pelvis","SKEL_Spine_Root","SKEL_Spine0","SKEL_Spine1","SKEL_Spine2","SKEL_Spine3",
       "SKEL_L_Clavicle","SKEL_R_Clavicle","SKEL_Head")
LIMBS=("SKEL_L_Hand","SKEL_R_Hand","SKEL_L_Foot","SKEL_R_Foot")
LENGTHS=tuple((f"SKEL_{side}_{a}",f"SKEL_{side}_{b}") for side in ("L","R")
              for a,b in (("UpperArm","Forearm"),("Forearm","Hand"),("Thigh","Calf"),("Calf","Foot")))
ANGLE_SEGMENTS=LENGTHS+tuple((a,b) for chain in CHAINS for a,b in zip(chain,chain[1:]) if "Finger" in b)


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


def segment_angles(reference,actual):
    """Measure segment-direction error after torso alignment, not axial bone twist."""
    names=[name for name in TORSO if name in reference and actual.get(name) is not None]
    rotation,_=torso_fit(np.array([reference[name] for name in names]),np.array([actual[name] for name in names]))
    result={}
    for first,second in ANGLE_SEGMENTS:
        if first not in reference or second not in reference or actual.get(first) is None or actual.get(second) is None:continue
        a=(reference[second]-reference[first])@rotation
        b=np.asarray(actual[second])-actual[first]
        denom=np.linalg.norm(a)*np.linalg.norm(b)
        if denom>1e-10:
            result[first+" -> "+second]=float(np.degrees(np.arccos(np.clip(a@b/denom,-1,1))))
    return result


def native_steering_phase(angle_radians, limit_degrees):
    """The observed title normalizer requires a runtime angle and its positive limit."""
    if not np.isfinite(angle_radians) or not np.isfinite(limit_degrees) or limit_degrees<=0:
        raise ValueError("Invalid native steering angle range")
    limit=np.deg2rad(limit_degrees)
    return float(np.clip((limit+angle_radians)/(2*limit),0,1))


def drawn_rotation(euler):
    """Native last-drawn order 0, verified by the steering-axis invariance test."""
    x,y,z=np.asarray(euler,dtype=float)
    cx,cy,cz=np.cos([x,y,z]);sx,sy,sz=np.sin([x,y,z])
    return (np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@
            np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@
            np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]]))


def steering_observations(observations):
    """Extract measured spin and axial deviation against an observed centered frame."""
    valid=[s for s in observations if s.get("vehicleRotations",{}).get("steeringDrawn") is not None
           and s.get("steeringAngle") is not None]
    centered=[s for s in valid if abs(s["steeringAngle"])<.01 and s["speed"]<.1]
    if not centered:return None
    reference=drawn_rotation(centered[-1]["vehicleRotations"]["steeringDrawn"])
    axis=reference[:,1]
    result=[]
    for sample in valid:
        current=drawn_rotation(sample["vehicleRotations"]["steeringDrawn"])
        relative=reference.T@current
        spin=np.arctan2(relative[0,2]-relative[2,0],relative[0,0]+relative[2,2])
        deviation=np.degrees(np.arccos(np.clip(axis@current[:,1],-1,1)))
        result.append(dict(sample=sample["sample"],input=sample["steeringAngle"],spinDegrees=float(np.degrees(spin)),axisErrorDegrees=float(deviation)))
    return result


def clip_poses(path,style,role,scale):
    doc,_=read_glb(path)
    animation,=doc["animations"]
    return [native_points(scaled_joints(frame["joints"],scale))
            for frame in sample_sequence(path,style,role,animation["name"])]


def compare(observations, reference, phases, bind, role):
    raw=[];aligned=[];best=[];scale_ratios=[];displacements={};angles={}
    for observation in observations:
        actual=observation["occupants"][role]["joints"]
        if actual.get("origin") is None:raise ValueError("Missing native occupant origin")
        aligned.append(score_pose(reference,actual)[1])
        for name,value in segment_angles(reference,actual).items():angles.setdefault(name,[]).append(value)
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
            "medianReferenceSegmentDirectionErrorDegrees":{name:float(np.median(values)) for name,values in angles.items()},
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
    result=compare(selected,reference,phases,bind,args.role)
    # Include centered frames for the native wheel comparison independently
    # of the requested speed filter on the occupant pose observations.
    all_vehicle=[s for s in samples(args.log) if s["vehicle"].lower()==args.model_hash.lower()]
    result["steeringObservations"]=steering_observations(all_vehicle)
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
