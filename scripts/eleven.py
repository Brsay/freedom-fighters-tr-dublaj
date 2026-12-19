"""ElevenLabs API yardimcilari: ses klonlama (IVC) + metin->ses (v4)."""
import json, time, urllib.request, urllib.error, subprocess, uuid
from pathlib import Path
from common import API_BASE, WORK, api_key


def _req(method, path, data=None, headers=None, timeout=300):
    h = {"xi-api-key": api_key()}
    if headers:
        h.update(headers)
    r = urllib.request.Request(API_BASE + path, data=data, headers=h, method=method)
    return urllib.request.urlopen(r, timeout=timeout).read()


def list_voices():
    return json.loads(_req("GET", "/v1/voices"))["voices"]


def custom_voices():
    return [v for v in list_voices() if v["name"].startswith("FF_")]


def delete_voice(vid):
    try:
        _req("DELETE", "/v1/voices/" + vid)
    except Exception:
        pass


def _multipart(fields, files):
    boundary = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    for k, (fn, content, ctype) in files.items():
        out.append((f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\n"
                    f"Content-Type: {ctype}\r\n\r\n").encode() + content + b"\r\n")
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def _add(role, ref, remove_noise=False):
    content = Path(ref).read_bytes()
    body, ct = _multipart({"name": "FF_" + role, "remove_background_noise": str(remove_noise).lower()},
                          {"files": (Path(ref).name, content, "audio/wav")})
    try:
        return json.loads(_req("POST", "/v1/voices/add", body, {"Content-Type": ct}))["voice_id"]
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf8", "ignore")
        if "detected_blocked_voice" in detail or e.code == 403:
            return None
        if e.code == 429:
            time.sleep(8)
            return _add(role, ref, remove_noise)
        raise RuntimeError(f"ses eklenemedi ({role}): {e.code} {detail[:200]}")


def make_clone(role, ref):
    """FF_<role> klonunu olusturur (varsa mevcut olanı dondurur). Slot doluysa en eski FF_ sesini siler."""
    for v in custom_voices():
        if v["name"] == "FF_" + role:
            return v["voice_id"]
    for _ in range(3):
        cur = custom_voices()
        if len(cur) < 10:
            break
        delete_voice(cur[0]["voice_id"])
    vid = _add(role, ref)
    if vid:
        return vid
    # ElevenLabs bazen sesi "blocked voice" diye reddeder; %8 tizlestirilmis varyantla tekrar dene
    var_dir = WORK / "refs" / "_variants"
    var_dir.mkdir(parents=True, exist_ok=True)
    var = var_dir / (role + "_p8.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(ref), "-af", "asetrate=22050*1.08,aresample=22050", str(var)], check=True)
    vid = _add(role, var, remove_noise=True)
    if vid:
        return vid
    raise RuntimeError(f"klon olusturulamadi: {role} (blocked voice)")


def tts(text, voice_id, model="eleven_v4", language="tr"):
    body = json.dumps({
        "text": text,
        "model_id": model,
        "language_code": language,
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.85, "style": 0.0, "use_speaker_boost": True},
    }).encode()
    last = None
    for attempt in range(5):
        try:
            return _req("POST", f"/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128", body,
                        {"Content-Type": "application/json"})
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read()[:150]}"
            time.sleep(8 * (attempt + 1) if e.code == 429 else 2 * (attempt + 1))
        except Exception as e:
            last = str(e)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"TTS hatasi: {last}")
