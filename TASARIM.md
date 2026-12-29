# Elek görünüm notları

Bulgular `ORTAK_BEYIN/KITAPCIK/tasarim/elek/BRIEF.md` üzerinden ele alındı. Arayüz mevcut koyu nötr griyi ve iki turlu akışı kullanıyor.

| Bulgu | Durum |
| --- | --- |
| 1024×680’de 2. tur düğmeleri ve rozetlerin kırpılması | Dar pencerede fotoğraf araçları `More` menüsünde. `Remove pick` ve `Summary` tam genişlikte. Dosya adı ile RAW rozeti arasında boşluk var. |
| Geçersiz içe aktarma adı | Geçersiz veya eksik bilgiyle birincil düğme pasif. Geçersiz ad durum satırında açıklanıyor. Enter ve doğrudan başlatma da aynı doğrulamaya bağlı. |
| Önceki/sonraki düğmelerinin 2. turda kayması | İşaretli edit seçimiyle 1024×680 ve 1440×900 testlerinde gezinme çiftinin merkezi, işlem satırının merkezinden en fazla 2 mantıksal piksel sapıyor. |
| Film şeridinde kesilen uzantı, siyah kare, gereksiz kaydırma çubuğu | Uzun adlar ortadan kısalıyor, tam ad araç ipucunda. Bozuk küçük resimde `Unreadable` uyarısı var. Kaydırma çubuğu gerektiğinde görünüyor. |
| Soluk pasif düğmeler ve etkin gibi görünen renk eşiği | Pasif düğmelerin metni açıklaştırıldı. Kontrast denetimi 4,5:1 alt sınırını kullanıyor. Pasif renk eşiğinin zemini, metni ve kenarı ayrı görünüyor. |
| Seri çekimde onay ve sayfalama | `Confirm` birincil düğme. İlk ve son sayfalarda karşılıksız gezinme düğmeleri pasif. Klavye onayı `Shift+Enter`. |

## Açık görünüm bulguları

- Renk önerilerinde `Back to photos` tüm satırı kaplıyor ve boş sonuç alanının yönlendirmesi zayıf.
- `Filmstrip`, `Info` ve `100%` için seçili durum ve üstte aktif tur sekmesinin vurgusu zayıf.
- 2. tur özetinde önceki seçim bildirimi süresi dolana kadar görünebiliyor. 2. turda da 2. tura geçiş düğmesi vurgulanıyor. Boş klasörde film şeridi açılabiliyor.
- İçe aktarmanın ilerleme çubuğu 2 piksel yüksekliğinde. EXIF kutusu ve seri çekim rozeti fotoğrafın aynı köşesini kaplıyor.

## Ana ekranlar

Görüntüler 29 Aralık 2026'da düzeltmelerden sonra, görünmez pencerede ve üretilmiş fotoğraflarla alındı (`scripts/polish_capture.py`). İlk altısı 1440×960, yedincisi %125 ölçekte 1152×768 mantıksal piksel.

| Ekran | Görüntü |
| --- | --- |
| Başlangıç | ![Başlangıç](docs/tasarim/start.png) |
| 1. tur | ![1. tur](docs/tasarim/round1.png) |
| 2. tur, edit seçimi | ![2. tur](docs/tasarim/round2.png) |
| Seri karşılaştırma | ![Seri karşılaştırma](docs/tasarim/burst.png) |
| 2. tur özeti | ![Özet](docs/tasarim/summary.png) |
| Karttan içe aktarma | ![İçe aktarma](docs/tasarim/import.png) |
| 2. tur, dar pencere | ![Dar pencere](docs/tasarim/round2-narrow.png) |

## Ek görünüm notları

- 1440 piksel genişlikte 2. turda fotoğraf araçları `More` menüsüne giriyor, çünkü `Edit pick` rozetiyle birlikte satıra sığmıyor. Kare numarası her desteklenen genişlikte okunuyor; 1024 pikselde ad soldan kısalıyor (`…_0001.JPG`).
- Arayüz yalnızca İngilizce.

## Doğrulama

Dar ve geniş karar satırı, geçersiz içe aktarma adı, uzun ve bozuk dosya adı ve pasif düğme kontrastı için Qt kontrolleri kullanıldı. Paket akışı ve sentetik performans ölçümleri çalışma klasöründeki `.tmp/elek-finish` altında saklanır. Windows çoklu monitör, gerçek SD kart ve Lightroom içindeki saha kontrolleri açık.
