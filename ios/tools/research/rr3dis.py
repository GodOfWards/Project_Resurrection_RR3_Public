#!/usr/bin/env python3
# iOS research helper: disassemble vmaddr ranges of a thin arm64 Mach-O (iOS i00).
# Usage: python3 rr3dis.py EXE 0xSTART:0xEND [...]   (vmaddrs; file offset = vmaddr - 0x100000000)
# Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
# endorsed or supported by Electronic Arts.
import sys,capstone
b=open(sys.argv[1],'rb').read();B=0x100000000
md=capstone.Cs(capstone.CS_ARCH_ARM64,capstone.CS_MODE_ARM)
for a in sys.argv[2:]:
    s,e=[int(x,16) for x in a.split(':')]
    print('----',hex(s))
    for i in md.disasm(b[s-B:e-B],s): print(hex(i.address),i.mnemonic,i.op_str)
