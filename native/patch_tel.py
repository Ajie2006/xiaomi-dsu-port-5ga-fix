"""In-place DEX patch for telephony-common.jar (classes.dex):
CellularNetworkService$CellularNetworkServiceProvider.getNetworkRegistrationInfoAidl(int, int, RegStateResult):
When raw RegStateResult.rat == 30 (Xiaomi NR_CA), transportType == 1 (WWAN), domain == 2 (PS), and nri.isRegistered(),
call nri.setIsUsingCarrierAggregation(true) (technology is already 20 via ServiceState.rilRadioTechnologyToNetworkType).

Preserves exact code_item size (378 units), DEX file size, map_list, and hiddenapi_class_data_item.
"""
from pathlib import Path
import hashlib, struct, zipfile, zlib

ROOT = Path(r"E:\k70p\nr_native")
SRC_JAR = ROOT / "backup/system/system/framework/telephony-common.jar"
OUT_JAR = ROOT / "out/telephony-common.jar"
OUT_JAR.parent.mkdir(parents=True, exist_ok=True)

COFF = 0xC9478
EXPECTED_INSNS_SZ = 378

# Verified indices from tel_classes.dex
FLD_RAT = 1015                 # RegStateResult->rat:I (0x03f7)
MTH_IS_REG = 2230              # NetworkRegistrationInfo->isRegistered()Z (0x08b6)
MTH_SET_CA = 2238              # NetworkRegistrationInfo->setIsUsingCarrierAggregation(Z)V (0x08be)

def u16_signed(v):
    assert -32768 <= v <= 32767, f"s16 overflow: {v}"
    return v & 0xFFFF

def s8_byte(v):
    assert -128 <= v <= 127, f"s8 overflow: {v}"
    return v & 0xFF

def fix_dex_checksums(buf: bytearray):
    sha1 = hashlib.sha1(buf[32:]).digest()
    buf[12:32] = sha1
    adler = zlib.adler32(buf[12:]) & 0xFFFFFFFF
    struct.pack_into("<I", buf, 8, adler)

def main():
    with zipfile.ZipFile(SRC_JAR, "r") as zin:
        dex = bytearray(zin.read("classes.dex"))

    regs, ins, outs, tries, dbg, insns_sz = struct.unpack_from("<HHHHII", dex, COFF)
    assert (regs, ins, outs, tries, insns_sz) == (21, 4, 14, 0, EXPECTED_INSNS_SZ)

    u = list(struct.unpack_from(f"<{EXPECTED_INSNS_SZ}H", dex, COFF + 16))

    # Sanity-check original anchor instructions
    assert (u[54], u[55]) == (0x2A52, FLD_RAT), "anchor 0x006c mismatch"
    assert (u[143], u[144], u[145]) == (0x106E, 0x03AB, 0x0002), "anchor 0x011e mismatch"
    assert u[211] == 0x9128, "anchor 0x01a6 mismatch"
    assert (u[359], u[360]) == (0x000C, 0x0011), "anchor 0x02ce mismatch"

    # Build compacted EutranInfo block at units 143..211 (69 units total)
    # 1) Compacted EutranInfo (35 units: 143..177)
    blk = []
    # invoke-virtual {v2}, getEutranInfo() -> v2
    blk += [0x106E, 0x03AB, 0x0002, 0x020C]                 # 4u (143..146)
    # iget-object v4, v2, nrIndicators (0x03b7)
    blk += [0x2454, 0x03B7]                                  # 2u (147..148)
    # iget-boolean v11, v4, isNrAvailable (0x03d8)
    blk += [0x4B55, 0x03D8]                                  # 2u (149..150)
    # iget-boolean v15, v4, isEndcAvailable (0x03d7)
    blk += [0x4F55, 0x03D7]                                  # 2u (151..152)
    # iget-boolean v4, v4, isDcNrRestricted (0x03d6)
    blk += [0x4455, 0x03D6]                                  # 2u (153..154)
    # iget-object v12, v2, lteVopsInfo (0x03b6)
    blk += [0x2C54, 0x03B6]                                  # 2u (155..156)
    # iget-boolean v14, v12, isVopsSupported (0x03cb)
    blk += [0xCE55, 0x03CB]                                  # 2u (157..158)
    # iget-boolean v12, v12, isEmcBearerSupported (0x03ca)
    blk += [0xCC55, 0x03CA]                                  # 2u (159..160)
    # invoke-direct {v0, v14, v12}, convertHalLteVopsSupportInfo (0x1303) -> v0
    blk += [0x3070, 0x1303, 0x0CE0, 0x000C]                  # 4u (161..164)
    # iget-byte v14, v2, lteAttachResultType (0x03b5)
    blk += [0x2E56, 0x03B5]                                  # 2u (165..166)
    # iget v2, v2, extraInfo (0x03b4)
    blk += [0x2252, 0x03B4]                                  # 2u (167..168)
    # Register shuffles matching original exit state into 0x00c8 (unit 100):
    # v12 = v0 (LteVopsSupportInfo), v0 = v11 (isNrAvailable), v11 = v2 (extraInfo), v2 = v14 (attachResultType)
    blk += [0x0C07]                                          # move-object v12, v0 (1u, 169)
    blk += [0xB001]                                          # move v0, v11        (1u, 170)
    blk += [0x2B01]                                          # move v11, v2        (1u, 171)
    blk += [0xE201]                                          # move v2, v14        (1u, 172)
    blk += [0x1113, 0x0000]                                  # const/16 v17, 0     (2u, 173..174)
    blk += [0x1413, 0x0000]                                  # const/16 v20, 0     (2u, 175..176)
    blk += [0x0E12]                                          # const/4 v14, 0      (1u, 177)
    goto_unit = 143 + len(blk)                               # 178
    blk += [0x0028 | (s8_byte(100 - goto_unit) << 8)]        # goto unit 100       (1u, 178)
    assert len(blk) == 36

    # 2) Hook 1 at unit 179 (10 units: 179..188):
    # Called from unit 54 (0x006c), returns to unit 56 (0x0070)
    hook1_unit = 143 + len(blk)                              # 179
    assert hook1_unit == 179
    blk += [0x2A52, FLD_RAT]                                 # iget v10, v2, rat   (2u, 179..180)
    blk += [0x0B13, 30]                                      # const/16 v11, 30    (2u, 181..182)
    blk += [0xBA33, u16_signed(4)]                           # if-ne v10, v11, +4 -> unit 187 (2u, 183..184)
    blk += [0x1202, 10]                                      # move/from16 v18, v10 (2u, 185..186)
    back_unit = 143 + len(blk)                               # 187
    blk += [0x0029, u16_signed(56 - back_unit)]              # goto/16 unit 56     (2u, 187..188)

    # 3) Hook 2 at unit 189 (22 units: 189..210):
    # Called from unit 359 (0x02ce) right after Builder.build()
    hook2_unit = 143 + len(blk)                              # 189
    assert hook2_unit == 189
    ret_unit = hook2_unit + 21                               # 210
    blk += [0x000C]                                          # 189: move-result-object v0 (1u)
    blk += [0x0202, 18]                                      # 190..191: move/from16 v2, v18 (2u)
    blk += [0x0113, 30]                                      # 192..193: const/16 v1, 30 (2u)
    blk += [0x1233, u16_signed(ret_unit - 194)]              # 194..195: if-ne v2, v1, :ret (2u)
    blk += [0x0202, 19]                                      # 196..197: move/from16 v2, v19 (2u)
    blk += [0x1112]                                          # 198: const/4 v1, 1 (1u)
    blk += [0x1233, u16_signed(ret_unit - 199)]              # 199..200: if-ne v2, v1, :ret (2u)
    blk += [0x106E, MTH_IS_REG, 0x0000]                      # 201..203: invoke-virtual {v0}, isRegistered()Z (3u)
    blk += [0x020A]                                          # 204: move-result v2 (1u)
    blk += [0x0238, u16_signed(ret_unit - 205)]              # 205..206: if-eqz v2, :ret (2u)
    blk += [0x206E, MTH_SET_CA, 0x0010]                      # 207..209: invoke-virtual {v0, v1}, setIsUsingCarrierAggregation(Z)V (3u)
    assert 143 + len(blk) == ret_unit
    blk += [0x0011]                                          # 210: return-object v0 (1u)

    # Pad to 69 units (unit 211 = nop)
    assert len(blk) <= 69, f"overflow: {len(blk)}"
    while len(blk) < 69:
        blk.append(0x0000)

    # Apply patches into u[]
    u[143:212] = blk
    # Unit 54..55: goto/16 hook1_unit
    u[54] = 0x0029
    u[55] = u16_signed(hook1_unit - 54)
    # Unit 359..360: goto/16 hook2_unit
    u[359] = 0x0029
    u[360] = u16_signed(hook2_unit - 359)

    assert len(u) == EXPECTED_INSNS_SZ
    dex[COFF + 16 : COFF + 16 + EXPECTED_INSNS_SZ * 2] = struct.pack(f"<{EXPECTED_INSNS_SZ}H", *u)
    fix_dex_checksums(dex)

    with zipfile.ZipFile(SRC_JAR, "r") as zin, zipfile.ZipFile(OUT_JAR, "w") as zout:
        for info in zin.infolist():
            data = bytes(dex) if info.filename == "classes.dex" else zin.read(info.filename)
            ni = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            ni.compress_type = info.compress_type
            ni.external_attr = info.external_attr
            if info.filename.endswith(".dex") and info.compress_type == zipfile.ZIP_STORED:
                pad = (-(zout.fp.tell() + 30 + len(info.filename.encode("utf8")) + 4)) % 4
                ni.extra = struct.pack("<HH", 0xD935, pad) + bytes(pad)
            zout.writestr(ni, data)

    with zipfile.ZipFile(OUT_JAR, "r") as zchk:
        assert zchk.testzip() is None
    print(f"Patched telephony-common.jar OK: hook1@{hook1_unit} hook2@{hook2_unit} ret@{ret_unit}")
    print(f"Wrote {OUT_JAR} ({OUT_JAR.stat().st_size} B) sha256={hashlib.sha256(OUT_JAR.read_bytes()).hexdigest()}")

if __name__ == "__main__":
    main()
