"""Inspect raw signal records alongside a local SixNG-decoded MoVE graph.

Node semantics and runtime values are not inferred from unknown words.
"""
import argparse
import json
from pathlib import Path
import struct


def word(data,offset):
    if offset<0 or offset+4>len(data):raise ValueError("Truncated MoVE word")
    return struct.unpack_from("<I",data,offset)[0]


def node_payloads(data):
    """Split verified v19 multi-network containers into their node payloads."""
    offsets=[]
    cursor=0
    while cursor<len(data):
        start=cursor
        if data[start:start+4]!=b"MoVE" or word(data,start+4)!=19:
            raise ValueError("Unsupported MoVE container")
        declared=word(data,start+24)
        requests=word(data,start+32)
        cursor=start+36+4*requests
        flags=word(data,cursor)
        cursor+=4+4*flags
        tail=word(data,cursor)
        params=word(data,cursor+4)
        if tail>2:raise ValueError("Unsupported MoVE output reference")
        cursor+=8+5*params+10
        size=declared-12-4*(requests+flags)
        if size<8 or cursor+size>len(data):raise ValueError("Invalid MoVE payload size")
        offsets.append(data[cursor:cursor+size])
        cursor+=size
    return offsets


def inspect_network(payload,network):
    nodes={n["offset"]:n for n in network["nodes"]}
    result=[]
    for offset,node in sorted(nodes.items()):
        if offset<0 or offset+8>len(payload):raise ValueError("Node outside payload")
        node_type,index,key=struct.unpack_from("<HHI",payload,offset)
        if (node_type,index,f"{key:08x}")!=(node["type_id"],node["index"],node["hash"]):
            raise ValueError("Decoded graph differs from raw payload")
        if any(child not in nodes for child in node.get("children",[])):
            raise ValueError("Unresolved graph dependency")
        row={k:node[k] for k in ("offset","type_name","hash")}
        row["dependencies"]=node.get("children",[])
        for field in ("states","transitions","entry_rules","inputs","clip","param_hash"):
            if field in node:row[field]=node[field]
        if node_type==22:
            cursor=offset+40+word(payload,offset+40)
            count=word(payload,offset+44)
            if count!=node.get("signal_block_count",0):raise ValueError("Incomplete decoded signal blocks")
            records=[]
            for _ in range(count):
                size=word(payload,cursor)
                if size<4 or cursor+size>len(payload):raise ValueError("Invalid signal record")
                raw=payload[cursor:cursor+size]
                entry={"size":size,"words":[f"{word(raw,i):08x}" for i in range(0,size-3,4)]}
                # The observed steering blocks have a 12-byte prefix and
                # aligned four-word records. Keep the records raw: the words
                # may represent parameters, values, slots or flags.
                if size>=12 and (size-12)%16==0:
                    entry["alignedRecords"]=[entry["words"][i:i+4] for i in range(3,len(entry["words"]),4)]
                records.append(entry)
                cursor+=size
            row["signals"]=records
        result.append(row)
    return {"rootHash":network["root_hash"],"requests":network.get("requests",[]),
            "flags":network.get("flags",[]),"parameters":network.get("params",[]),"nodes":result}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,required=True)
    parser.add_argument("--decoded",type=Path,required=True,help="SixNG move-networks networks.jsonl")
    parser.add_argument("--entry",required=True)
    args=parser.parse_args()
    with args.decoded.open(encoding="utf-8") as source:
        entry=next((record for line in source if (record:=json.loads(line))["entry_id"]==args.entry),None)
    if entry is None:raise ValueError("Entry missing from decoded graph")
    payloads=node_payloads(args.raw.read_bytes())
    networks=entry["file"]["networks"]
    if len(payloads)!=len(networks):raise ValueError("MoVE network count differs")
    print(json.dumps([inspect_network(raw,network) for raw,network in zip(payloads,networks)],indent=2))


if __name__=="__main__":main()
