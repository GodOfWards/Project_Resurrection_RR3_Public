#!/usr/bin/env python3
# iOS research helper: code references (adrp+add/ldr) and data pointers to strings.
# Usage: python3 xref.py EXE HEXOFF [HEXOFF ...]   (file offsets of the strings, hex without 0x)
# Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
# endorsed or supported by Electronic Arts.
import struct,sys
b=open(sys.argv[1],'rb').read()
T0,TS,BASE=0x4000,0x226908c,0x100000000
tg={int(x,16)+BASE:x for x in sys.argv[2:]}
pages={}
for v in tg: pages.setdefault(v&~0xfff,[]).append(v)
w=struct.unpack_from('<%dI'%(TS//4),b,T0)
res={v:[] for v in tg}
for i,ins in enumerate(w):
    if ins&0x9f000000!=0x90000000: continue
    pc=BASE+T0+i*4;rd=ins&31
    imm=((ins>>29)&3)|(((ins>>5)&0x7ffff)<<2)
    if imm&(1<<20): imm-=1<<21
    pg=(pc&~0xfff)+(imm<<12)
    if pg not in pages: continue
    for j in range(1,12):
        if i+j>=len(w):break
        n=w[i+j]
        if n&0xffc00000==0x91000000 and (n>>5)&31==rd:
            a=pg+((n>>10)&0xfff)
            if a in res: res[a].append(hex(pc))
            break
for v,x in tg.items():
    ptr=b.find(struct.pack('<Q',v))
    print(x,b[v-BASE:b.find(b'\0',v-BASE)][:40],'code',res[v][:8],'ptr@',hex(ptr) if ptr>=0 else '-')
