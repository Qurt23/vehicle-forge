// Experimental, read-only observation of the pinned 1.0.2.1 title.
// Prepend globalThis.forgeTitleBase = "0x..." from the isolated runner log.
// Attach only to the locally approved test process. No game state is written.
if (typeof globalThis.forgeTitleBase !== "string") throw Error("Supply the verified live title image base");
const base=ptr(globalThis.forgeTitleBase);
function verified(rva,expected) {
    const address=base.add(rva);
    const bytes=new Uint8Array(address.readByteArray(expected.length/2));
    const hex=Array.from(bytes,value=>value.toString(16).padStart(2,"0")).join("");
    if(hex!==expected)throw Error("Title code signature differs at RVA "+rva.toString(16));
    return address;
}
const steering=verified(0x00a61be0,"564883ec204889ce488b4910");
const flag=verified(0x04ffb0b0,"564883ec3085d2741d4589c1");
const integer=verified(0x04f992b0,"5657534883ec204489cf4c89");
const last=new Map(),initial=new Set();
let steeringCount=0,graphCount=0;
Interceptor.attach(steering,{
    onEnter(args){this.object=args[0]},
    onLeave(){
        try {
            const object=this.object,table=object.add(8).readPointer();
            const angle=object.add(0x38).readFloat(),phase=object.add(0x3c).readFloat();
            const limits=[table.add(0x14).readFloat(),table.add(0x18).readFloat()];
            if(!Number.isFinite(angle)||!Number.isFinite(phase)||phase<0||phase>1||
               !limits.every(value=>Number.isFinite(value)&&value>0&&value<1080))return;
            const key=object.toString(),previous=last.get(key),time=Date.now();
            if(previous&&time-previous.time<200)return;
            if(previous&&Math.abs(previous.angle-angle)<.02&&time-previous.time<2000)return;
            if(Math.abs(angle)<.005&&initial.has(limits.join(",")))return;
            if(steeringCount++>=120)return;
            initial.add(limits.join(","));
            last.set(key,{time,angle});
            send({kind:"steering",time,angle,phase,limits});
        } catch(error) { /* A transient object may have retired. */ }
    }
});
const keys=new Set([0x512ab651,0x7f030e3e,0x470790c1,0xb21a93f6,0xb2a169ae,
                    0x64e7a91c,0x6e2b8568,0x66cbd97b,0xd87b53b1,0xca3a4436,0x70ff7be7]);
for(const [address,kind] of [[flag,"flag"],[integer,"integer"]]) {
    Interceptor.attach(address,{onEnter(args){
        const key=args[1].toUInt32();
        if(!keys.has(key))return;
        const value=kind==="integer"?args[3].toInt32():args[2].toInt32();
        const tag=kind+":"+key+":"+value;
        if(initial.has(tag)||graphCount++>=60)return;
        initial.add(tag);
        send({kind,key:key.toString(16),value,time:Date.now()});
    }});
}
send({kind:"ready"});
