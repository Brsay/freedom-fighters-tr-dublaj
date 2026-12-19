"""Ara sahne seslerini orijinal streams.wav'dan cikarir ve demucs ile vokal/muzik ayirir.

Kullanim:  python scripts/separate_cutscenes.py [--device cuda|cpu]
Cikti:     work/stems/htdemucs/<sahne>/vocals.wav ve no_vocals.wav
Gereken:   demucs (pip install demucs) - sadece ara sahneler icin
"""
import subprocess, sys
from common import STREAMS, WORK, DATA, load_json, check_ffmpeg

def main():
    check_ffmpeg()
    device = "cpu"
    if "--device" in sys.argv:
        device = sys.argv[sys.argv.index("--device") + 1]
    scenes = load_json(DATA / "cutscenes.json")
    src_dir = WORK / "cuts_orig"
    src_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for sc in scenes:
        stem = WORK / "stems" / "htdemucs" / sc["name"] / "vocals.wav"
        if stem.exists():
            print("hazir:", sc["name"]); continue
        wav = src_dir / (sc["name"] + ".wav")
        if not wav.exists():
            # orijinal Ogg parcasini streams.wav'dan al ve wav'a cevir
            ogg = src_dir / (sc["name"] + ".ogg")
            with open(STREAMS, "rb") as f:
                f.seek(sc["offset"]); ogg.write_bytes(f.read(sc["size"]))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(ogg), "-ar", "44100", "-ac", "2", str(wav)], check=True)
        subprocess.run(["demucs", "-n", "htdemucs", "-d", device, "--two-stems", "vocals", "-o", str(WORK / "stems"), str(wav)], check=True)
        done += 1
        print("ayrildi:", sc["name"], flush=True)
    print("bitti, yeni ayrilan:", done)

if __name__ == "__main__":
    main()
