"""Diyalog WAV'larini oyunun bekledigi IMA ADPCM bicimine (22050 Hz mono, blok 512) cevirir ve dogrular.

Kullanim:  python scripts/pack_ima.py
Girdi:     data/dialogue.json, work/clone/<uid>.wav
Cikti:     work/ima/<uid>.ima.wav, work/ima/manifest.json
"""
import hashlib, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from common import WORK, DATA, load_json, save_json, ima_payload_size, check_ffmpeg

OUT = WORK / "ima"

def data_chunk(b):
    i = 12
    while i + 8 <= len(b):
        cid = b[i:i + 4]; sz = int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"data":
            return i + 8, sz
        i += 8 + sz + (sz & 1)
    raise ValueError("data chunk yok")

def main():
    check_ffmpeg()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = load_json(DATA / "dialogue.json")
    log, bad = [], []
    for k, r in enumerate(rows):
        uid = r["uid"]; N = int(r["frames"])
        pcm = WORK / "clone" / (uid + ".wav"); ima = OUT / (uid + ".ima.wav")
        if not pcm.exists():
            bad.append(("kaynak yok", uid)); continue
        if not ima.exists():
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pcm), "-c:a", "adpcm_ima_wav", "-block_size", "512", str(ima)], check=True)
        b = ima.read_bytes(); off, sz = data_chunk(b); want = ima_payload_size(N)
        if sz != want:
            bad.append(("boyut", uid, sz, want)); continue
        y, _ = sf.read(str(ima), dtype="float32"); x0, _ = sf.read(str(pcm), dtype="float32")
        m = min(len(y), len(x0))
        c = float(np.corrcoef(y[:m], x0[:m])[0, 1]) if m > 100 else 0.0
        if c < 0.9 or float(np.abs(x0).max()) >= 0.995:
            bad.append(("cozme", uid, round(c, 3))); continue
        log.append(dict(uid=uid, id=r["id"], offset=int(r["offset"]), frames=N, payload=sz,
                        sha=hashlib.sha256(b[off:off + sz]).hexdigest(), corr=round(c, 3)))
        if k % 400 == 0:
            print(k, len(rows), uid, flush=True)
    save_json(OUT / "manifest.json", log)
    spans = sorted((x["offset"], x["offset"] + x["payload"], x["id"]) for x in log)
    overlaps = [(a[2], b[2]) for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
    print("paketlenen", len(log), "hatali", len(bad), bad[:5], "cakisma", len(overlaps), overlaps[:3],
          "min korelasyon", min((x["corr"] for x in log), default=None))

if __name__ == "__main__":
    main()
