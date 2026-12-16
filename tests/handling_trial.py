"""Read the private Vise Forge trial logs. Never interpret a spawn toast as entry."""
import argparse
import json
import math
import re
from pathlib import Path


def summarize(folder):
    def read(name):
        return (folder/name).read_text(encoding="utf-8",errors="replace")
    messages=read("vise.log")
    native=read("studio-session.log")
    requested=read("studio-session.check").splitlines()
    actual=read("studio-session.check.results").splitlines()
    samples=[tuple(map(float,x)) for x in re.findall(
        r"drive t=([.\d]+) seated=([01]) car=([-.\d]+),([-.\d]+),([-.\d]+) ped=\S+ speed=([-.\d]+) heading=([-.\d]+)",messages)]
    faults=re.findall(r"first-chance exception (\w+) at \S+?\+(0x\w+) \(read (0x\w+)",native)
    result=dict(requested=len(requested),registry_match=bool(requested) and
        len(requested)==len(set(requested)) and actual==[v+" 1 1" for v in requested],
        samples=len(samples),faults=faults)
    if not samples:
        return result
    seats=[]
    forward=[]
    turn=[]
    for row in samples:
        if not seats or seats[-1]!=int(row[1]):
            seats.append(int(row[1]))
    for a,b in zip(samples,samples[1:]):
        dt=b[0]-a[0]
        if not (a[1] and b[1] and 0<dt<0.6):
            continue
        x,y=b[2]-a[2],b[3]-a[3]
        forward.append((-math.sin(a[6])*x+math.cos(a[6])*y)/dt)
        if min(a[5],b[5])>2:
            turn.append(math.remainder(b[6]-a[6],math.tau))
    result.update(seat_transitions=seats,peak_speed=max(r[5] for r in samples),
        seated_forward_range=[round(f(forward),3) for f in (min,max)] if forward else None,
        heading_step_range=[round(f(turn),4) for f in (min,max)] if turn else None)
    # Compare like-for-like speed intervals on a single occupied segment.
    # Never span a seat change or a gap in the telemetry.
    peak=max(range(len(samples)),key=lambda i:samples[i][5] if samples[i][1] else -1)
    if samples[peak][1] and samples[peak][5]>2:
        first=peak
        while first and samples[first][5]>0.1 and samples[first-1][1] and 0<samples[first][0]-samples[first-1][0]<0.6:
            first-=1
        if samples[first][5]<=0.1:
            result["start_xyz"]=samples[first][2:5]
            result["heading_to_peak_rad"]=round(sum(math.remainder(b[6]-a[6],math.tau)
                for a,b in zip(samples[first:peak],samples[first+1:peak+1])),4)
            times=[]
            for a,b in zip(samples[first:peak],samples[first+1:peak+1]):
                if abs(b[4]-a[4])>=math.hypot(b[2]-a[2],b[3]-a[3]):break
                for speed in (1,8):
                    if a[5]<speed<=b[5]:
                        times.append(a[0]+(b[0]-a[0])*(speed-a[5])/(b[5]-a[5]))
                if len(times)==2 and b[5]>=8:
                    result["acceleration_1_to_8_seconds"]=round(times[1]-times[0],3)
                    break
        crossings=[]
        for a,b in zip(samples[peak:],samples[peak+1:]):
            if not (a[1] and b[1] and 0<b[0]-a[0]<0.6):break
            # A terrain-loading fall produces high scalar speed without driving.
            horizontal=math.hypot(b[2]-a[2],b[3]-a[3])
            if abs(b[4]-a[4])>=horizontal:break
            if not crossings and min(a[5],b[5])>8:continue
            if b[5]>=a[5]:break
            for speed in (8,3):
                if a[5]>=speed>b[5]:
                    crossings.append(a[0]+(b[0]-a[0])*(a[5]-speed)/(a[5]-b[5]))
            if len(crossings)==2:
                result["deceleration_8_to_3_seconds"]=round(crossings[1]-crossings[0],3)
                break
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders",nargs="+",type=Path)
    print(json.dumps({f.name:summarize(f) for f in parser.parse_args().folders},indent=2))
