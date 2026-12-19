# Freedom Fighters ses biçimi notları

Aşağıdakiler oyunun dosyalarına bakılarak deneyle çıkarıldı; resmî bir belge değil.

## streams.wav

- Steam sürümünde (build 6153020) `streams.wav` 159.604.224 bayt. WAV başlığından sonra gelen veri alanı, oyunun tüm ses parçalarının art arda yazıldığı düz bir alan.
- Oyun içi kısa sesler (diyaloglar, komutlar, tepkiler) **IMA ADPCM**: 22050 Hz, mono, 16 bit örnekleme, 512 baytlık bloklar. IMA'da her blok 1017 örnek taşır. Yani `N` karelik bir sesin veri alanı `ceil(N/1017) * 512` bayttır; WAV başlığındaki `fact` alanında örnek sayısı (`N`), `fmt` alanında blok boyu 512 ve örnek başına 4 bit yazar.
- Bu seslerin nerede olduğu `Scenes/**/*.WHD` dosyalarındaki 12'lik `uint32` kayıtlardan bulunur. Bir diyalog kaydında alanlar (sırayla): `6, 0, codec, hız, bit, sıkıştırılmamış_bayt, saklanan_bayt, kanal, streams_ofset, kare_sayısı, blok_bayt, örnek/blok`.
  - `codec = 0x80000011` → IMA ADPCM (diyaloglar; `hız=22050`, `kanal=1`, `blok_bayt=512`, `örnek/blok=1017`)
  - `codec = 0x80001000` → Ogg Vorbis (ara sahne müzikleri; `hız=44100`, `kanal=2`)
- Ofseti ve kare sayısı doğru olan her replik, kare sayısı değiştirilmeden yeni sesle doldurulabilir. `data/dialogue.json` bu eşlemeyi (offset, frames) hazır tutar.

## Ara sahneler ve WHD başlığı

- Her ara sahnenin sesi `streams.wav` içinde tek bir Ogg Vorbis parçasıdır: 44.1 kHz, stereo.
- Ogg'nun kaç bayt olduğu WHD kaydındaki `saklanan_bayt` alanında yazar (6. alan, kayıt başlangıcından +24 bayt). Kaydın diğer alanları: `6, 0, 0x80001000, 44100, 16, pcm_bayt, ogg_bayt, 2, streams_ofset, örnek_sayısı, 4, 1`.
- Ogg'yu orijinal bayt boyutuna sıfır doldurarak eşitlemek işe yaramıyor: eklenen kuyruk sıfırları ffmpeg'de `Invalid data found when processing input` hatasına yol açıyor. Bunun yerine Ogg gerçek boyutunda bırakılıp WHD'deki boyut alanı gerçek boyuta çekiliyor; artan kısım sıfırla dolduruluyor ve oyun/ffmpeg sorunsuz okuyor.
- **Aynı kayıt listesi 17 WHD dosyasında 153 kez tekrarlanıyor** (her sahnenin klasöründeki `_MAIN.WHD` ve `FF_MC03-InList.WHD` gibi). Bu yüzden boyut alanı yamalanırken `Scenes/Cutscenes` altındaki tüm `*.WHD` dosyaları taranıp ofseti eşleşen her kayıt güncellenmelidir. Oyunun hangi kopyayı okuduğu tahmin edilmeye çalışılmadı; hepsi güncellendi.
- Oyun dosyalarında bir tamsayı alanı olarak durduğu için tek kopyayı değiştirmek yetmiyor; listeyi tutan tüm dosyalar aynı değeri görmeli.

## Kare sayısına oturtma

- TTS çıktılarının süresi orijinal repliğin süresine eşit değil. Replik aralığı `frames / 22050` saniyedir. Ses bu aralığa sığmıyorsa `atempo` ile hızlandırılıyor (en fazla 3 kat), sonra 22050 Hz'e örneklenip başına/sonuna sessizlik eklenerek tam `frames` kareye tamamlanıyor. Kısa kalan sesin sonuna sıfır eklenir; bu IMA'da sessizlik olarak çözülür.
- Ölçek: çıktı tepe değeri 0.88'e normalize edilir; ses seviyesi replikler arasında benzer kalsın diye.

## Ara sahne miksi

- Sahnenin orijinal Ogg'su (44.1 kHz stereo) demucs `--two-stems vocals` ile ikiye ayrılır. `no_vocals.wav` taban olarak kullanılır; her replik `data/cutscenes.json` içindeki `span` aralığının başına yerleştirilir. İngilizce replikle aynı yere otursun diye hedef seviye, aynı aralıktaki orijinal vokal kökünün RMS'ine göre ayarlanır.
- Miks 44.1 kHz stereo WAV'e yazılır, Ogg Vorbis kalitesi orijinal alanı aşmayacak şekilde 6'dan 2'ye düşürülerek seçilir, çıkan Ogg `install.py` tarafından ilgili ofsete yazılır.

## Sınırlar

- `streams.wav` içindeki ofset/kare tablosu yalnızca bu sürüm (AppID 1347780, build 6153020) için çıkarıldı. Oyun güncellenirse `data/` yenilenmeli.
- Diyalogların dışındaki seslere (müzik, efekt, radyo yayınları) dokunulmadı.
