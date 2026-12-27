# Açık Şehir · Urban Data Türkiye

[![Son 48 saatte sıcaklık ve PM2.5](docs/data/overview.svg)](https://onurcan-b.github.io/acik-sehir/)

[Şehir atlası](https://onurcan-b.github.io/acik-sehir/) · [Harita verisi](docs/data/atlas.json)

Harita her saat 17 geçe planlanan çalışmada [NOAA METAR](https://aviationweather.gov/) havalimanı sıcaklıklarını ve [USGS](https://earthquake.usgs.gov/) son 7 günlük Türkiye çevresi depremlerini derler. Kapsam eksik olabilir. Acil uyarı sistemi değildir.

İstanbul ve İzmir için saatlik, kaynakları izlenebilir şehir verisi. GitHub Actions verileri toplar; CSV ve JSON dosyaları ile statik dashboard üretir.

## MVP

- Open-Meteo meteoroloji (sıcaklık, nem, yağış, rüzgâr).
- Open-Meteo / Copernicus CAMS hava kalitesi (PM2.5, PM10, NO₂, Avrupa AQI). Model tahmini; istasyon ölçümü değildir.
- İBB trafik indeksi (İstanbul; erişim başarısız olursa boş kalır).
- Ortak anahtar: şehir, UTC saat, metrik, kaynak. İlk toplanan değer korunur; gelecek saatler dışlanır.
- Günlük toplulaştırma Türkiye saatine göre; yağış toplamı ve diğer metriklerin ortalaması. Eksik saatler doldurulmaz; hour_count kapsamı gösterir.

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
| docs/data/hourly.csv | Tüm saatlik kayıt arşivi |
| docs/data/panel.csv | Şehir × UTC saat birleşik tablo, metrikler ayrı sütunlarda |
| docs/data/daily.json | Yerel güne göre günlük özet ve örnek sayısı |
| docs/data/latest.json | 14 günlük seri ve en son kaynak durumları |
| docs/index.html | Şehir seçimi ve zaman serileri |

## Kaynaklar ve atıf

- [Open-Meteo Weather API](https://open-meteo.com/en/docs)
- [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api), Copernicus Atmosphere Monitoring Service (CAMS). Model alanı, şehir merkezi koordinatıdır; kent geneli ölçüm değildir.
- [İBB trafik indeksi](https://data.ibb.gov.tr/dataset/trafik-indeks-degeri-web-servisi), İstanbul Büyükşehir Belediyesi.

Open-Meteo ücretsiz endpoint'i ticari olmayan kullanıma yöneliktir. Verilerin lisansı ve atıf şartları kaynak bazındadır. İBB erişimi kesintili olabilir.

## Yol haritası

- Belediye ölçüm istasyonları ve kalite kontrolü.
- İSPARK, İETT, İzmir ulaşım ve belediye açık veri kaynakları.
- Trafik/hava kalitesi eşleştirmesi ve hava koşullarına göre betimsel analiz.
- Kaynak lisans kontrolü.
