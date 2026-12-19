"""Tum diyalog satirlarini ElevenLabs v4 ile uretir ve oyunun kare sayisina oturtur.

Kullanim:  python scripts/synth_dialogue.py
Girdi:     data/dialogue.json, work/refs/<rol>.wav
Cikti:     work/mp3/<uid>.mp3, work/clone/<uid>.wav  (22050 Hz mono, hedef kare sayisinda)
Not:       Yarıda kesilirse tekrar calistirinca kaldigi yerden devam eder.
"""
import time, subprocess, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import soundfile as sf
from common import WORK, DATA, load_json, check_ffmpeg
import eleven

CLONE = WORK / "clone"
MP3 = WORK / "mp3"
TMP = WORK / "tmp"


def fit_line(uid, mp3, frames):
    tmp = TMP / (uid + "_24.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "24000", "-c:a", "pcm_s24le", str(tmp)], check=True)
    y, _ = sf.read(str(tmp), dtype="float32")
    if len(y) < 200:
        raise RuntimeError("ses cok kisa")
    a = np.abs(y)
    idx = np.where(a > a.max() * 0.03)[0]
    if len(idx) < 50:
        raise RuntimeError("ses sessiz")
    y = y[max(0, idx[0] - 240): idx[-1] + 480]
    slot = frames / 22050.0
    sp = max(1.0, (len(y) / 24000.0) / max(0.1, slot - 0.02))
    raw = TMP / (uid + "_raw.wav")
    sf.write(str(raw), y, 24000, subtype="PCM_24")
    x = np.frombuffer(subprocess.check_output(
        ["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af", f"atempo={min(sp, 3.0)},aresample=22050", "-f", "f32le", "pipe:1"]), "<f4")
    if len(x) > frames:
        x = x[:frames]
    out = np.pad(x * (0.88 / max(1e-6, float(np.abs(x).max()))), (0, frames - len(x)))
    sf.write(str(CLONE / (uid + ".wav")), out, 22050, subtype="PCM_16")
    tmp.unlink(missing_ok=True)
    raw.unlink(missing_ok=True)
    return sp


def main():
    check_ffmpeg()
    CLONE.mkdir(parents=True, exist_ok=True); MP3.mkdir(parents=True, exist_ok=True); TMP.mkdir(parents=True, exist_ok=True)
    rows = load_json(DATA / "dialogue.json")
    # en cok metni olan rolden basla (once hikaye/ana karakterler)
    totals = {}
    for r in rows:
        totals[r["role"]] = totals.get(r["role"], 0) + len(r["text"])
    roles = sorted(totals, key=lambda k: -totals[k])
    t0 = time.time(); done = 0
    for role in roles:
        todo = [r for r in rows if r["role"] == role and not (CLONE / (r["uid"] + ".wav")).exists()]
        if not todo:
            continue
        ref = WORK / "refs" / (role + ".wav")
        if not ref.exists():
            print("referans yok, atlandi:", role); continue
        vid = eleven.make_clone(role, ref)
        print(f"== {role}: {len(todo)} satir", flush=True)
        try:
            def work(r):
                mp3 = MP3 / (r["uid"] + ".mp3")
                if not mp3.exists():
                    b = eleven.tts(r["text"].replace("|", " ").strip(), vid)
                    part = MP3 / (r["uid"] + ".part")
                    part.write_bytes(b); part.replace(mp3)
                return fit_line(r["uid"], mp3, int(r["frames"]))
            for i in range(0, len(todo), 3):
                batch = todo[i:i + 3]
                with ThreadPoolExecutor(max_workers=3) as ex:
                    futs = {ex.submit(work, r): r for r in batch}
                    for fu in futs:
                        try:
                            fu.result(); done += 1
                        except Exception:
                            traceback.print_exc()
                            print("HATA:", futs[fu]["uid"], flush=True)
                if done % 30 < 3:
                    print(f"  ilerleme {done} satir, {round(time.time()-t0)} sn", flush=True)
        finally:
            eleven.delete_voice(vid)   # slotu bosalt (sonraki rol icin)
    print("bitti:", done, "satir,", round(time.time() - t0), "sn")


if __name__ == "__main__":
    main()
