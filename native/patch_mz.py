"""Build patched meizu-telephony-common.jar with native ManetNrNative (no Xposed/LSPosed).
- Compiles ManetNrNative.java against minimal Android telephony stubs -> d8 -> baksmali
- Injects ManetNrNative*.smali into smali_mz
- Patches MzServiceStateTracker.smali (updateNrCaState, updateNrStateAndNotify)
- Patches MzGsmCdmaPhone.smali (notifyServiceStateChanged + overrides notifyDisplayInfoChanged, notifyPhysicalChannelConfig)
- Reassembles with smali 2.5.2 and packs ZIP_STORED 4-byte-aligned meizu-telephony-common.jar
"""
from pathlib import Path
import hashlib, shutil, struct, subprocess, zipfile

ROOT = Path(r"E:\k70p\nr_native")
WORK = ROOT / "work"
SRC_JAR = ROOT / "backup/system/system/framework/meizu-telephony-common.jar"
OUT_JAR = ROOT / "out/meizu-telephony-common.jar"
OUT_JAR.parent.mkdir(parents=True, exist_ok=True)

JDK = Path(r"C:\Program Files\Java\jdk-21.0.12.1\bin")
BT = Path.home() / r"dsh\_fp_capture\tools\android-14"
BAKSMALI = Path(r"E:\k70p\dna_bake\baksmali.jar")
SMALI_CP = r"E:\k70p\native_port\*;E:\k70p\dna_bake\baksmali.jar"

STUBS = {
    "android/content/ContentResolver": "package android.content; public class ContentResolver {}",
    "android/content/Context": "package android.content; public class Context { public native ContentResolver getContentResolver(); }",
    "android/os/Handler": "package android.os; public class Handler { public native boolean post(Runnable r); }",
    "android/provider/Settings": "package android.provider; public class Settings { public static class Global { public static native int getInt(android.content.ContentResolver r, String k, int d); } }",
    "android/telephony/Rlog": "package android.telephony; public class Rlog { public static native int w(String t, String m); }",
    "android/telephony/CellIdentity": "package android.telephony; public class CellIdentity {}",
    "android/telephony/CellIdentityNr": "package android.telephony; public class CellIdentityNr extends CellIdentity { public native int[] getBands(); public native int getNrarfcn(); public native int getPci(); }",
    "android/telephony/NetworkRegistrationInfo": "package android.telephony; public class NetworkRegistrationInfo { public native int getDomain(); public native int getTransportType(); public native boolean isRegistered(); public native int getAccessNetworkTechnology(); public native boolean isUsingCarrierAggregation(); public native CellIdentity getCellIdentity(); }",
    "android/telephony/ServiceState": "package android.telephony; public class ServiceState { public native NetworkRegistrationInfo getNetworkRegistrationInfo(int d, int t); public native int getNrState(); public native void setNrCaState(boolean a); }",
    "android/telephony/TelephonyDisplayInfo": "package android.telephony; public class TelephonyDisplayInfo { public TelephonyDisplayInfo(int n, int o, boolean r, boolean ntn, boolean scd) {} public native int getNetworkType(); public native int getOverrideNetworkType(); public native boolean isRoaming(); public native boolean isNtn(); public native boolean isSatelliteConstrainedData(); }",
    "android/telephony/PhysicalChannelConfig": """package android.telephony; public class PhysicalChannelConfig {
        public native int getNetworkType(); public native int getConnectionStatus();
        public native int getBand(); public native int getDownlinkChannelNumber();
        public native int getPhysicalCellId(); public native int[] getContextIds();
        public static class Builder {
            public Builder(PhysicalChannelConfig p) {}
            public native Builder setNetworkType(int t);
            public native Builder setBand(int b);
            public native Builder setDownlinkChannelNumber(int ch);
            public native Builder setPhysicalCellId(int pci);
            public native PhysicalChannelConfig build();
        }
    }""",
    "com/android/internal/telephony/DisplayInfoController": "package com.android.internal.telephony; public class DisplayInfoController { public native android.telephony.TelephonyDisplayInfo getTelephonyDisplayInfo(); }",
    "com/android/internal/telephony/ServiceStateTracker": "package com.android.internal.telephony; public class ServiceStateTracker { public native int getPhoneId(); }",
    "com/android/internal/telephony/Phone": "package com.android.internal.telephony; public class Phone { public native int getPhoneId(); public native android.content.Context getContext(); public native ServiceStateTracker getServiceStateTracker(); public native android.telephony.ServiceState getServiceState(); public native DisplayInfoController getDisplayInfoController(); public native void notifyDisplayInfoChanged(android.telephony.TelephonyDisplayInfo i); public native void notifyPhysicalChannelConfig(java.util.List<android.telephony.PhysicalChannelConfig> l); }",
    "com/android/internal/telephony/GsmCdmaPhone": "package com.android.internal.telephony; public class GsmCdmaPhone extends Phone { public native void notifyServiceStateChanged(android.telephony.ServiceState ss); }",
    "com/qti/extphone/NrIconType": "package com.qti.extphone; public class NrIconType { public native int get(); }",
}

def run(*cmd):
    subprocess.run([str(x) for x in cmd], check=True)

def main():
    stubs_dir = WORK / "mz_stubs"
    api_dir = WORK / "mz_api"
    cls_dir = WORK / "mz_classes"
    dex_dir = WORK / "mz_helper_dex"
    helper_smali = WORK / "mz_helper_smali"
    patched_smali = WORK / "smali_mz_patched"

    for d in (stubs_dir, api_dir, cls_dir, dex_dir, helper_smali, patched_smali):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)

    stub_files = []
    for rel, code in STUBS.items():
        f = stubs_dir / (rel + ".java")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(code, encoding="utf8")
        stub_files.append(f)

    run(JDK / "javac.exe", "--release", "8", "-Xlint:-options", "-d", api_dir, *stub_files)
    run(JDK / "javac.exe", "--release", "8", "-g:none", "-Xlint:-options", "-cp", api_dir, "-d", cls_dir, ROOT / "ManetNrNative.java")
    run(JDK / "java.exe", "-cp", BT / "lib/d8.jar", "com.android.tools.r8.D8",
        "--min-api", "34", "--classpath", api_dir, "--output", dex_dir,
        *cls_dir.rglob("*.class"))
    run(JDK / "java.exe", "-jar", BAKSMALI, "d", "--api", "30", "-o", helper_smali, dex_dir / "classes.dex")

    # Copy clean smali_mz -> smali_mz_patched
    shutil.copytree(WORK / "smali_mz", patched_smali, dirs_exist_ok=True)
    # Copy helper smali files into smali_mz_patched
    for sf in helper_smali.rglob("*.smali"):
        rel = sf.relative_to(helper_smali)
        dst = patched_smali / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(sf, dst)

    # 1) Patch MzServiceStateTracker.smali
    sst_p = patched_smali / "com/meizu/internal/telephony/MzServiceStateTracker.smali"
    sst = sst_p.read_text(encoding="utf8")

    # 1a) updateNrCaState(ServiceState): override mIsNrCA & setNrCaState with ManetNrNative.applyNrCaState
    anchor_ca = (
        "    iget-boolean v0, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mIsNrCA:Z\n\n"
        "    invoke-virtual {p1, v0}, Landroid/telephony/ServiceState;->setNrCaState(Z)V\n\n"
        "    .line 1719\n"
        "    return-void"
    )
    assert sst.count(anchor_ca) == 1, "anchor_ca not unique"
    repl_ca = (
        "    invoke-virtual {p0}, Lcom/meizu/internal/telephony/MzServiceStateTracker;->getPhoneId()I\n\n"
        "    move-result v0\n\n"
        "    iget-object v1, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mPhone:Lcom/android/internal/telephony/GsmCdmaPhone;\n\n"
        "    iget-object v2, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mNrIconType:Lcom/qti/extphone/NrIconType;\n\n"
        "    invoke-static {v0, v1, p1, v2}, Lcom/meizu/internal/telephony/ManetNrNative;->applyNrCaState(ILcom/android/internal/telephony/Phone;Landroid/telephony/ServiceState;Lcom/qti/extphone/NrIconType;)Z\n\n"
        "    move-result v0\n\n"
        "    iput-boolean v0, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mIsNrCA:Z\n\n"
        "    .line 1719\n"
        "    return-void"
    )
    sst = sst.replace(anchor_ca, repl_ca, 1)

    # 1b) updateNrStateAndNotify(): sync mSS NrCaState before notifyServiceStateChanged, then trigger onNrIconChanged
    anchor_notify = (
        "    iget-object v2, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mPhone:Lcom/android/internal/telephony/GsmCdmaPhone;\n\n"
        "    iget-object v4, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mSS:Landroid/telephony/ServiceState;\n\n"
        "    invoke-virtual {v2, v4}, Lcom/android/internal/telephony/GsmCdmaPhone;->notifyServiceStateChanged(Landroid/telephony/ServiceState;)V\n\n"
        "    .line 1276\n"
        "    return-void"
    )
    assert sst.count(anchor_notify) == 1, "anchor_notify not unique"
    repl_notify = (
        "    invoke-virtual {p0}, Lcom/meizu/internal/telephony/MzServiceStateTracker;->getPhoneId()I\n\n"
        "    move-result v0\n\n"
        "    iget-object v1, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mPhone:Lcom/android/internal/telephony/GsmCdmaPhone;\n\n"
        "    iget-object v2, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mSS:Landroid/telephony/ServiceState;\n\n"
        "    iget-object v4, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mNrIconType:Lcom/qti/extphone/NrIconType;\n\n"
        "    invoke-static {v0, v1, v2, v4}, Lcom/meizu/internal/telephony/ManetNrNative;->applyNrCaState(ILcom/android/internal/telephony/Phone;Landroid/telephony/ServiceState;Lcom/qti/extphone/NrIconType;)Z\n\n"
        "    move-result v2\n\n"
        "    iput-boolean v2, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mIsNrCA:Z\n\n"
        "    iget-object v2, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mPhone:Lcom/android/internal/telephony/GsmCdmaPhone;\n\n"
        "    iget-object v4, p0, Lcom/meizu/internal/telephony/MzServiceStateTracker;->mSS:Landroid/telephony/ServiceState;\n\n"
        "    invoke-virtual {v2, v4}, Lcom/android/internal/telephony/GsmCdmaPhone;->notifyServiceStateChanged(Landroid/telephony/ServiceState;)V\n\n"
        "    invoke-static {p0, v2}, Lcom/meizu/internal/telephony/ManetNrNative;->onNrIconChanged(Lcom/android/internal/telephony/ServiceStateTracker;Lcom/android/internal/telephony/Phone;)V\n\n"
        "    .line 1276\n"
        "    return-void"
    )
    sst = sst.replace(anchor_notify, repl_notify, 1)
    sst_p.write_text(sst, encoding="utf8")

    # 2) Patch MzGsmCdmaPhone.smali
    ph_p = patched_smali / "com/meizu/internal/telephony/MzGsmCdmaPhone.smali"
    ph = ph_p.read_text(encoding="utf8")

    # 2a) After super.notifyServiceStateChangedP(p1), refresh physical channel configs if needed
    anchor_ss = "    invoke-super {p0, p1}, Lcom/qualcomm/qti/internal/telephony/QtiGsmCdmaPhone;->notifyServiceStateChangedP(Landroid/telephony/ServiceState;)V"
    assert ph.count(anchor_ss) == 1, "anchor_ss not unique"
    repl_ss = (
        anchor_ss + "\n\n"
        "    invoke-static {p0, p1}, Lcom/meizu/internal/telephony/ManetNrNative;->refreshChannels(Lcom/android/internal/telephony/Phone;Landroid/telephony/ServiceState;)V"
    )
    ph = ph.replace(anchor_ss, repl_ss, 1)

    # 2b) At end of mzSetNrCaEnable(), immediately sync Flyme 5GA & Android NR_ADVANCED display state
    anchor_toggle = (
        "    iget v2, p0, Lcom/meizu/internal/telephony/MzGsmCdmaPhone;->mPhoneId:I\n\n"
        "    invoke-static {v1, v2}, Landroid/telephony/MzTelephonyManager;->setNrCaEnable(ZI)V"
    )
    assert ph.count(anchor_toggle) == 1, "anchor_toggle not unique"
    repl_toggle = (
        anchor_toggle + "\n\n"
        "    invoke-static {p0}, Lcom/meizu/internal/telephony/ManetNrNative;->onNrCaToggleChanged(Lcom/android/internal/telephony/Phone;)V"
    )
    ph = ph.replace(anchor_toggle, repl_toggle, 1)

    # 2b) Append notifyDisplayInfoChanged and notifyPhysicalChannelConfig overrides
    extra_methods = """

.method public notifyDisplayInfoChanged(Landroid/telephony/TelephonyDisplayInfo;)V
    .registers 3
    .param p1, "info"    # Landroid/telephony/TelephonyDisplayInfo;

    invoke-static {p0, p1}, Lcom/meizu/internal/telephony/ManetNrNative;->fixDisplayInfo(Lcom/android/internal/telephony/Phone;Landroid/telephony/TelephonyDisplayInfo;)Landroid/telephony/TelephonyDisplayInfo;

    move-result-object p1

    invoke-super {p0, p1}, Lcom/qualcomm/qti/internal/telephony/QtiGsmCdmaPhone;->notifyDisplayInfoChanged(Landroid/telephony/TelephonyDisplayInfo;)V

    return-void
.end method

.method public notifyPhysicalChannelConfig(Ljava/util/List;)V
    .registers 3
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "(",
            "Ljava/util/List<",
            "Landroid/telephony/PhysicalChannelConfig;",
            ">;)V"
        }
    .end annotation

    invoke-static {p0, p1}, Lcom/meizu/internal/telephony/ManetNrNative;->enrichChannels(Lcom/android/internal/telephony/Phone;Ljava/util/List;)Ljava/util/List;

    move-result-object p1

    invoke-super {p0, p1}, Lcom/qualcomm/qti/internal/telephony/QtiGsmCdmaPhone;->notifyPhysicalChannelConfig(Ljava/util/List;)V

    return-void
.end method
"""
    ph = ph.rstrip() + extra_methods
    ph_p.write_text(ph, encoding="utf8")

    # Assemble new classes.dex
    new_dex = WORK / "mz_classes_new.dex"
    if new_dex.exists():
        new_dex.unlink()
    run(JDK / "java.exe", "-Xmx1g", "-cp", SMALI_CP, "org.jf.smali.Main", "a", "-a", "30", patched_smali, "-o", new_dex)

    # Pack into meizu-telephony-common.jar (ZIP_STORED, 4-byte aligned)
    dex_bytes = new_dex.read_bytes()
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
