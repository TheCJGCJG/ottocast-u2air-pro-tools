import sys
from unicorn import *
from unicorn.arm_const import *
d=open('lylinkapp.showui','rb').read()
FIXED=0x2f97c
def run(payload, length=None, base_fill=b'\xAA'):
    mu=Uc(UC_ARCH_ARM,UC_MODE_ARM)
    mu.mem_map(0x10000,0x30000*2)           # up to 0x70000
    mu.mem_write(0x10000,d[:0x23000])
    mu.mem_map(0x7000000,0x10000)
    sp=0x7008000
    mu.mem_write(sp+628,base_fill*300)
    mu.mem_write(sp+628,payload)
    n=len(payload) if length is None else length
    mu.reg_write(UC_ARM_REG_SP,sp)
    mu.reg_write(UC_ARM_REG_R7,n)
    mu.reg_write(UC_ARM_REG_R0,0x12345678)
    mu.reg_write(UC_ARM_REG_R2,0x4444)
    mu.reg_write(UC_ARM_REG_R3,1); mu.reg_write(UC_ARM_REG_R1,1)
    # run from the redirected site until the wrapper call (bl 0x1e004 inside the cave)
    mu.hook_add(UC_HOOK_CODE,lambda uc,a,s,u:uc.emu_stop() if a==0x1e004 else None,begin=0x1e004,end=0x1e004)
    mu.emu_start(0x22a54,0x40000,count=500)
    r=lambda x: mu.reg_read(x)
    assert r(UC_ARM_REG_PC)==0x1e004,hex(r(UC_ARM_REG_PC))
    r2=r(UC_ARM_REG_R2)
    s=bytes(mu.mem_read(r2,300)).split(b'\0')[0]
    assert r(UC_ARM_REG_R0)==0x12345678 and r(UC_ARM_REG_R1)==1 and r(UC_ARM_REG_R3)==1
    assert r(UC_ARM_REG_R7)==n
    return r2,s
U=b'00000000-1111-2222-3333-444444444444'
url=b'maps:/car/instrumentcluster?showCompass=user&showETA=yes&showSpeedLimit=no'
# rcpservice's real sender: length = len(uuid)+1+len(url), one short of the NUL; 0xAA garbage follows.
cases=[
 ('real sender, no NUL in length',U+b'|'+url,None,('url',url)),
 ('with NUL in length',U+b'|'+url+b'\0',None,('url',url)),
 ('no pipe',U,None,('fixed',)),
 ('url not maps',U+b'|http://x',None,('fixed',)),
 ('empty url',U+b'|',None,('fixed',)),
 ('len 1',b'a',None,('fixed',)),
 ('len 0',b'',0,('fixed',)),
 ('len 256',(b'a'*10+b'|m'+b'b'*244),None,('fixed',)),
 ('len 255 ok',(b'a'*10+b'|m'+b'b'*243),None,('url',b'm'+b'b'*243)),
 ('len 2 only pipe+m',b'|m',None,('url',b'm')),
 ('NUL before pipe',b'ab\0|maps:x',None,('url',b'maps:x')),
]
bad=0
for name,p,l,exp in cases:
    r2,s=run(p,l)
    ok = (r2==FIXED) if exp[0]=='fixed' else (s==exp[1] and r2!=FIXED)
    print(('ok  ' if ok else 'FAIL'),name,hex(r2),s[:50])
    bad+=not ok
sys.exit(bad)
