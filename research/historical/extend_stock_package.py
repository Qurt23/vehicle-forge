"""Append one independently decoded vehicle to the private stock package."""
import struct
from late_vehicle_package import MODEL, NAME, address, directory, model, string_bytes
from metadata_control import system, u


def extend(stock, donor, *, schemas_only=False, link_vehicle=True, reserve_vehicle=False):
    output = bytearray(stock)
    blocks = directory(stock)
    source = directory(donor)

    def append(data):
        output.extend(bytes(-len(output) % 16))
        offset = len(output)
        output.extend(data)
        return 0x50000000 + offset

    def add_block(kind, data):
        blocks.append((kind, len(data), append(data)))
        return len(blocks)

    def merge_table(header, count_at, stride, ptr_at, count_field, element_size):
        records = {}
        for body in (stock, donor):
            start = system(u("Q",body,header))
            for i in range(u("H",body,count_at)):
                at = start+i*stride
                record = bytearray(body[at:at+stride])
                key = u("Q",record,0)
                pointer = u("Q",record,ptr_at)
                n = u("H" if stride==32 else "I",record,count_field)
                data = b""
                if n:
                    pos = system(pointer)
                    data = body[pos:pos+n*element_size]
                    if len(data)!=n*element_size: raise ValueError("truncated schema")
                struct.pack_into("<Q",record,ptr_at,0)
                if key in records:
                    if records[key][:2] != (record,data): raise ValueError("incompatible schema")
                    continue
                actual = pointer if body is stock else append(data) if n else 0
                records[key] = record,data,actual
        table = bytearray()
        for record,data,pointer in records.values():
            struct.pack_into("<Q",record,ptr_at,pointer)
            table.extend(record)
        struct.pack_into("<Q",output,header,append(table))
        struct.pack_into("<H",output,count_at,len(records))

    merge_table(40,72,32,16,30,16)
    merge_table(48,74,24,8,16,16)
    if schemas_only:
        # Keep the known carrier extent used by the private VFS mapping.
        # The stock block directory, root array and child graph stay in place.
        target=147056-16
        if len(output)>target:
            raise ValueError("schema tables exceed the validated carrier extent")
        output.extend(bytes(target-len(output)))
        return bytes(output)
    row,_ = model(donor,source,NAME)
    definition = bytearray(donor[row:row+1152])
    # Non-null serialized string and hash-array references of this specific input,
    # including the hash array inside the inline member at +0x78.
    strings = {}
    for field in (8,40):
        ref = u("Q",definition,field)
        string_bytes(donor,source,ref)  # Verify the complete terminated string.
        block = ref & 4095
        if ref & 0xff000:
            raise ValueError("unexpected string reference flags")
        if block not in strings:
            kind,size,_ = source[block-1]
            _,at = address(block,source,size)
            strings[block] = add_block(kind,donor[at:at+size])
        struct.pack_into("<Q",definition,field,(ref & ~4095) | strings[block])

    # Preserve shared array backing storage and relative offsets. Copy only
    # the occupied span of each donor block, including any reserved capacity.
    arrays = {}
    for field in (72,88,104,136):
        capacity,count,ref = struct.unpack_from("<IIQ",definition,field-8)
        kind,_ = address(ref,source,4*capacity)
        if kind != 0x4a or count > capacity or ref & 0xff000:
            raise ValueError("unexpected donor hash-array descriptor")
        arrays.setdefault(ref & 4095,[]).append((field,ref >> 20,4*capacity))
    for block,entries in arrays.items():
        first = min(offset for _,offset,_ in entries)
        end = max(offset+length for _,offset,length in entries)
        _,at = address(block | (first << 20),source,end-first)
        new_block = add_block(0x4a,donor[at:at+end-first])
        if new_block > 4095:
            raise ValueError("block directory exceeds reference encoding")
        for field,offset,_ in entries:
            struct.pack_into("<Q",definition,field,new_block | ((offset-first) << 20))
    seat_ref = u("Q",definition,0x380)
    seat_kind,seat_at = address(seat_ref, source, 32)
    if seat_kind != 0x7f19d65b or u("H",definition,0x388)!=1:
        raise ValueError("unexpected seat attachment descriptor")
    struct.pack_into("<Q",definition,0x380,add_block(seat_kind, donor[seat_at:seat_at+32]))
    vehicle = add_block(MODEL,definition)
    _,root = address(u("I",stock,32),blocks,56)
    count = u("I",stock,root+44)
    kind,array = address(u("Q",stock,root+48),blocks,count*8)
    if count!=34 or kind!=7: raise ValueError("unexpected control root")
    refs = stock[array:array+count*8]+struct.pack("<Q",vehicle)
    extended_array=add_block(kind,refs)
    if reserve_vehicle:
        struct.pack_into("<IIQ",output,root+40,count,count,extended_array)
    elif link_vehicle:
        struct.pack_into("<IIQ",output,root+40,count+1,count+1,extended_array)
    ptr = append(b"".join(struct.pack("<IIQ",*entry) for entry in blocks))
    struct.pack_into("<Q",output,56,ptr)
    struct.pack_into("<H",output,76,len(blocks))
    carrier_size = 147056 - 16  # Extent accepted by the isolated runner mapping.
    if len(output) > carrier_size:
        raise ValueError("extended directory exceeds private carrier extent")
    output.extend(bytes(carrier_size-len(output)))
    return bytes(output)
