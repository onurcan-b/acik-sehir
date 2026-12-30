# Açık Şehir · Urban Data Türkiye

**[GitHub Pages’te Açık Şehir’i aç](https://onurcan-b.github.io/acik-sehir/)**

81 il için saatlik, kaynakları izlenebilir şehir verisi. GitHub Actions verileri toplar; CSV ve JSON dosyaları ile statik dashboard üretir.

## Şehir Nabzı · İl skorları

![Şehir Nabzı puanına göre sıralanmış 81 ilin yatay çubuk grafiği](charts/sehir-nabzi.svg)

30.12.2026 20:00 TSİ anlık görünümü. Puanlar 0–100 aralığında ve 7 ortak tema eşit ağırlıklı. Sıra her sütunda yukarıdan aşağıya ilerler. Saatlik skorlar için [canlı göstergeyi](https://onurcan-b.github.io/acik-sehir/), hesaplama için [skor yöntemini](#bileşik-skorlar-v3) açın.

## Son 48 saatte sıcaklık ve PM2.5

[![İstanbul ve İzmir için 48 saatlik sıcaklık (°C) ve PM2.5 (µg/m³) model serileri](docs/data/overview.svg)](https://onurcan-b.github.io/acik-sehir/)

Grafiğin altındaki sayılar serilerin son mevcut değerleridir. Sıcaklık ve PM2.5 panelleri ayrı ölçekler kullanır. Kaynaklar Open-Meteo ve Copernicus CAMS şehir merkezi model verileridir.

[Harita verisi](docs/data/atlas.json)

Harita her saat 17 geçe planlanan çalışmada [NOAA METAR](https://aviationweather.gov/) havalimanı sıcaklıklarını ve [USGS](https://earthquake.usgs.gov/) son 7 günlük Türkiye çevresi depremlerini derler. Kapsam eksik olabilir. Acil uyarı sistemi değildir.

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

## Bileşik skorlar v4

30 Aralık 2026 itibarıyla illerin yapısal göstergeleri sabit başlangıç dağılımına göre puanlanır. Saatlik skor kayıtları 30 gün saklanır. Kartlar aynı saatin 24 saatlik değişimini ve son yedi günün örneklerini gösterir. Eksik örneklerde çizgi kesilir.

Ortak ek bileşen varsa tema içinde %15 ağırlık alır. Yaşanabilirlikte il benzin fiyatı (60–120 TL/litre ters doğrusal pilot ölçek), ulaşımda saatlik görüş mesafesi (0–5 km), güvenlikte geçerli MGM uyarısı (ilin en yüksek seviyesi) kullanılır. Yapısal koşullarda haritalanmış sağlık, kültürde kültür tesisi noktaları haftalık Geofabrik verisinden sayılır. 100 bin kişi başına sırasıyla 10 ve 3 nokta, ek bileşende 50 puana karşılık gelir. OSM haritalama yoğunluğu sonuçları etkiler. İzmir etkinlikleri ve nöbetçi eczaneler yerel göstergelerdir.

### Temel bileşenler (v3)

Şehir Nabzı, yedi temanın eşit ağırlıklı ortalamasıdır (tam kapsamada her biri 1/7). Kişisel uyum aynı temalara kullanıcı ağırlıkları uygular. Skorlar açıklanabilir deneysel endekslerdir, önceki sürüm ile karşılaştırılamaz. Tekil normalizasyon ve ağırlıkların tek kaynağı [scores.js](docs/scores.js).

| Tema | Bileşenler (tema içi ağırlık) |
|---|---|
| Yaşanabilirlik | İşsizlik (ters, %20), istihdam (%20), kişi başı GSYH (%30), bölgesel yeni kiracı kira artışı (ters, %30); ulusal Açık Sepet baskısı sonrası 0–100 sınırı |
| Yapısal koşullar | Yatak yoğunluğu %15, yoğun bakım yatağı %10, aile hekimliği yükü (ters) %25, temel eğitim derslik öğrenci (ters) %20, ilkokul/ortaokul öğretmen öğrenci ve lise derslik öğrenci (ters) %10'ar |
| Çevre | PM2.5 %50, PM10 %25, NO₂ %25 (ters) |
| Dışarı çıkma konforu | 19–23°C ideal sıcaklık aralığı %40, aralığın iki yanında eşit ceza, %50 nem hedefi %15, rüzgâr %15, yağış %20, UV %10 (ters) |
| Ulaşım | Haritalanmış otobüs durağı %50, raylı durak %30, bisiklet parkı %20; 100 bin kişi başına OSM etiketli nokta |
| Kültür ve sosyal yaşam | Sinema ve tiyatro salonu / 100 bin kişi, halk kütüphanesi kullanımı / 1.000 kişi (eşit) |
| Güvenlik ve afet (pilot) | Trafik kazası ölüm (%60) ve yaralanma (%40) /100 bin kişi (ters); **yalnız yol güvenliği**, suç ve deprem tehlikesi henüz yok |

Sağlık, eğitim, işgücü, GSYH, kültür, ulaşım ve yol güvenliği göstergeleri (kira hariç) 81 il yüzdelik sıralamasına çevrilir; düşük değer daha iyiyse sıra ters çevrilir. Eşit değerler orta sıra alır. Kira artışı 0–%60 arasında ters doğrusal ölçeklenir. Çevre ve konfor sabit pilot eşiklerle normalize edilir (PM2.5 50, PM10 ve NO₂ 100 µg/m³; ideal sıcaklık aralığının en yakın sınırından 25°C, nem hedefinden 50 yüzde puan sapma; 50 km/sa rüzgâr, 4 mm/saat yağış, UV 10). Göstergeler sağlıklı yaşamın klinik veya nedensel ölçümü değildir.

v3.1 sıcaklık: standart 19–23°C aralığında tam puan; altına veya üstüne her 1°C sapma sıcaklık bileşeninden 4 puan düşürür (0–100). Kişisel uyumda serin (15–19°C), ılıman (19–23°C) veya sıcak (23–27°C) seçilir. Genel şehir nabzı tüm kullanıcılar için aynı standartta kalır; geçmiş saatler de v3.1 ile hesaplanır.

Eksik statik gösterge varsa ilgili tema tüm illerde genel skordan ortak olarak çıkarılır; seçilen saatin kalan zorunlu girdileri eksikse ilin puanı yoktur. Tema kapsaması ve il sayısı görünür. Türkiye skorları mevcut il skorlarının eşit ağırlıklı ortalamasıdır. Tesis sayısı nüfusa oranlanır; OSM nokta envanteri haritalama kapsamına bağlıdır ve durak sıklığı, hizmet kalitesi veya yeşil alan yüzölçümü değildir. İstanbul canlı trafik, İzmir yerel arter hızı ve yerel ulaşım bilgisi, üç il için kira fiyat seviyesi ve son 7 gün deprem adedi tekil göstergelerdir; karşılaştırılabilir tüm-il ölçümleri bulunmadan ana skorda kullanılmaz. Nüfus, yoğunluk, yön ve yaş gibi tek yönlü iyi/kötü olmayan değerler bağlam göstergeleridir. Zaman çizelgesinde yıllık/haftalık veriler son yayını temsil eder, geçmiş durumun tam rekonstrüksiyonu değildir.

[Açık Sepet](https://github.com/onurcan-b/acik-sepet) günlük market endeksi saatlik kontrol edilir; [basket.json](docs/data/basket.json). Son ve önceki 30 günlük fiyat artışları tam takvim günleriyle karşılaştırılır. Kesinti = min(10, 2 × max(0, min(son artış, son artış − önceki artış))). Üç noktada da en az %70 kategori ağırlığı kapsaması, son noktada en fazla 2 günlük gecikme gerekir; eksik veride kesinti yok ve durum belirtilir. Kaynak deneysel ulusal market endeksidir, TÜFE veya il bazında fiyat ölçümü değildir.

### Yeni haftalık veri kaynakları

[Veri JSON](docs/data/civic.json) · [Toplayıcı](scripts/civic.py). Bağımsız kaynaklar başarılıysa haftalık, hatada günlük yeniden kontrol edilir; son doğrulanmış 81 il verisi korunur. İstatistikler yıllık yayımlanır; OSM haftalık derlenir.

- [Sinema salonu](https://veriatlasi.com/kultur-sanat/sinema-salonu-sayisi), [tiyatro salonu](https://veriatlasi.com/kultur-sanat/tiyatro-salonu-sayisi), [halk kütüphanesi kullanımı](https://veriatlasi.com/kultur-sanat/halk-kutuphanesi-kullanici-sayisi): TÜİK, Veri Atlası derlemesi (CC BY 4.0).
- [Karayolu trafik kazaları](https://finansmeydani.com/veri/illere-gore-trafik-kazalari): TÜİK, Finans Meydanı derlemesi (CC BY 4.0).
- [Geofabrik Türkiye](https://download.geofabrik.de/europe/turkey/): OpenStreetMap katkıcıları, ODbL. İllere atanan etiketli düğüm sayıları (veri eksikliği ve nokta çift sayımı mümkün); OSM verisi ve OSM türev envanteri ODbL kapsamında, diğer kaynakların lisansları ayrı. Haftalık tek toplu PBF indirmesi; kamu Overpass servisine tekrarlı istek yapılmaz.

`python scripts/social.py --force` tüm kaynakları yeniden kontrol eder (Python 3.11+, `pdftotext` / poppler-utils).


### Günlük trafik verisi — geliştirme hedefi

- [TYAP – Bakanlık](https://cbs.csb.gov.tr/trafik-yogunlugu-analiz-platformu-i-112418): 81 il için güncel ve geçmiş hareketli araç verisi tabanlı sıkışıklık; kamuya açık makine-okunabilir erişim ve yeniden dağıtım lisansı doğrulanmadan eklenmez.
- İBB indeks ve İzmir arter hızı mevcut yerel kaynaklardır; birbirine veya ulusal puana doğrudan eşitlenmez. Ortak ölçüm olarak serbest akışa göre gecikme yüzdesi, aynı örnekleme saatleri ve yeterli il kapsamı hedeflenir.

## Canlı ve günlük açık veri katmanları

[Canlı veri JSON](docs/data/live.json) · [Toplayıcı](scripts/live.py)

| Kaynak | Gösterge | Kontrol aralığı |
|---|---|---|
| [Güncel Akaryakıt Fiyatları](https://guncelakaryakitfiyatlari.com/veri/iller.csv) | 81 il benzin, motorin, LPG medyan fiyatı; İstanbul iki yaka eşit ortalaması | 24 saat |
| [Eczane Adresi](https://eczaneadresi.com/api-docs) (CC BY 4.0, TİTCK) | Yayımlanmış günlük nöbet listesi sayısı, 100 bin kişi başına; anlık açık eczane sayısı değildir | Günlük, eksikse 3 saat sonra |
| [UHKİA](https://sim.csb.gov.tr/Services/AirQuality) | Son 6 saat içinde veri veren istasyonların il bazında PM2.5, PM10, NO₂ medyanı; CAMS modelinden ayrı | Saatlik |
| [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/) | NOAA-20 VIIRS nominal/yüksek güvenli son 24 saat termal tespitleri, il sınırları kullanılarak sayılır | 3 saat |
| [İZSU](https://openapi.izmir.bel.tr/api/izsu/arizakaynaklisukesintileri) | İzmir arıza kaynaklı su kesintisi bildirim sayısı (pilot) | Saatlik |

Başarısız kaynaklar 3 saat sonra tekrar kontrol edilir; son başarılı veri korunur, güncelliği aşan istasyon, uydu, nöbet ve kesinti değerleri haritada gösterilmez. Akaryakıt yürürlük tarihi kontrol tarihinden ayrıdır. Uydu tespitleri yangın sayısı değildir; bulut, yörünge ve endüstriyel ısı kaynakları sonucu etkiler. İl ölçeğinde doğrulanmış trafik hâlâ sınırlıdır: İBB tarihsel endpoint başarısızsa alternatif canlı endpoint denenir, sadece kaynak zaman damgalı geçerli gözlemler kabul edilir.

Yeni göstergeler önce bağımsız katman olarak yayımlanır. Fiyatın yaşam maliyetine dönüşümü, eczane erişimi ve kesintilerin süre/nüfus etkisi için ortak ölçüm gerekir; eksik veya karşılaştırılamayan veriler Şehir Nabzı'nı değiştirmez. Planlı elektrik kesintileri için yeniden kullanım izni ve makine okunabilir kaynak henüz doğrulanmadı.


## Açık Nabız ve Açık Enerji

Ekonomi sekmesindeki Açık Nabız, Türkiye elektrik talebini ve TCMB'nin
haftalık nominal kart harcamalarını gösterir.
Enerji sekmesi aynı elektrik serisini üretim, kaynak karması ve karbon
yoğunluğuyla birlikte sunar. Veriler ulusal kapsamdadır.

[Ember aylık elektrik verisi](https://ember-energy.org/data/monthly-electricity-data/)
(CC BY 4.0) ve TCMB EVDS haftalık toplam kart harcaması
(`TP.KKHARTUT.KT1`, bin TL'den milyar TL'ye dönüştürülür) günlük
kontrol edilir. Başarısız kaynaklar altı saat sonra yeniden denenir.
Son doğrulanmış seri, yayın dönemi ve kaynak kontrol durumu
[`national.json`](docs/data/national.json) içinde tutulur.
Kart harcamaları varsayılan olarak TCMB serisini derleyen
[Finans Meydanı CSV'sinden](https://finansmeydani.com/veri/kart-harcamalari)
(CC BY 4.0) alınır. `EVDS_API_KEY` Actions secret'ı tanımlanırsa
doğrudan EVDS kullanılır. Ember ve Finans Meydanı CSV'leri anahtarsızdır.

Elle yenileme: `python scripts/national.py --force`.
