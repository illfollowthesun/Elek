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

## 30 Aralık 2026'da kapananlar (1.6.1b3)

- `Back to photos` sağda normal genişlikte; boş renk sonucunda ne yapılacağı yazıyor.
- `Filmstrip`, `Info` ve `100%` açıkken basılı görünüyor (`More` menüsünde işaretli). Boş klasörde film şeridi açılamıyor.
- 2. tur özetinde eski seçim bildirimi kalmıyor; birincil düğme `Open 02_edit in Explorer`.
- İlerleme çubuğu 6 piksel ve yuvarlak köşeli.

## Yeni yerleşim (1.6.1b4)

- Emir'in seçimi: normalde yalnız fotoğraf ve yanında dar bir karar sütunu (228 piksel). Film şeridi (`T`), bilgi (`I`) ve %100 (`F`) `More` menüsünde, kapalı başlar.
- `G` bütün fotoğrafları tek sayfada gösterir. Orada karar verilemez.
- Tutulan kare tik, elenen kare çarpı taşır. Zemin nötr gri kaldı.

## Düğme yerleri ve hafif Y2K (1.6.1b5)

Yerler üç pencere boyutunda (1024×680, 1440×900, 1920×1040) ölçüldü. Sayılar mantıksal piksel, 1440×900 için.

| Ölçü | 1.6.1b4 | 1.6.1b5 |
| --- | --- | --- |
| Karar düğmesinin fotoğrafın ortasına göre yüksekliği | 250 aşağıda | 8 yukarıda |
| `Keep` ile `Reject` arası boşluk | 8 | 16 |
| 1. turdan 2. tura geçince düğmenin kayması | 41 | 0 |
| 2. turda `Undo` düğmesine uzaklık (merkezden merkeze) | 98 | 65 |

- Sütun üç gruba ayrıldı: üstte karenin kimliği, ortada karar ve `Undo`, altta gezinme.
- Y2K payı küçük: gümüş tuşlar ve kare numarası için küçük ekran. Fotoğrafın yanındaki bütün yüzeyler nötr gri; tek renk, önceden de olan kehribar numara.

## Açık görünüm bulguları

- EXIF kutusu ve seri çekim rozeti fotoğrafın aynı köşesini kaplıyor.

## Ana ekranlar

Görüntüler 30 Aralık 2026'da düzeltmelerden sonra, görünmez pencerede ve üretilmiş fotoğraflarla alındı (`scripts/polish_capture.py`). Hepsi 1440×960.

| Ekran | Görüntü |
| --- | --- |
| Başlangıç | ![Başlangıç](docs/tasarim/start.png) |
| 1. tur | ![1. tur](docs/tasarim/round1.png) |
| 2. tur, edit seçimi | ![2. tur](docs/tasarim/round2.png) |
| Seri karşılaştırma | ![Seri karşılaştırma](docs/tasarim/burst.png) |
| 2. tur özeti | ![Özet](docs/tasarim/summary.png) |
| Karttan içe aktarma | ![İçe aktarma](docs/tasarim/import.png) |
| Film şeridi açık | ![Film şeridi](docs/tasarim/filmstrip.png) |
| Tüm fotoğraflar | ![Tüm fotoğraflar](docs/tasarim/all.png) |

## Ek görünüm notları

- Arayüz yalnızca İngilizce.

## Doğrulama

Dar ve geniş karar satırı, geçersiz içe aktarma adı, uzun ve bozuk dosya adı ve pasif düğme kontrastı için Qt kontrolleri kullanıldı. Paket akışı ve sentetik performans ölçümleri çalışma klasöründeki `.tmp/elek-finish` altında saklanır. Windows çoklu monitör, gerçek SD kart ve Lightroom içindeki saha kontrolleri açık.
