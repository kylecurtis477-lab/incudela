import os as _kiln_os
_KILN_HOME = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_HOME") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), "."))
_KILN_REPO = _kiln_os.path.abspath(_kiln_os.environ.get("KILN_REPO") or _kiln_os.path.join(_kiln_os.path.dirname(_kiln_os.path.abspath(__file__)), ".", ".."))
p=(_KILN_REPO + '/examples/user/kiln.cud')
s=open(p).read()
for a,b in [("MAXOPS = 256","MAXOPS = 2048"),("MAXOBJ = 16","MAXOBJ = 1024"),
            ("op_kind: u64[256]","op_kind: u64[2048]"),("op_obj: u64[256]","op_obj: u64[2048]"),
            ("op_a: f64[256]","op_a: f64[2048]"),("op_b: f64[256]","op_b: f64[2048]"),
            ("op_c: f64[256]","op_c: f64[2048]"),("op_d: f64[256]","op_d: f64[2048]"),
            ("op_line: u64[256]","op_line: u64[2048]"),("op_off: u64[256]","op_off: u64[2048]"),
            ("ov: f64[384]","ov: f64[24576]"),("ocol: u64[16]","ocol: u64[1024]"),("obj_on: u64[16]","obj_on: u64[1024]"),
            ("names: u8[1024]","names: u8[65536]")]:
    assert s.count(a)==1, a
    s=s.replace(a,b)
anchor = "    # ---- self-check and timing, printed on the serial console ----"
assert s.count(anchor)==1
bench = '''    bench_replay(1000, 0)
    bench_replay(1000, 1)
'''
s=s.replace(anchor, bench+anchor)
fn = '''
@unsafe
def bench_replay(n: u64, draw: u64):
# synthetic journal of n entries: boxes spread on a grid, each moved and rotated; measures replay (+render)
    save_n = nops
    i: u64 = 0
    nops = 0
    nnames = 0
    k: u64 = 0
    while nops < n:
        op_kind[nops] = 1
        op_obj[nops] = nnames
        op_a[nops] = 0.6
        op_b[nops] = 0.6
        op_c[nops] = 0.6
        op_off[nops] = 0
        nnames += 1
        nops += 1
        if nops < n:
            op_kind[nops] = 2
            op_obj[nops] = nnames - 1
            op_a[nops] = f64(k % 20) * 0.7 - 7.0
            op_b[nops] = f64((k / 20) % 20) * 0.7 - 7.0
            op_c[nops] = 0.0
            op_off[nops] = 0
            nops += 1
        if nops < n:
            op_kind[nops] = 3
            op_obj[nops] = nnames - 1
            op_a[nops] = 0.0
            op_b[nops] = 1.0
            op_c[nops] = 0.0
            op_d[nops] = f64(k * 7 % 90)
            op_off[nops] = 0
            nops += 1
        k += 1
    head = nops
    t0 = rdtsc()
    reps: u64 = 20
    i = 0
    while i < reps:
        replay(head)
        if draw != 0:
            render()
        i += 1
    t1 = rdtsc()
    out("kiln: bench entries ")
    out_u64(nops)
    out(" objects ")
    out_u64(nobj)
    if draw != 0:
        out(" replay+render")
    else:
        out(" replay-only")
    out(" avg cycles ")
    out_u64((t1 - t0) / reps)
    out(" triangles drawn ")
    out_u64(tris_drawn)
    out("\\n")
    flush()
    # restore the demo journal
    jlen2 = jlen
    parse_journal()
    head = nops
'''
a2 = "@unsafe\ndef checksum()"
assert s.count(a2)==1
s = s.replace(a2, fn.lstrip("\n") + "\n" + a2)
open(p,'w').write(s)
print("ok")
