"""Deploy native 5G-A 2.3 patched JARs to D:\DNA\DNA_flyme\decomp,
remove stale .fsv_meta and precompiled boot/oat caches, and sync system_fs_config & system_file_contexts.
"""
from pathlib import Path
import hashlib, re, shutil

DNA = Path(r"D:\DNA\DNA_flyme\decomp")
ROOT = Path(r"E:\k70p\nr_native")
OUT = ROOT / "out"
BK = ROOT / "backup"

JARS = [
    "system/system/framework/framework.jar",
    "system/system/framework/telephony-common.jar",
    "system/system/framework/meizu-telephony-common.jar",
]

REMOVE_FILES = [
    "system/system/framework/framework.jar.fsv_meta",
    "system/system/framework/boot-framework.vdex",
    "system/system/framework/boot-framework.vdex.fsv_meta",
    "system/system/framework/arm64/boot-framework.art",
    "system/system/framework/arm64/boot-framework.art.fsv_meta",
    "system/system/framework/arm64/boot-framework.oat",
    "system/system/framework/arm64/boot-framework.oat.fsv_meta",
    "system/system/framework/arm64/boot-framework.vdex",
    "system/system/framework/arm64/boot-framework.vdex.fsv_meta",
    "system/system/framework/telephony-common.jar.fsv_meta",
    "system/system/framework/boot-telephony-common.vdex",
    "system/system/framework/boot-telephony-common.vdex.fsv_meta",
    "system/system/framework/arm64/boot-telephony-common.art",
    "system/system/framework/arm64/boot-telephony-common.art.fsv_meta",
    "system/system/framework/arm64/boot-telephony-common.oat",
    "system/system/framework/arm64/boot-telephony-common.oat.fsv_meta",
    "system/system/framework/arm64/boot-telephony-common.vdex",
    "system/system/framework/arm64/boot-telephony-common.vdex.fsv_meta",
    "system/system/framework/meizu-telephony-common.jar.fsv_meta",
    "system/system/framework/oat/arm64/meizu-telephony-common.odex",
    "system/system/framework/oat/arm64/meizu-telephony-common.odex.fsv_meta",
    "system/system/framework/oat/arm64/meizu-telephony-common.vdex",
    "system/system/framework/oat/arm64/meizu-telephony-common.vdex.fsv_meta",
]

def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def fc_key(rel: str) -> str:
    # system/system/framework/foo.bar -> /system/system/framework/foo\.bar
    return ("/" + rel).replace(".", r"\.")

def main():
    # Ensure backups exist before touching DNA
    for rel in JARS + REMOVE_FILES + ["config/system_fs_config", "config/system_file_contexts"]:
        assert (BK / rel).exists(), f"Missing backup: {rel}"

    # 1. Copy patched JARs
    for rel in JARS:
        src = OUT / Path(rel).name
        dst = DNA / rel
        shutil.copy2(src, dst)
        assert sha256(src) == sha256(dst)
        print(f"DEPLOYED {rel} ({dst.stat().st_size} B) sha256={sha256(dst)}")

    # 2. Remove stale fsv_meta & caches
    removed_fs = 0
    for rel in REMOVE_FILES:
        p = DNA / rel
        if p.exists():
            p.unlink()
            removed_fs += 1
    print(f"Removed {removed_fs}/{len(REMOVE_FILES)} stale cache/fsv_meta files from DNA.")

    # 3. Sync config/system_fs_config (preserve exact line endings)
    fs_cfg = DNA / "config/system_fs_config"
    raw = (BK / "config/system_fs_config").read_bytes()
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    remove_set = set(REMOVE_FILES)
    lines = raw.splitlines()
    new_lines = []
    dropped_fs = []
    for ln in lines:
        key = ln.decode("utf8").split(" ", 1)[0]
        if key in remove_set:
            dropped_fs.append(key)
            continue
        new_lines.append(ln)
    assert set(dropped_fs) == remove_set, f"fs_config mismatch: missing={remove_set - set(dropped_fs)}"
    fs_cfg.write_bytes(eol.join(new_lines) + (eol if raw.endswith(eol) else b""))
    print(f"system_fs_config: {len(lines)} -> {len(new_lines)} lines (-{len(dropped_fs)}) sha256={sha256(fs_cfg)}")

    # 4. Sync config/system_file_contexts (preserve exact line endings)
    fc_cfg = DNA / "config/system_file_contexts"
    raw_fc = (BK / "config/system_file_contexts").read_bytes()
    eol_fc = b"\r\n" if b"\r\n" in raw_fc else b"\n"
    fc_remove = {fc_key(r) for r in REMOVE_FILES}
    fc_lines = raw_fc.splitlines()
    new_fc = []
    dropped_fc = []
    for ln in fc_lines:
        key = ln.decode("utf8").split(" ", 1)[0]
        if key in fc_remove:
            dropped_fc.append(key)
            continue
        new_fc.append(ln)
    assert set(dropped_fc) == fc_remove, f"file_contexts mismatch: missing={fc_remove - set(dropped_fc)}"
    fc_cfg.write_bytes(eol_fc.join(new_fc) + (eol_fc if raw_fc.endswith(eol_fc) else b""))
    print(f"system_file_contexts: {len(fc_lines)} -> {len(new_fc)} lines (-{len(dropped_fc)}) sha256={sha256(fc_cfg)}")

if __name__ == "__main__":
    main()
