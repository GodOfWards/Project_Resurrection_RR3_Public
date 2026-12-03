#!/usr/bin/env python3
"""Runs the new code of tools/rr3_selector_times.py (v3) in an arm64
emulator (unicorn: `python3 -m pip install unicorn`), with the game
functions it calls replaced by small Python versions, and checks what it
does:
- first race on a track and car: event 18130 gets the game's "never
  raced" record (+0..+0x17 = -1, bCompleted 0, bPreviouslyCompleted 1);
- an entry written by v2 with 0 bests gets -1 when loaded; an entry with
  a time keeps it;
- the leaderboard gate (0xda2a64): event 18130 returns 1 without calling
  0xf4b960; any other event calls it and gets its result back;
- the record left by a race is kept under its track and car and comes back
  when that track and car is picked again, also after other races;
- the car is the current garage car (index game+0xcd8, list game+0xae8,
  car id at instance+0x40), not the start call's third argument (the
  player skill, the same for every car here, as in game: issue #106);
- no current car (index -1, or past the list end): no swap, file unchanged;
- a missing file, a version 1 file, and an event 18130 with no record yet,
  work;
- the develified start function gets the original arguments and every
  callee-saved register, sp and lr are back as they were.
It does not show that the game's own functions behave as assumed (see
docs/details/race-selector-times-details.md); only a test in game does.

Usage: python3 tools/tests/rr3_selector_times_test.py
"""
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import rr3_selector_times as T  # noqa: E402
from unicorn import *  # noqa: E402,F401,F403
from unicorn.arm64_const import *  # noqa: E402,F401,F403
from unicorn import arm64_const  # noqa: E402
code=struct.pack(f'<{len(T.CODE_V3)}I',*T.CODE_V3)
CAVE=0x1ac0c40
STUBS=dict(GAME=0, START=0x135a844,TRACK_ID=0x991c8c,RECMGR=0x152dc60,REC_LOOKUP=0x9bb760,DOC_DIR=0x12a57f0,SNPRINTF=0x1e19830,FOPEN=0x1e17ce0,FWRITE=0x1e17d80,FREAD=0x1e17ea0,FCLOSE=0x1e17cf0,MALLOC=0x1e18ba0,FREE=0x1e18220,LB_PENDING=0xf4b960)
del STUBS['GAME']
BY={v:k for k,v in STUBS.items()}
DIR=tempfile.mkdtemp()+'/'
mu=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
def mp(a,s): mu.mem_map(a&~0xfff,((s+(a&0xfff))+0xfff)&~0xfff)
mp(CAVE,len(code)); mu.mem_write(CAVE,code)
pages=set(a&~0xfff for a in STUBS.values())
for p in pages: mu.mem_map(p,0x1000)
for a in STUBS.values(): mu.mem_write(a,struct.pack('<I',0xD65F03C0))
mu.mem_map(0x1f6d000,0x1000); GAME=0x50000000; mu.mem_map(GAME,0x20000)
mu.mem_write(0x1f6d5d8,struct.pack('<Q',0x1f6d600)); mu.mem_write(0x1f6d600,struct.pack('<Q',GAME))
EV=0x60000000; mu.mem_map(EV,0x1000); REC=0x60000800
HEAP=0x70000000; mu.mem_map(HEAP,0x40000)
STK=0x80000000; mu.mem_map(STK-0x10000,0x10000)
DOCS=0x61000000; mu.mem_map(DOCS,0x1000); mu.mem_write(DOCS,DIR.encode()+b'\0')
files={}; st={'rec_exists':True,'started':None}
def rstr(a):
    b=b''
    while True:
        c=mu.mem_read(a,1)
        if c==b'\0': return b.decode()
        b+=bytes(c); a+=1
def hook(mu,addr,size,u):
    n=BY.get(addr)
    if not n: return
    x=[mu.reg_read(getattr(arm64_const,'UC_ARM64_REG_X%d'%i)) for i in range(4)]
    r=0
    if n=='TRACK_ID': r=struct.unpack('<i',mu.mem_read(x[0],4))[0]&0xffffffff
    elif n=='RECMGR': r=0x1234
    elif n=='REC_LOOKUP':
        assert struct.unpack('<i',mu.mem_read(x[1],4))[0]==18130; r=REC if st['rec_exists'] else 0
    elif n=='MALLOC': r=HEAP
    elif n=='DOC_DIR': r=DOCS
    elif n=='SNPRINTF':
        s=rstr(DOCS)+'race_selector_times.dat'; mu.mem_write(x[0],s.encode()+b'\0'); r=len(s)
    elif n=='FOPEN':
        p=rstr(x[0]); m=rstr(x[1])
        if 'r' in m and not os.path.exists(p): r=0
        else: h=len(files)+1; files[h]=open(p,m); r=h
    elif n=='FREAD': r=len(d:=files[x[3]].read(x[1]*x[2])); mu.mem_write(x[0],d)
    elif n=='FWRITE': files[x[3]].write(bytes(mu.mem_read(x[0],x[1]*x[2]))); r=x[2]
    elif n=='FCLOSE': files.pop(x[0]).close()
    elif n=='FREE': pass
    elif n=='LB_PENDING': st['pending']=(x[0],x[1]&0xffffffff); r=0x55
    elif n=='START':
        st['started']=(x[0],x[1],x[2]&0xffffffff); mu.emu_stop(); return
    mu.reg_write(UC_ARM64_REG_X0,r)
mu.hook_add(UC_HOOK_CODE,hook)
SKILL=50                                   # what 0x1372f90 returns: not a car
GARAGE=GAME+0x10000                        # 24-byte entries, instance first
CARS=[6,382,1]                             # garage index -> car id
for i,c in enumerate(CARS):
    inst=GAME+0x18000+0x100*i
    mu.mem_write(GARAGE+24*i,struct.pack('<Q',inst)); mu.mem_write(inst+0x40,struct.pack('<i',c))
mu.mem_write(GAME+0xae8,struct.pack('<QQ',GARAGE,GARAGE+24*len(CARS)))
def race(track,car,index=None):
    if index is None: index=CARS.index(car)
    mu.mem_write(GAME+0xcd8,struct.pack('<i',index))
    mu.mem_write(EV,struct.pack('<i',18130)); mu.mem_write(EV+8,struct.pack('<i',track))
    mu.reg_write(UC_ARM64_REG_SP,STK-0x100); mu.reg_write(UC_ARM64_REG_X30,0xdead0000)
    for i in range(19,29): mu.reg_write(getattr(arm64_const,'UC_ARM64_REG_X%d'%i),0x1000+i)
    mu.reg_write(UC_ARM64_REG_X0,0xAAAA); mu.reg_write(UC_ARM64_REG_X1,EV); mu.reg_write(UC_ARM64_REG_X2,SKILL)
    st['started']=None
    mu.emu_start(CAVE,0xdead0000)
    assert st['started']==(0xAAAA,EV,SKILL), st['started']
    for i in range(19,29): assert mu.reg_read(getattr(arm64_const,'UC_ARM64_REG_X%d'%i))==0x1000+i
    assert mu.reg_read(UC_ARM64_REG_SP)==STK-0x100 and mu.reg_read(UC_ARM64_REG_X30)==0xdead0000
def best(): return struct.unpack('<i',mu.mem_read(REC+8,4))[0]
def rec(): return list(struct.unpack('<6i',mu.mem_read(REC,24)))
def setbest(v): mu.mem_write(REC+8,struct.pack('<i',v)); mu.mem_write(REC+0x31,b'\1\0')
F=DIR+'race_selector_times.dat'
# a version 1 file (keyed by skill) is not read
open(F,'wb').write(struct.pack('<4sIIii12x','RRST'.encode(),1,1,5,SKILL)+struct.pack('<ii',5,SKILL)+struct.pack('<14i',0,-1,12345,*[0]*11))
setbest(55555)
race(5,6); assert best()==-1               # first race of (5, Focus): never raced
assert rec()==[-1]*6 and bytes(mu.mem_read(REC+0x31,2))==b'\0\1'
setbest(60000); race(7,6); assert best()==-1
setbest(90000); race(5,6); assert best()==60000
race(5,382); assert best()==-1             # other car, same track, same skill: own entry (issue #106)
setbest(45000); race(5,6); assert best()==60000
race(5,382); assert best()==45000
setbest(70000); race(7,6); assert best()==90000
assert struct.unpack_from('<I',open(F,'rb').read(),4)[0]==2
T.list_file(F)
# no current car: no swap, file unchanged
before=open(F,'rb').read(); setbest(11111)
race(5,6,index=-1); assert best()==11111 and open(F,'rb').read()==before
race(5,6,index=len(CARS)); assert best()==11111 and open(F,'rb').read()==before
# a v2 file: (11, Focus) never raced under v2 (bests 0), (12, Focus) with a time
def entry(t,c,words): return struct.pack('<ii14i',t,c,*words)
open(F,'wb').write(struct.pack('<4sIIii12x',b'RRST',2,2,-1,-1)
    +entry(11,6,[0,-1,0,0,0,-1,2,7469,1,0,0,0,0,0])
    +entry(12,6,[3,-1,33333,0,40000,-1,2,7469,1,0,0,0,0,0]))
race(11,6); assert rec()==[-1]*6 and struct.unpack('<i',mu.mem_read(REC+0x18,4))[0]==2
race(12,6); assert rec()==[3,-1,33333,-1,40000,-1]
st['rec_exists']=False; race(9,6)
# leaderboard gate at 0xda2a64 (w1 = event id, loaded from [x21])
w=T.SITES_V3[1][2]; GATE=0xda2a64+(((w&0x3ffffff)^0x2000000)-0x2000000)*4
assert T.SITES_V3[1][0]==0xda2a64 and CAVE<=GATE<CAVE+len(code)
def gate(ev):
    st['pending']=None
    mu.reg_write(UC_ARM64_REG_SP,STK-0x100); mu.reg_write(UC_ARM64_REG_X30,0xda2a68)
    mu.reg_write(UC_ARM64_REG_X0,0xBBBB); mu.reg_write(UC_ARM64_REG_X1,ev)
    mu.mem_map(0xda2000,0x1000) if gate.first else None; gate.first=False
    mu.emu_start(GATE,0xda2a68)
    assert mu.reg_read(UC_ARM64_REG_SP)==STK-0x100
    return mu.reg_read(UC_ARM64_REG_X0)&0xffffffff
gate.first=True
assert gate(18130)==1 and st['pending'] is None
assert gate(4321)==0x55 and st['pending']==(0xBBBB,4321)
print('all checks passed')
