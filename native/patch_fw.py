"""In-place DEX patch for framework.jar (classes3.dex):
ServiceState.rilRadioTechnologyToNetworkType(int): map RIL_RADIO_TECHNOLOGY_NR_CA (30) -> NETWORK_TYPE_NR (20).
Preserves exact code_item size (100 units), DEX file size, map_list, and hiddenapi_class_data_item.
"""
from pathlib import Path
import hashlib, struct, zipfile, zlib

ROOT = Path(r"E:\k70p\nr_native")
SRC_JAR = ROOT / "backup/system/system/framework/framework.jar"
OUT_JAR = ROOT / "out/framework.jar"
OUT_JAR.parent.mkdir(parents=True, exist_ok=True)

COFF = 0x48472C
EXPECTED_INSNS_SZ = 100

# Exact original mapping for 1..20:
MAPPING = {
    1: 1, 2: 2, 3: 3, 4: 4, 5: 4, 6: 7, 7: 5, 8: 6, 9: 8, 10: 9,
    11: 10, 12: 12, 13: 14, 14: 13, 15: 15, 16: 16, 17: 17, 18: 18, 19: 19, 20: 20,
}

def build_insns():
    u = []
    # Unit 0: if (v1 == 30) return 20;
    # const/16 v0, 30
    u += [0x0013, 30]              # units 0..1
    # if-ne v1, v0, +5 (jump to unit 7 = packed-switch)
    # format 22t: op=0x33, A=v1 (low nibble), B=v0 (high nibble) -> 0x0133
    u += [0x0133, 5]               # units 2..3
    # const/16 v0, 20
    u += [0x0013, 20]              # units 4..5
    # return v0
    u += [0x000F]                  # unit 6

    # Unit 7: packed-switch v1, +(56 - 7) = +49
    sw_unit = len(u)
    assert sw_unit == 7
    payload_unit = 56  # even -> 4-byte aligned, exact original payload position
    rel = payload_unit - sw_unit
    u += [0x012B, rel & 0xFFFF, (rel >> 16) & 0xFFFF]  # units 7..9

    # Default case (unit 10): return 0
    u += [0x0012, 0x000F]          # units 10..11: const/4 v0, 0; return v0

    # Shared identity return (unit 12): return v1
    id_unit = len(u)
    u += [0x010F]                  # unit 12: return v1

    # Non-identity cases (unique return values)
    val_unit = {}
    for val in sorted(set(v for k, v in MAPPING.items() if k != v)):
        val_unit[val] = len(u)
        if -8 <= val <= 7:
            # const/4 v0, val: op=0x12, A=0, B=val&0xf
            u += [0x0012 | ((val & 0xF) << 12), 0x000F]
        else:
            u += [0x0013, val & 0xFFFF, 0x000F]

    assert len(u) <= payload_unit, f"overflow: {len(u)} > {payload_unit}"
    while len(u) < payload_unit:
        u.append(0x0000)  # nop padding

    # packed-switch-payload at unit 56: ident=0x0100, size=20, first_key=1
    u += [0x0100, 20, 1, 0]
    for k in range(1, 21):
        v = MAPPING[k]
        target = id_unit if k == v else val_unit[v]
        off = target - sw_unit
        u += [off & 0xFFFF, (off >> 16) & 0xFFFF]

    assert len(u) == EXPECTED_INSNS_SZ, f"len={len(u)}"
    return struct.pack(f"<{len(u)}H", *u)

def simulate(insns_bytes, arg):
    u = struct.unpack(f"<{len(insns_bytes)//2}H", insns_bytes)
    regs = [0, arg]
    pc = 0
    for _ in range(50):
        w = u[pc]
        op = w & 0xFF
        if op == 0x00:
            pc += 1
        elif op == 0x12:
            a = (w >> 8) & 0xF
            b = (w >> 12) & 0xF
            if b >= 8: b -= 16
            regs[a] = b; pc += 1
        elif op == 0x13:
            a = (w >> 8) & 0xFF
            b = struct.unpack("<h", struct.pack("<H", u[pc+1]))[0]
            regs[a] = b; pc += 2
        elif op == 0x33:
            a = (w >> 8) & 0xF; b = (w >> 12) & 0xF
            off = struct.unpack("<h", struct.pack("<H", u[pc+1]))[0]
            pc = pc + off if regs[a] != regs[b] else pc + 2
        elif op == 0x2B:
            a = (w >> 8) & 0xFF
            off = struct.unpack("<i", struct.pack("<HH", u[pc+1], u[pc+2]))[0]
            p = pc + off
            ident, sz = u[p], u[p+1]
            assert ident == 0x0100
            fk = struct.unpack("<i", struct.pack("<HH", u[p+2], u[p+3]))[0]
            idx = regs[a] - fk
            if 0 <= idx < sz:
                t = struct.unpack("<i", struct.pack("<HH", u[p+4+idx*2], u[p+5+idx*2]))[0]
                pc = pc + t
            else:
                pc += 3
        elif op == 0x0F:
            a = (w >> 8) & 0xFF
            return regs[a]
        else:
            raise AssertionError(f"unexpected op {op:#x} at {pc}")
    raise AssertionError("loop")

def fix_dex_checksums(buf: bytearray):
    sha1 = hashlib.sha1(buf[32:]).digest()
    buf[12:32] = sha1
    adler = zlib.adler32(buf[12:]) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 8, adler)

def main():
    new_insns = build_insns()
    # Exhaustive simulation verification
    for rt in range(-5, 110):
        expected = 20 if rt == 30 else MAPPING.get(rt, 0)
        got = simulate(new_insns, rt)
        assert got == expected, f"rt={rt}: expected {expected}, got {got}"
    print("Bytecode simulation verified for rt=-5..109 (including 30->20).")

    with zipfile.ZipFile(SRC_JAR, "r") as zin:
        dex = bytearray(zin.read("classes3.dex"))
        regs, ins, outs, tries, dbg, insns_sz = struct.unpack_from("<HHHHII", dex, COFF)
        assert (regs, ins, outs, tries, insns_sz) == (2, 1, 0, 0, EXPECTED_INSNS_SZ)
        dex[COFF + 16 : COFF + 16 + EXPECTED_INSNS_SZ * 2] = new_insns
        fix_dex_checksums(dex)

        with zipfile.ZipFile(OUT_JAR, "w") as zout:
            for info in zin.infolist():
                data = bytes(dex) if info.filename == "classes3.dex" else zin.read(info.filename)
                ni = zipfile.ZipInfo(info.filename, date_time=info.date_time)
                ni.compress_type = info.compress_type
                ni.external_attr = info.external_attr
                if info.filename.endswith(".dex") and info.compress_type == zipfile.ZIP_STORED:
                    pad = (-(zout.fp.tell() + 30 + len(info.filename.encode("utf8")) + 4)) % 4
                    ni.extra = struct.pack("<HH", 0xD935, pad) + bytes(pad)
                zout.writestr(ni, data)

    with zipfile.ZipFile(OUT_JAR, "r") as zchk:
        assert zchk.testzip() is None
    print(f"Wrote {OUT_JAR} ({OUT_JAR.stat().st_size} B) sha256={hashlib.sha256(OUT_JAR.read_bytes()).hexdigest()}")

if __name__ == "__main__":
    main()
