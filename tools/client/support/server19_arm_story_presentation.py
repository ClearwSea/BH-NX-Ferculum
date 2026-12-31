"""Allocate the writable state page for ARM presentation hooks."""
import struct
import server19_arm_native as n

def add_rw_page(path, va):
    data=bytearray(path.read_bytes());header=struct.unpack_from('<16sHHIIIIIHHHHHH',data)
    headers=[list(struct.unpack_from('<8I',data,header[5]+i*32)) for i in range(header[10])]
    assert va >= max(p[2]+p[5] for p in headers if p[0]==1)
    offset=n.align(len(data));data.extend(bytes(offset+4096-len(data)))
    table_offset=offset+2048;table_va=va+2048;count=len(headers)+1
    for p in headers:
        if p[0]==6:p[1:6]=[table_offset,table_va,table_va,count*32,count*32]
    headers.append([1,offset,va,va,4096,4096,6,4096])
    assert count*32 <= 2048
    for i,p in enumerate(headers):struct.pack_into('<8I',data,table_offset+i*32,*p)
    struct.pack_into('<I',data,28,table_offset);struct.pack_into('<H',data,44,count)
    path.write_bytes(data)
    return {'offset':offset,'va':va,'bytes':4096,'permissions':'RW, not executable','program_headers':count}
