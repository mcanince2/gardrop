# Uçuş Saati — Körfez Ülkeleri Eğitim & Havacılık Kurumları İletişim Rehberi

Uçuş Saati (ucussaati.org) etkinliklerini BAE, Katar, Suudi Arabistan, Kuveyt, Bahreyn ve Umman'da
ücretsiz olarak düzenlemek için iş birliği yapılabilecek bakanlıklar, eğitim otoriteleri, vakıflar,
dernekler, havacılık kurumları ve Türk resmî temsilciliklerinin doğrulanmış iletişim bilgileri.

| Dosya | İçerik |
|---|---|
| `ucussaati_korfez_iletisim_rehberi.pdf` | Ana rehber (109 kurum, kaynak bağlantılı kartlar, öncelik listesi, e-posta şablonu) |
| `ucussaati_korfez_kontaklar.csv` | Aynı verinin tablo hâli (mail-merge için; UTF-8) |
| `research/*.json` | Ülke bazlı ham veri; her e-posta için kaynak URL ve doğrulama notu |
| `build_pdf.py` | PDF'i `research/` klasöründen yeniden üretir (`pip install reportlab`, DejaVu Sans fontu gerekir) |

Hazırlanma tarihi: 4 Eylül 2026. Doğrulama yöntemi ve durum etiketlerinin anlamı PDF'in 1. bölümünde açıklanmıştır.

## Yazışma ve Yaklaşım Rehberi (5 Eylül 2026)

- `ucussaati_korfez_mail_rehberi.pdf` — İletişim Rehberi'nin tamamlayıcısı: Arapça/İngilizce dil kararı ve ülke-kurum matrisi,
  mail anatomisi ve yapılmaması gerekenler, Arapça unvan ve kalıp sözlüğü, 2026-27 zamanlama takvimi (hafta sonu, Ramazan, bayramlar,
  okul ve sınav dönemleri), 9 kurum türü için oyun planı, 109 kurumun her biri için kime/hangi dilde/öncelik/yaklaşım notu tablosu,
  Arapça resmî yazı (خطاب) ve e-posta şablonları, İngilizce ve Türkçe şablonlar, gönderim öncesi kontrol listesi.
- `build_mail_guide.py` — bu PDF'i üreten betik (`build_pdf.py` ile aynı klasörde çalıştırılır; Arapça metin için
  `arabic-reshaper`, `python-bidi` ve sistemdeki FreeSerif fontu gerekir).
