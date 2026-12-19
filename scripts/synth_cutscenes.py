"""Ara sahne repliklerini (54 satir) ElevenLabs v4 ile uretir.

Kullanim:  python scripts/synth_cutscenes.py
Girdi:     data/cutscenes.json, work/refs/<rol>.wav
Cikti:     work/cutlines/<replik>.wav  (24000 Hz mono PCM24) - render_cutscenes.py bunlari mikser.
"""
import subprocess
from pathlib import Path
from common import WORK, DATA, load_json, check_ffmpeg
import eleven

OUT = WORK / "cutlines"

def main():
    check_ffmpeg()
    OUT.mkdir(parents=True, exist_ok=True)
    scenes = load_json(DATA / "cutscenes.json")
    lines = [ln for sc in scenes for ln in sc["lines"]]
    by_role = {}
    for ln in lines:
        by_role.setdefault(str(ln["role"]), []).append(ln)
    for role, items in sorted(by_role.items()):
        todo = [ln for ln in items if not (OUT / (ln["id"] + ".wav")).exists()]
        if not todo:
            continue
        ref = WORK / "refs" / (role + ".wav")
        if not ref.exists():
            print("referans yok:", role); continue
        vid = eleven.make_clone(role, ref)
        try:
            for ln in todo:
                b = eleven.tts(ln["tr"].replace("|", " ").strip(), vid)
                mp3 = OUT / (ln["id"] + ".mp3")
                mp3.write_bytes(b)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), "-ac", "1", "-ar", "24000",
                                "-c:a", "pcm_s24le", str(OUT / (ln["id"] + ".wav"))], check=True)
                mp3.unlink(missing_ok=True)
                print(" ", ln["id"], flush=True)
        finally:
            eleven.delete_voice(vid)
    print("bitti")

if __name__ == "__main__":
    main()
