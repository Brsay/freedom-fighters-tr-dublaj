"""Uretilen sesleri oyuna yazar (streams.wav + ara sahne WHD basliklari). Yedek alir, geri alabilir.

Kullanim:
    python scripts/install.py              # kur
    python scripts/install.py --rollback   # orijinal seslere don
    python scripts/install.py --no-cutscenes
Once oyunu kapatin.
"""
import hashlib, shutil, struct, sys
from pathlib import Path
from common import GAME, STREAMS, CUTSCENE_DIR, WORK, DATA, load_json, save_json, whd_files, ima_payload_size

def backup_paths():
    return WORK / "backup" / "streams_orig.wav", WORK / "backup" / "whd"

def ensure_backup():
    bs, bw = backup_paths()
    bs.parent.mkdir(parents=True, exist_ok=True)
    if not bs.exists():
        shutil.copyfile(STREAMS, bs)
        print("yedek:", bs)
    if not bw.exists():
        bw.mkdir(parents=True, exist_ok=True)
        for f in whd_files():
            dst = bw / f.relative_to(CUTSCENE_DIR)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dst)
        print("WHD yedegi alindi")

def rollback():
    bs, bw = backup_paths()
    if not bs.exists():
        raise SystemExit("yedek bulunamadi: " + str(bs))
    shutil.copyfile(bs, STREAMS)
    n = 0
    for f in bw.rglob("*.WHD"):
        dst = CUTSCENE_DIR / f.relative_to(bw)
        if dst.exists():
            shutil.copyfile(f, dst); n += 1
    print("geri yuklendi: streams.wav +", n, "WHD")

def patch_whds(real_sizes):
    changed = 0
    for whd in whd_files():
        b = bytearray(whd.read_bytes()); hit = False
        for i in range(0, len(b) - 48, 4):
            v = struct.unpack_from("<12I", b, i)
            if v[0] == 6 and v[2] == 0x80001000 and v[8] in real_sizes:
                nl = real_sizes[v[8]]
                if v[6] != nl:
                    struct.pack_into("<I", b, i + 24, nl); hit = True; changed += 1
        if hit:
            whd.write_bytes(b)
    return changed

def install(use_cuts=True):
    ensure_backup()
    bs, _ = backup_paths()
    orig = bs.read_bytes()
    data = bytearray(orig)
    spans = []
    # 1) diyaloglar (IMA)
    man = WORK / "ima" / "manifest.json"
    if not man.exists():
        raise SystemExit("work/ima/manifest.json yok; once pack_ima.py calistirin")
    for r in load_json(man):
        raw = (WORK / "ima" / (r["uid"] + ".ima.wav")).read_bytes()
        i = 12; d = None
        while i + 8 <= len(raw):
            cid = raw[i:i + 4]; sz = int.from_bytes(raw[i + 4:i + 8], "little")
            if cid == b"data":
                d = raw[i + 8:i + 8 + sz]; break
            i += 8 + sz + (sz & 1)
        if d is None or len(d) != r["payload"] or hashlib.sha256(d).hexdigest() != r["sha"]:
            raise SystemExit("IMA dogrulama hatasi: " + r["uid"])
        a = r["offset"]; b = a + r["payload"]
        spans.append((a, b, "ima:" + r["id"])); data[a:b] = d
    # 2) ara sahneler (Ogg Vorbis)
    cuts_dir = WORK / "cutogg"
    real_sizes = {}
    cut_manifest = (cuts_dir / "manifest.json")
    if use_cuts and cut_manifest.exists():
        for sc in load_json(DATA / "cutscenes.json"):
            ogg = cuts_dir / (sc["name"] + ".ogg")
            if not ogg.exists():
                continue
            d = ogg.read_bytes()
            if len(d) > sc["size"]:
                raise SystemExit(f"{sc['name']} Ogg orijinal alani asiyor")
            a = sc["offset"]; b = a + sc["size"]
            spans.append((a, b, "cut:" + sc["name"]))
            data[a:b] = d + b"\x00" * (sc["size"] - len(d))
            real_sizes[a] = len(d)
    # 3) kontroller
    spans.sort()
    ov = [(x[2], y[2]) for x, y in zip(spans, spans[1:]) if y[0] < x[1]]
    if ov:
        raise SystemExit("aralik cakismasi: " + str(ov[:5]))
    chk = bytes(data); pos = 0; ok = True
    for a, b, _ in spans:
        if chk[pos:a] != orig[pos:a]:
            ok = False; break
        pos = b
    if chk[pos:] != orig[pos:]:
        ok = False
    out = WORK / "streams_tr.wav"
    out.write_bytes(data)
    shutil.copyfile(out, STREAMS)
    print("aralik", len(spans), "cakisma 0, aralik disi baytlar ayni:", ok)
    print("yazildi:", STREAMS, "sha256", hashlib.sha256(data).hexdigest())
    if real_sizes:
        n = patch_whds(real_sizes)
        print("WHD baslik alani guncellenen kopya:", n, "(", len(real_sizes), "sahne )")

def main():
    if "--rollback" in sys.argv:
        rollback(); return
    install(use_cuts="--no-cutscenes" not in sys.argv)

if __name__ == "__main__":
    main()
