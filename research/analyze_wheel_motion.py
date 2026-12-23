"""Summarize [wheel-motion] from vise.log without controlling the game.

Distances are previous positions in the current vehicle frame. Speeds are
metres per wall-clock second, not game telemetry. Angles are apparent between
observations unless an independent upper bound on wheel speed is supplied.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"compiler"))
from wheel_kinematics import _motion


def rotation(angles):
    """Last-drawn order 0, radians. Column vectors, Rz @ Ry @ Rx."""
    x,y,z = angles.T
    a,b,c = np.cos([x,y,z])
    d,e,f = np.sin([x,y,z])
    return np.array([[c*b, c*e*d-f*a, c*e*a+f*d],
                     [f*b, f*e*d+c*a, f*e*a-c*d],
                     [-e, b*d, b*a]]).transpose(2,0,1)


def transpose(a):
    return a.swapaxes(-1,-2)


def twist(step, axis):
    # Extract the signed twist about an axis, excluding orthogonal swing.
    i,j = (axis+1)%3,(axis+2)%3
    return np.arctan2(step[:,j,i]-step[:,i,j],step[:,i,i]+step[:,j,j])


def span(a):
    a = a[np.isfinite(a)]
    return [round(float(a.min()),5),round(float(a.max()),5)] if len(a) else None


def number(x):
    return type(x) in (float,int) and abs(x)<1e30


def vector(x):
    return isinstance(x,list) and len(x)==3 and all(number(v) for v in x)


def observations(lines):
    last = None
    for line in lines:
        if "[wheel-motion] " not in line:
            continue
        try:
            row = json.loads(line.split("[wheel-motion] ",1)[1])
        except ValueError:
            last = None
            continue
        if (not isinstance(row,dict) or not isinstance(row.get("vehicle"),str)
                or not number(row.get("ms")) or not isinstance(row.get("drawn"),dict)):
            last = None
            continue
        step = None
        if last and last["vehicle"]==row["vehicle"] and vector(row.get("previous")):
            dt = (row["ms"]-last["ms"])/1000
            # Never bridge a reset, long pause, non-monotonic clock or large teleport.
            if 0 < dt <= .125 and np.linalg.norm(row["previous"]) <= 100*dt:
                step = (dt,-row["previous"][1])
        yield row,step
        last = row


def summarize(rows, slow, max_omega):
    def drawn(key):
        angles = [row["drawn"].get(key) for row,_ in rows]
        return rotation(np.asarray([x if vector(x) else [np.nan]*3 for x in angles]))
    dt,ds = np.array([s or (np.nan,np.nan) for _,s in rows[1:]],float).reshape(-1,2).T
    valid = np.isfinite(dt)
    speed = ds/dt
    steer = np.array([r.get("steer") if number(r.get("steer")) else np.nan for r,_ in rows])
    chassis = transpose(drawn("chassis"))
    column = chassis @ drawn("steeringwheel")
    turns = np.degrees(twist(transpose(column[:-1]) @ column[1:],1))
    # Report the largest uninterrupted swing. Do not join steering across spawns.
    swings = []
    pos = 0
    for j in np.r_[np.flatnonzero(~valid | ~np.isfinite(turns)),len(turns)]:
        if j>pos:
            swings.append(float(np.ptp(np.r_[0,np.cumsum(turns[pos:j])])))
        pos = j+1
    out = dict(samples=len(rows),breaks=int((~valid).sum()),speed=span(speed),steer=span(steer),
               steeringSwingDeg=round(max(swings),3) if swings else None,corners={})
    phases = {"forward":(speed>=.15)&(speed<=slow),
              "reverse":(speed<=-.15)&(speed>=-slow)}
    # Compare consecutive quarter-second windows of signed travel. This
    # measures changes in speed, not driver throttle or brake commands.
    times = np.r_[0,np.cumsum(np.nan_to_num(dt))]
    # A single repeated position while the render thread advances can occur
    # at speed. Require a quarter second with zero 3D displacement.
    still = valid & np.array([r.get("previous")==[0,0,0] for r,_ in rows[1:]],bool)
    since = np.maximum.accumulate(np.where(still,0.,times[1:]))
    phases["rest"] = still & (times[1:]-since >= .25-1e-8)
    travel = np.r_[0,np.cumsum(np.nan_to_num(ds))]
    breaks = np.r_[0,np.cumsum(~valid)]
    end = np.arange(1,len(rows))
    mid = np.searchsorted(times,times[end]-.25)
    start = np.searchsorted(times,times[end]-.50)
    ok = (times[end]>=.5)&(breaks[end]==breaks[start])
    diff = np.zeros(len(dt))
    i,j,k = start[ok],mid[ok],end[ok]
    diff[ok] = ((travel[k]-travel[j])/(times[k]-times[j])
                -(travel[j]-travel[i])/(times[j]-times[i]))
    phases.update(faster=(speed>=.15)&(diff>.25),slower=(speed>=.15)&(diff<-.25))
    for corner in ("lf","rf","lr","rr"):
        wheel = chassis @ drawn("wheel_"+corner)
        cal = chassis @ drawn("caliper_"+corner)
        # World motion cancels. Conjugate the wheel step into its previous
        # caliper frame for a separate chassis-relative comparison.
        rel = transpose(cal) @ wheel
        step = rel[1:] @ transpose(rel[:-1])
        carrier = transpose(cal[:-1]) @ cal[1:]
        angle = -twist(step,0)
        ref = -twist(carrier @ step,0)
        fixed = twist(carrier,0)
        sign = np.sign(cal[:-1,0,0])
        angle *= sign
        ref *= sign
        seen = valid & np.isfinite(angle)
        usable = (seen & (np.abs(cal[:-1,0,0])>.5) & (sign*cal[1:,0,0]>.5)
                  & (step[:,0,0] > np.cos(np.radians(1))))
        result = dict(usable=int(usable.sum()),offAxis=int((seen&~usable).sum()),
                      caliperStepDeg=span(np.degrees(fixed[valid])),
                      yawDeg=span(np.degrees(np.arctan2(cal[:,1,0],cal[:,0,0]))))
        for phase,mask in phases.items():
            keep = mask & usable
            if not keep.any():
                continue
            spin = angle[keep]
            stats = dict(n=len(spin),rad=round(float(spin.sum()),5),
                         maxStep=round(float(np.max(abs(spin))),5))
            if phase!="rest":
                signed = spin * np.sign(ds[keep])
                stats.update(m=round(float(ds[keep].sum()),4),
                             along=int((signed>1e-4).sum()),against=int((signed< -1e-4).sum()),
                             chassisRad=round(float(ref[keep].sum()),5))
            if max_omega is not None:
                # The shared unwrapping check only needs each interval's
                # duration, angular change and distance, independently.
                checks = _motion(np.r_[0,np.cumsum(dt[keep])],spin,
                                 np.r_[0,np.cumsum(ds[keep])],1,max_omega,0.)
                stats["bounded"] = dict(Counter(r["result"] for r in checks))
            result[phase] = stats
        out["corners"][corner] = result
    return out


def analyze(lines, *, slow=2., max_omega=None):
    if not np.isfinite(slow) or slow<.15:
        raise ValueError("Invalid slow speed threshold")
    if max_omega is not None and (not np.isfinite(max_omega) or max_omega<0):
        raise ValueError("Invalid wheel speed bound")
    groups = defaultdict(list)
    for row,step in observations(lines):
        groups[row["vehicle"]].append((row,step))
    return dict(note="Apparent inter-frame spin. Positive rolls forward. Only bounded counts test aliasing.",
                slowMetresPerSecond=slow,minimumRestSeconds=.25,maxRadiansPerSecond=max_omega,
                vehicles={key:summarize(rows,slow,max_omega) for key,rows in groups.items()})


def brief(result):
    print(result["note"])
    for model,vehicle in result["vehicles"].items():
        print(model,{k:v for k,v in vehicle.items() if k!="corners"})
        print("  phase   corner: apparent rad / forward metres (along, against)")
        for phase in ("forward","reverse","faster","slower"):
            values = []
            for corner,data in vehicle["corners"].items():
                if phase in data:
                    p = data[phase]
                    values.append(f"{corner}: {p['rad']:.3f}/{p['m']:.3f} ({p['along']},{p['against']})")
            if values:
                print(f"  {phase:8}",*values)
        print("  peak rest step in rad / caliper step range in degrees")
        for corner,data in vehicle["corners"].items():
            print(" ",corner,data.get("rest",{}).get("maxStep"),data["caliperStepDeg"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    parser.add_argument("--brief",action="store_true",help="Print a short apparent-motion table instead of JSON")
    parser.add_argument("--slow",type=float,default=2.,help="Slow motion ceiling in m/s")
    parser.add_argument("--max-omega",type=float,help="Independent angular speed bound in rad/s")
    args = parser.parse_args()
    with args.log.open(encoding="utf-8",errors="replace") as stream:
        result = analyze(stream,slow=args.slow,max_omega=args.max_omega)
    if args.brief:
        brief(result)
    else:
        print(json.dumps(result,allow_nan=False))
