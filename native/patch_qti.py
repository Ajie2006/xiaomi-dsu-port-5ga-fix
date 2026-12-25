"""Patch qti-telephony-common.jar:
Replace Meizu private OEM Hook (0x81f4e / cmd 0x76) in QtiRilInterface.qcRilSetNrCaEnable(boolean, int)
with Xiaomi QCRILHOOK_FEATURE_CTL_CMN (0x802b0) for feature 7 (NR-CA) and feature 20 (5G-A) on phoneId.
Preserves all existing patches in qti-telephony-common.jar (qcRilSet5GMode / qcRilGetIccIdForPhone).
"""
from pathlib import Path
import hashlib, shutil, struct, subprocess, zipfile

ROOT = Path(r"E:\k70p\nr_native")
WORK = ROOT / "work/qti_patch"
SRC_JAR = ROOT / "backup/system_ext/framework/qti-telephony-common.jar"
OUT_JAR = ROOT / "out/qti-telephony-common.jar"
OUT_JAR.parent.mkdir(parents=True, exist_ok=True)

JDK = Path(r"C:\Program Files\Java\jdk-21.0.12.1\bin")
BAKSMALI = Path(r"E:\k70p\dna_bake\baksmali.jar")
SMALI_CP = r"E:\k70p\native_port\*;E:\k70p\dna_bake\baksmali.jar"

def run(*cmd):
    subprocess.run([str(x) for x in cmd], check=True)

def main():
    if WORK.exists():
        shutil.rmtree(WORK)
    WORK.mkdir(parents=True)
    dex_in = WORK / "classes.dex"
    smali_dir = WORK / "smali"
    with zipfile.ZipFile(SRC_JAR, "r") as zin:
        dex_in.write_bytes(zin.read("classes.dex"))

    run(JDK / "java.exe", "-jar", BAKSMALI, "d", "--api", "30", "-o", smali_dir, dex_in)

    qti_p = smali_dir / "com/qualcomm/qti/internal/telephony/QtiRilInterface.smali"
    txt = qti_p.read_text(encoding="utf8")

    old_block = """    const/16 v2, 0x76

    invoke-virtual {v1, v2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    .line 1308
    invoke-virtual {v1, p1}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    .line 1309
    invoke-virtual {v1, p2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    .line 1310
    iget-object v2, p0, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;->mQcRilHook:Lcom/qualcomm/qcrilhook/QcRilHook;

    new-instance v3, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;

    const/4 v4, 0x0

    invoke-direct {v3, p0, v4}, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;-><init>(Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;Landroid/os/Message;)V

    const/4 v4, 0x0

    const v5, 0x81f4e

    invoke-virtual {v2, v5, v0, v3, v4}, Lcom/qualcomm/qcrilhook/QcRilHook;->sendQcRilHookMsgAsync(I[BLcom/qualcomm/qcrilhook/OemHookCallback;I)V"""

    assert txt.count(old_block) == 1, "qcRilSetNrCaEnable anchor not found uniquely"

    # Send Xiaomi QCRILHOOK_FEATURE_CTL_CMN (0x802b0) for feature 7 (NR-CA) and feature 20 (5G-A) to phoneId (p2)
    new_block = """    # Xiaomi feature 7 (NR-CA) via QCRILHOOK_FEATURE_CTL_CMN (0x802b0)
    const/4 v2, 0x7

    invoke-virtual {v1, v2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    invoke-virtual {v1, p1}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    invoke-virtual {v1, p2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    iget-object v2, p0, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;->mQcRilHook:Lcom/qualcomm/qcrilhook/QcRilHook;

    new-instance v3, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;

    const/4 v4, 0x0

    invoke-direct {v3, p0, v4}, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;-><init>(Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;Landroid/os/Message;)V

    const v5, 0x802b0

    invoke-virtual {v2, v5, v0, v3, p2}, Lcom/qualcomm/qcrilhook/QcRilHook;->sendQcRilHookMsgAsync(I[BLcom/qualcomm/qcrilhook/OemHookCallback;I)V

    # Xiaomi feature 20 (5G-A) via QCRILHOOK_FEATURE_CTL_CMN (0x802b0)
    const/16 v0, 0xc

    new-array v0, v0, [B

    invoke-static {v0}, Lcom/qualcomm/qcrilhook/QcRilHook;->createBufferWithNativeByteOrder([B)Ljava/nio/ByteBuffer;

    move-result-object v1

    const/16 v2, 0x14

    invoke-virtual {v1, v2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    invoke-virtual {v1, p1}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    invoke-virtual {v1, p2}, Ljava/nio/ByteBuffer;->putInt(I)Ljava/nio/ByteBuffer;

    iget-object v2, p0, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;->mQcRilHook:Lcom/qualcomm/qcrilhook/QcRilHook;

    new-instance v3, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;

    invoke-direct {v3, p0, v4}, Lcom/qualcomm/qti/internal/telephony/QtiRilInterface$8;-><init>(Lcom/qualcomm/qti/internal/telephony/QtiRilInterface;Landroid/os/Message;)V

    invoke-virtual {v2, v5, v0, v3, p2}, Lcom/qualcomm/qcrilhook/QcRilHook;->sendQcRilHookMsgAsync(I[BLcom/qualcomm/qcrilhook/OemHookCallback;I)V"""

    txt = txt.replace(old_block, new_block, 1)
    qti_p.write_text(txt, encoding="utf8")

    dex_out = WORK / "classes_new.dex"
    run(JDK / "java.exe", "-Xmx1g", "-cp", SMALI_CP, "org.jf.smali.Main", "a", "-a", "30", smali_dir, "-o", dex_out)

    dex_bytes = dex_out.read_bytes()
    with zipfile.ZipFile(SRC_JAR, "r") as zin, zipfile.ZipFile(OUT_JAR, "w") as zout:
        for info in zin.infolist():
            data = dex_bytes if info.filename == "classes.dex" else zin.read(info.filename)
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
