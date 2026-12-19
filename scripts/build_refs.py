"""Diyalog ve ara sahne seslerini orijinal streams.wav'dan kesip ElevenLabs klonu icin referans hazirlar.

Kullanim:  python scripts/build_refs.py
Cikti:     work/refs/<rol>.wav  (22050 Hz mono)
"""
import json, shutil, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from common import STREAMS, WORK, DATA, load_json, decode_ima, save_json, check_ffmpeg

CUT_ROLES = {"tatiana", "tatarin", "bulba", "reporter", "sovietofficer", "soviet"}


def trim(y, pre=80, post=160, th=0.02):
    a = np.abs(y)
    idx = np.where(a > a.max() * th)[0]
    if len(idx) < 100:
        return None
    return y[max(0, idx[0] - pre): idx[-1] + post]


def norm(y, gain=0.9):
    return gain * y / max(1e-6, float(np.abs(y).max()))


def refs_from_stream(dialogue, refs_dir):
    """Oyun ici diyalog rolleri: ayni rolden 12'ye kadar 2-9 sn'lik temiz replik."""
    by_role = {}
    for d in dialogue:
        by_role.setdefault(d["role"], []).append(d)
    done = []
    for role, rows in sorted(by_role.items()):
        if role in CUT_ROLES:
            continue
        clips = [r for r in rows if 2.0 * 22050 <= r["frames"] <= 9 * 22050]
        if len(clips) < 2:  # Chris gibi kisa komutlardan olusan roller
            clips = [r for r in rows if 0.4 * 22050 <= r["frames"] <= 9 * 22050]
        clips.sort(key=lambda r: -r["frames"])
        parts, total, seen = [], 0, set()
        tmp = WORK / "_ref_tmp.wav"
        for r in clips:
            if r["id"] in seen:
                continue
            seen.add(r["id"])
            if total > 60 * 22050 or len(parts) >= 24:
                break
            y = decode_ima(STREAMS, r["offset"], r["frames"], tmp)
            y = trim(y)
            if y is None or len(y) < 2000:
                continue
            y = norm(y)
            parts.append(y.astype("float32"))
            parts.append(np.zeros(2205, dtype="float32"))
            total += len(y)
        if not parts:
            print("  ATLANDI (referans yok):", role)
            continue
        out = refs_dir / (role + ".wav")
        sf.write(str(out), np.concatenate(parts), 22050, subtype="PCM_16")
        done.append(role)
        print("  %-18s %5.1f sn" % (role, total / 22050))
    tmp.unlink(missing_ok=True)
    return done


def refs_from_cutscene_vocals(cutscenes, refs_dir):
    """Sadece ara sahnelerde gecen roller: demucs vokallerinden replik araliklarini birlestirir.
    Once scripts/separate_cutscenes.py calistirilmis olmali (work/stems/htdemucs/<scene>/vocals.wav)."""
    done = []
    for role in sorted(CUT_ROLES):
        parts, total = [], 0
        for sc in cutscenes:
            voc = WORK / "stems" / "htdemucs" / sc["name"] / "vocals.wav"
            if not voc.exists():
                continue
            for ln in sc["lines"]:
                if str(ln["role"]) != role or not ln.get("span"):
                    continue
                a, b = ln["span"]
                raw = subprocess.check_output(
                    ["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(voc),
                     "-ac", "1", "-ar", "22050", "-f", "f32le", "pipe:1"]
                )
                y = np.frombuffer(raw, "<f4")
                y = trim(y, 120, 200) if len(y) > 2205 else None
                if y is None or len(y) < 1000:
                    continue
                if total + len(y) > 75 * 22050 and parts:
                    continue
                parts.append(norm(y))
                parts.append(np.zeros(1764, dtype="float32"))
                total += len(y)
        if not parts:
            print("  ATLANDI (demucs vokali yok):", role)
            continue
        sf.write(str(refs_dir / (role + ".wav")), np.concatenate(parts), 22050, subtype="PCM_16")
        done.append(role)
        print("  %-18s %5.1f sn" % (role, total / 22050))
    return done


def main():
    check_ffmpeg()
    if not STREAMS.exists():
        raise SystemExit(f"streams.wav bulunamadi: {STREAMS}  (FF_GAME_DIR ortam degiskenini ayarlayin)")
    refs_dir = WORK / "refs"
    refs_dir.mkdir(parents=True, exist_ok=True)
    dialogue = load_json(DATA / "dialogue.json")
    cutscenes = load_json(DATA / "cutscenes.json")
    print("Oyun ici diyalog referanslari:")
    done = refs_from_stream(dialogue, refs_dir)
    print("Ara sahne rolleri (demucs vokalleri):")
    done += refs_from_cutscene_vocals(cutscenes, refs_dir)
    print("Toplam referans:", len(done))


if __name__ == "__main__":
    main()
