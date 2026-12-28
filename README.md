# Açık Şehir · Urban Data Türkiye

[![Son 48 saatte sıcaklık ve PM2.5](docs/data/overview.svg)](https://onurcan-b.github.io/acik-sehir/)

[Şehir atlası](https://onurcan-b.github.io/acik-sehir/) · [Harita verisi](docs/data/atlas.json)

Harita her saat 17 geçe planlanan çalışmada [NOAA METAR](https://aviationweather.gov/) havalimanı sıcaklıklarını ve [USGS](https://earthquake.usgs.gov/) son 7 günlük Türkiye çevresi depremlerini derler. Kapsam eksik olabilir. Acil uyarı sistemi değildir.

81 il için saatlik, kaynakları izlenebilir şehir verisi. GitHub Actions verileri toplar; CSV ve JSON dosyaları ile statik dashboard üretir.

## Veri kapsamı

- Open-Meteo meteoroloji (sıcaklık, nem, yağış, rüzgâr hızı/yönü, UV).
- Open-Meteo / Copernicus CAMS hava kalitesi (PM2.5, PM10, NO₂, Avrupa AQI). Model tahmini; istasyon ölçümü değildir.
- İBB trafik indeksi (İstanbul; erişim başarısız olursa boş kalır).
- Ortak anahtar: şehir, UTC saat, metrik, kaynak. İlk toplanan değer korunur; gelecek saatler dışlanır.
- Günlük toplulaştırma Türkiye saatine göre; yağış toplamı ve diğer metriklerin ortalaması. Eksik saatler doldurulmaz; hour_count kapsamı gösterir.

- AFAD yerel deprem kayıtları (son 7 gün, en fazla son 1000 olay), USGS yedek kaynak. Harita ve il merkezine 100 km yarıçap özeti.
- İzmir belediyesi otopark, İZBAN banliyö istasyonları, İZSU baraj doluluğu ve ESHOT statik GTFS tarife özeti. Otopark ve istasyon konumu şehir genelinde trafik endeksi değildir. İzmir ana arterlerinin yayımlanan son iş günü hız verisi CKAN üzerinden alınır; canlı trafik değildir. GTFS günlük kontrol edilir, diğer kaynaklar saatlik.
- 81 il için nüfus, yoğunluk, yüzölçümü, medyan yaş, ilçe sayısı ve kişi başı GSYH (TÜİK referans yılları veride). [Turkish Provinces Dataset](https://github.com/brkunver/turkiye-provinces-dataset), CC BY 4.0, seçilen alanlar JSON biçimine dönüştürülmüştür. Yıllık veri, kaynak yeni sürüm yayınladığında güncellenir.
- API anahtarsız Leaflet ve OpenStreetMap haritası.

## Kullanım

Python 3.11+ (ek paket yok).
```bash
python -m unittest discover -s tests
python scripts/collect.py
python atlas_build.py
python -m http.server 8000 --directory docs
```
Dashboard: http://localhost:8000. Otomatik güncellemeler her saat GitHub Actions ile planlanır. Kaynak arızaları latest.json içinde görünür; eksik veri asla sıfır olarak yazılmaz.

| Dosya | Açıklama |
|---|---|
| docs/data/hourly.csv | Son 14 günlük saatlik kayıtlar |
| docs/data/panel.csv | Şehir × UTC saat birleşik tablo, metrikler ayrı sütunlarda |
| docs/data/daily.json | Yerel güne göre günlük özet ve örnek sayısı |
| docs/data/latest.json | Her il ve metrik için son değer ve kaynak durumları |
| docs/data/cities/{id}.json | İl düzeyinde son 14 günlük seri |
| docs/data/archive/YYYY-MM.csv.gz | Eski saatlik kayıtların sıkıştırılmış UTC ay arşivi |
| docs/data/civic.json | AFAD ve belediye kaynakları, son başarılı veri ve erişim durumu |
| docs/data/provinces.json | İllerin yıllık nüfus ve ekonomi bilgileri |
| docs/index.html | Şehir seçimi ve zaman serileri |

## Kaynaklar ve atıf

- [Open-Meteo Weather API](https://open-meteo.com/en/docs)
- [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api), Copernicus Atmosphere Monitoring Service (CAMS). Model alanı, şehir merkezi koordinatıdır; kent geneli ölçüm değildir.
- [İBB trafik indeksi](https://data.ibb.gov.tr/dataset/trafik-indeks-degeri-web-servisi), İstanbul Büyükşehir Belediyesi.

Open-Meteo ücretsiz endpoint'i ticari olmayan kullanıma yöneliktir. Verilerin lisansı ve atıf şartları kaynak bazındadır. İBB erişimi kesintili olabilir.

- [AFAD Deprem Web Servisi](https://deprem.afad.gov.tr/event-service)
- [İzmir otoparkları](https://acikveri.bizizmir.com/dataset/otopark-doluluk-ve-lokasyon-bilgileri), [BİSİM API](https://openfiles.izmir.bel.tr/471131/docs/izulas-bisim-WebServisKullanimDokumani_1.0.pdf), [İZSU API](https://openfiles.izmir.bel.tr/309436/docs/izsu-WebServisKullanimDokumani_1.0.pdf), [ESHOT GTFS](https://acikveri.bizizmir.com/dataset/toplu-ulasim-gtfs-verileri). İzmir BB açık veri lisansı.
- [OpenStreetMap atıf](https://www.openstreetmap.org/copyright).

Belediye kaynağı kesildiğinde son başarılı veri, varsa, zaman damgasıyla tutulur. Eksik değerler sıfır olarak gösterilmez.

## Yol haritası

- Belediye ölçüm istasyonları ve kalite kontrolü.
- İSPARK, İETT, İzmir ulaşım ve belediye açık veri kaynakları.
- Trafik/hava kalitesi eşleştirmesi ve hava koşullarına göre betimsel analiz.
- Kaynak lisans kontrolü.


## Yapısal göstergeler (otomatik)

`docs/data/social.json` beş bağımsız kaynağın son doğrulanmış yayınını, dönemini, kapsamasını, bağlantısını, kontrol zamanını ve hata durumunu saklar. Saatlik Actions akışı kira kaynaklarını günde bir, yıllık kaynakları haftada bir kontrol eder; hata olursa 6 saat sonra tekrar denenir. Eski, eksik veya doğrulamadan geçmeyen yeni yayın mevcut verinin üzerine yazılmaz. Dönemler kaynak yayınını ifade eder, kontrol saati yeni bir gözlem anlamına gelmez.

| Kaynak | Ölçüm | Yayın / kontrol |
|---|---|---|
| [TÜİK / Europe Mapped](https://europemapped.com/tr/issizlik-orani/illere-gore) ([CSV](https://europemapped.com/data/tr-issizlik-orani/illere-gore.csv), [TÜİK bülteni](https://veriportali.tuik.gov.tr/Bulten/Index?dil=1&p=57996)) | İşsizlik, istihdam, katılım, %95 güven aralığı ve ihtiyat bayrağı; 81 il | Yıllık / haftalık |
| [Sağlık Bakanlığı](https://sbsgm.saglik.gov.tr/) | Hastane ve yatak sayısı, 10 bin kişiye yatak ve yoğun bakım yatağı, aile hekimliği birimi başına nüfus (yıllık Tablo 7.20) | Yıllık / haftalık |
| [MEB](https://sgb.meb.gov.tr/web/istatistik2.html) | İlkokul ve ortaokul sayısı (2.5.a/b), kademelere göre okul, öğretmen ve derslik başına öğrenci (1.12) | Eğitim yılı / haftalık |
| [TCMB](https://www.tcmb.gov.tr/) | Yeni Kiracı Kira Endeksi yıllık yüzde değişimi, 19 istatistik bölgesi (Grafik 8); 81 il bölgeleriyle eşleştirilir | Aylık / günlük |
| [BETAM / sahibindex](https://betam.bahcesehir.edu.tr/) | Ortalama kiralık konut ilan TL/m²; İstanbul, Ankara, İzmir ve Türkiye geneli | Aylık / günlük |

Yapısal koşullar pilot puanı işsizlik (ters), yatak yoğunluğu, temel eğitim öğrenci/derslik (ters) ve kişi başı GSYH için il yüzdelik sıralamalarının eşit ağırlıklı ortalamasıdır. Kurum kapasitesi doğrudan hizmet kalitesi değildir. Türkiye puanı il sıralamalarının ortalamasıdır. Kira artışı bölgesel bir endeks; kira seviyesi ise yalnız üç ilde bulunduğu için puana dahil değildir. Sağlık/okul/işgücü yılları farklı olabilir. Ulusal değerler ilgili kaynakların Türkiye değerleridir.

`python scripts/social.py --force` tüm kaynakları yeniden kontrol eder (Python 3.11+, `pdftotext` / poppler-utils).
