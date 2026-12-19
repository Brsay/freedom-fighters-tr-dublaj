"""Ara sahne mikseri: demucs ile ayrilmis muzik/efekt tabanina Turkce replikleri yerlestirir,
Ogg Vorbis'e kodlar (boyut orijinali gecmeyecek sekilde kalite secer).

Kullanim:  python scripts/render_cutscenes.py
Girdi:     work/stems/htdemucs/<sahne>/no_vocals.wav + vocals.wav, work/cutlines/<replik>.wav
Cikti:     work/cutogg/<sahne>.ogg + work/cutogg/manifest.json
"""
import json, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from common import WORK, DATA, load_json, save_json, check_ffmpeg

OUT = WORK / "cutogg"
TMP = WORK / "tmp"

def load(p, sr=44100):
    return np.frombuffer(subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(p), "-ar", str(sr), "-ac", "2", "-f", "f32le", "pipe:1"]), "<f4").reshape(-1, 2)

def atempo(y, speed):
    if speed <= 1.02:
        return y
    p = TMP / "atempo.wav"
    sf.write(str(p), y, 24000, subtype="PCM_24")
    return np.frombuffer(subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(p), "-af", f"atempo={min(speed, 2.0)}", "-ar", "24000", "-ac", "1", "-f", "f32le", "pipe:1"]), "<f4")

def main():
    check_ffmpeg()
    OUT.mkdir(parents=True, exist_ok=True); TMP.mkdir(parents=True, exist_ok=True)
    scenes = load_json(DATA / "cutscenes.json")
    meta = {}
    for sc in scenes:
        name = sc["name"]
        stemdir = WORK / "stems" / "htdemucs" / name
        if not (stemdir / "no_vocals.wav").exists():
            print("demucs cikti yok, atlandi:", name); continue
        base = load(stemdir / "no_vocals.wav"); voc = load(stemdir / "vocals.wav")
        mix = base.copy(); pos = 0.0; report = []
        for ln in sc["lines"]:
            wav = WORK / "cutlines" / (ln["id"] + ".wav")
            if not wav.exists():
                report.append((ln["id"], "YOK")); continue
            y, _ = sf.read(str(wav), dtype="float32")
            if y.ndim > 1:
                y = y.mean(axis=1)
            span = ln.get("span") or [pos, pos + 3]
            s, e = span
            room = max(0.15, e - s)
            start = max(s, pos + 0.02)
            dur = len(y) / 24000.0
            sp = dur / max(0.05, room)
            if sp > 1.0:
                y = atempo(y, sp); dur = len(y) / 24000.0
            st = int(start * 44100)
            y2 = np.interp(np.linspace(0, len(y) - 1, int(dur * 44100)), np.arange(len(y)), y).astype("float32")
            y2 = np.stack([y2, y2], 1)
            seg = voc[int(s * 44100):int(e * 44100)]
            rms = float(np.sqrt((seg ** 2).mean())) if len(seg) else 0.1
            cur = float(np.sqrt((y2 ** 2).mean())) or 1.0
            y2 *= min(2.0, max(0.2, rms / cur)) * 0.9
            end = min(len(mix), st + len(y2))
            if end > st:
                mix[st:end] += y2[:end - st]
            pos = start + dur
            report.append((ln["id"], round(s, 2), round(e, 2), round(dur, 2)))
        pk = float(np.abs(mix).max())
        if pk > 0.98:
            mix *= 0.98 / pk
        mw = TMP / (name + "_mix.wav")
        sf.write(str(mw), mix, 44100, subtype="PCM_16")
        best = None
        for q in (6, 5, 4, 3, 2):
            ogg = OUT / f"{name}_q{q}.ogg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mw), "-c:a", "libvorbis", "-q:a", str(q), str(ogg)], check=True)
            if ogg.stat().st_size <= sc["size"]:
                best = (q, ogg); break
        if best is None:
            best = (2, OUT / f"{name}_q2.ogg")
        q, ogg = best
        final = OUT / (name + ".ogg")
        final.write_bytes(ogg.read_bytes())
        for f in OUT.glob(name + "_q*.ogg"):
            f.unlink()
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(final), "-f", "null", "-"], capture_output=True)
        meta[name] = dict(q=q, size=final.stat().st_size, orig_size=sc["size"], dec_ok=r.returncode == 0, lines=report)
        print(name, "q", q, "boyut", final.stat().st_size, "/", sc["size"], "cozuluyor", r.returncode == 0, flush=True)
    save_json(OUT / "manifest.json", meta)

if __name__ == "__main__":
    main()
