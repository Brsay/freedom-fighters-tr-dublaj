import os, json, struct, subprocess, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = Path(os.environ.get("FF_WORK", ROOT / "work"))
DATA = ROOT / "data"
DEFAULT_GAME = Path("C:/Program Files (x86)/Steam/steamapps/common/Freedom_Fighters")
GAME = Path(os.environ.get("FF_GAME_DIR", r"C:/Program Files (x86)/Steam/steamapps/common/Freedom_Fighters"))
STREAMS = GAME / "streams.wav"
CUTSCENE_DIR = GAME / "Scenes" / "Cutscenes"
API_BASE = "https://api.elevenlabs.io"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def save_json(path, obj, indent=1):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=indent), encoding="utf8")


def api_key():
    k = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not k:
        f = ROOT / "eleven_key.txt"
        if f.exists():
            k = f.read_text(encoding="utf8").strip()
    if not k:
        raise SystemExit("ELEVENLABS_API_KEY ortam değişkenini tanımlayın (veya eleven_key.txt dosyasına anahtarı yazın).")
    return k


def check_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg bulunamadı. ffmpeg'i kurup PATH'e ekleyin.")


def wavhdr(size, n):
    """IMA ADPCM (22050 Hz, mono, blok 512) icin WAV basligi - oyunun streams.wav bicimiyle ayni."""
    return struct.pack(
        "<4sI4s4sIHHIIHHHH4sII4sI",
        b"RIFF", 52 + size, b"WAVE", b"fmt ", 20, 17, 1, 22050, 11101, 512, 4, 2, 1017,
        b"fact", 4, n, b"data", size,
    )


def ima_payload_size(frames):
    return ((int(frames) + 1016) // 1017) * 512


def decode_ima(stream_path, offset, frames, tmp):
    """streams.wav icindeki IMA blogunu ffmpeg ile cozup float32 mono dizi dondurur."""
    import numpy as np
    size = ima_payload_size(frames)
    with open(stream_path, "rb") as f:
        f.seek(offset)
        payload = f.read(size)
    Path(tmp).write_bytes(wavhdr(size, frames) + payload)
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(tmp), "-f", "f32le", "-ac", "1", "-ar", "22050", "pipe:1"]
    )
    return np.frombuffer(raw, "<f4")


def whd_files():
    out = []
    for ext in ("*.WHD", "*.whd"):
        out += list(CUTSCENE_DIR.rglob(ext))
    return sorted(set(out))
