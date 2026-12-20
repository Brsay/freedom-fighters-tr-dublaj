# Freedom Fighters Türkçe Dublaj

Freedom Fighters'ın (Steam, AppID 1347780) İngilizce seslendirmelerini, oyundaki orijinal seslendirmenlerin tınısını koruyarak Türkçeye çeviren bir araç seti. Oyun içi diyaloglar (2.913 replik) ve ara sahneler (9 sahne, 54 replik) ElevenLabs Eleven v4 ile yeniden seslendirilip oyunun `streams.wav` dosyasına yazılıyor.

## Ne yapıldı, ne düzeltildi

- **Oyun içi diyaloglar**: `streams.wav` içindeki 2.913 IMA ADPCM repliğinin ofset ve kare sayıları çıkarıldı. Her replik hedef kare sayısına oturtulup (gerekirse hafif hızlandırılıp) 512 baytlık IMA bloklarına paketlendi; repliklerin dışındaki baytlara dokunulmadı.
- **Ara sahneler**: 9 sahnenin Ogg Vorbis sesleri orijinal İngilizce vokallerden ayrılıp (demucs) Türkçe repliklerle mikslendi. Ogg'ları orijinal boyuta doldurunca (sona sıfır ekleyince) oyun/ffmpeg çözümlemede hata veriyordu; çözüm olarak Ogg'lar gerçek boyutunda bırakıldı ve Scene WHD başlıklarındaki boyut alanı güncellendi. Aynı başlık listesi 17 WHD dosyasında 153 kez tekrarlandığı için hepsi yamalandı.
- **Sesler**: 55 farklı rol için orijinal İngilizce kayıtlardan Instant Voice Clone üretildi. Starter plandaki 10 ses slotunu aşmamak için klonlar sırayla eklenip siliniyor.
- **Jones istisnası**: Jones'un sesi ElevenLabs'te 8 denemede de "blocked voice" diye reddedildi. `%8` tizleştirilmiş referans + `remove_background_noise=true` ile klon kabul edildi (betik bunu otomatik dener).
- **Metinler**: Türkçe uyarlamalar İngilizce repliklere göre yazıldı ve karakter ağzına/süreye sığdırıldı; `data/dialogue.json` ve `data/cutscenes.json` içinde.

## Hazır paket (en kolay yol)

Python, ffmpeg ya da API anahtarıyla uğraşmak istemeyenler için sesler önceden üretilmiş hâlde Releases'te duruyor:

**https://github.com/Brsay/freedom-fighters-tr-dublaj/releases/latest**

1. `freedom-fighters-tr-dublaj-v1.1.zip` dosyasını indirin, oyunu kapatın.
2. Arşivdeki her şeyi oyun klasörüne çıkarın (üzerine yazmayı onaylayın):
   `C:\Program Files (x86)\Steam\steamapps\common\Freedom_Fighters`
   (Steam kütüphaneniz başka yerdeyse oradaki `Freedom_Fighters` klasörü.)
3. Oyunu başlatın. Bat dosyası, ek kurulum yok.

Arşivde `streams.wav`, `Scenes/Cutscenes/MovieCuts/...` altındaki güncellenmiş 17 WHD dosyası ve `KURULUM.txt` var. Geri dönmek için `orijinal_ingilizce_streams.zip` dosyasını aynı şekilde oyun klasörüne çıkarın.

## Gerekenler

- Windows (varsayılan oyun yolu `C:/Program Files (x86)/Steam/steamapps/common/Freedom_Fighters`, `FF_GAME_DIR` ile değiştirilebilir)
- Python 3.10+ (`pip install -r requirements.txt` → numpy, soundfile)
- `ffmpeg` PATH'te
- ElevenLabs hesabı ve API anahtarı. Instant Voice Cloning desteği için Starter plan yeterli (işin tamamı için ~35.000 kredi; 55 ses slot rotasyonla tek tek eklenir)
- Ara sahneler için `demucs` (`pip install demucs`; ilk seferde torch indirir, isteğe bağlı olarak CUDA ile çalışır)

## Sırayla çalıştırma

Önce oyunu kapatın. Adımlar sırayla yapılmalı (referanslar ve ara sahne sesleri orijinal `streams.wav`'dan okunur, kurulumdan sonra değil).

```
pip install -r requirements.txt
set ELEVENLABS_API_KEY=...            (PowerShell: $env:ELEVENLABS_API_KEY="...")

python scripts/build_refs.py          # orijinal kayıtlardan rol başına klon referansı (work/refs)
python scripts/synth_dialogue.py      # 2.913 repliği ElevenLabs v4 ile üretir (yarıda kalırsa devam eder)
python scripts/pack_ima.py            # IMA ADPCM paketleme + doğrulama

python scripts/separate_cutscenes.py --device cuda   # demucs: vokal / müzik ayrımı (cuda yoksa cpu)
python scripts/synth_cutscenes.py     # 54 sahne repliği
python scripts/render_cutscenes.py    # sahneleri miksler, Ogg'a kodlar

python scripts/install.py             # streams.wav + WHD başlıkları, yedek alarak yazar
python scripts/install.py --rollback  # orijinal seslere döner
```

Ara sahneleri atlamak için `install.py --no-cutscenes` yeterli. İstenirse sahne işlemleri hiç yapılmadan sadece diyaloglar da kurulabilir.

## Klasör yapısı

```
data/dialogue.json      2913 diyalog repliği (id, uid, rol, Türkçe metin, streams.wav ofseti, kare sayısı)
data/cutscenes.json     9 ara sahne ve 54 replik (rol, İngilizce/Türkçe metin, zaman aralığı, ses alanı)
scripts/common.py       ortak yardımcılar (yollar, WAV başlığı, IMA ofset hesabı)
scripts/build_refs.py   orijinal sesten klon referansı çıkarır
scripts/separate_cutscenes.py  ara sahne seslerini ayırır (demucs)
scripts/eleven.py       ElevenLabs API (klon + TTS)
scripts/synth_dialogue.py      diyalogları üretir ve hedef kare sayısına oturtur
scripts/synth_cutscenes.py     ara sahne repliklerini üretir
scripts/pack_ima.py     IMA ADPCM paketleyip doğrular
scripts/render_cutscenes.py    sahneleri mikser ve Ogg'a kodlar
scripts/install.py      oyuna yazar / geri alır
docs/FORMAT.md          streams.wav, IMA blokları ve WHD başlıkları hakkında notlar
```

`work/` çalışma klasörüdür (git'e girmez): referanslar, üretilen wav/mp3'ler, demucs çıktıları, yedekler.

## Bilinmesi gerekenler

- **Oyun dosyaları ve sesler repoda yok.** Üretilen sesler orijinal oyunun seslendirmenlerinin klonları; oyunun ve seslerin hakları EA'ya ve ilgili sanatçılara ait. Buradaki lisans (MIT) sadece betikler ve veri dosyaları için; kişisel kullanım için yazıldı.
- **Türkçe altyazı yaması ayrı iştir.** Bu araç yalnızca sesi değiştirir; oyundaki yazılı metinler İngilizce kalır. Altyazı yaması kuruluysa bozulmaz.
- **Kredi**: Tek seferlik üretim Starter'da ~35.000 kredi (40.000 limitin altında). Tekrar üretimde sadece yeniden yapılan satırlar kredi harcar.
- **Ses slotu**: Starter'da 10 özel ses sınırı var; `synth_dialogue.py` her rolü sırayla klonlayıp işi bitince siler.
- `work/backup/streams_orig.wav` ve `work/backup/whd/` kurulumdan önce otomatik alınır; `--rollback` bunları geri yükler.

## English summary

Toolkit that re-voices Freedom Fighters (Steam AppID 1347780) in Turkish using ElevenLabs Eleven v4, cloning the original English voice actors from the game's own recordings. It maps and replaces all 2,913 in-game IMA ADPCM dialogue clips inside `streams.wav` without touching any other byte, and rebuilds the 9 cutscene Ogg Vorbis tracks on top of demucs-separated music. Because the engine rejects Ogg streams padded to the original byte size, the stored size field in the cutscene WHD headers is patched instead (153 copies across 17 files). No audio or game files are shipped; all Turkish text, offsets and timings are in `data/`. Run the scripts in order — `build_refs`, `synth_dialogue`, `pack_ima`, optional `separate_cutscenes`/`synth_cutscenes`/`render_cutscenes`, then `install`. Requires Python 3.10+, ffmpeg, and an ElevenLabs API key with Instant Voice Cloning (Starter plan is enough, about 35k credits for the full run). Licence: MIT for the code and data; game audio and voices remain property of their owners. Personal use.
