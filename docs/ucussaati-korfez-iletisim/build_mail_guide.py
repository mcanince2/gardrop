# -*- coding: utf-8 -*-
"""Build the outreach / e-mail playbook PDF for Uçuş Saati (Gulf institutions)."""
import glob
import json
import os
import sys

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
import re

from reportlab.platypus import (KeepTogether, PageBreak, SimpleDocTemplate, Spacer, Table, TableStyle)
from reportlab.platypus import Paragraph as RawParagraph

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_pdf import (BLUE, GREEN, GREY, LIGHT, LINE, NAVY, ORANGE, RED, S, SKY, esc, link, mailto, load_data,  # noqa: E402
                       COUNTRY_ORDER, sort_institutions, short_country)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "ucussaati_korfez_mail_rehberi.pdf")
TODAY = "5 Eylül 2026"

pdfmetrics.registerFont(TTFont("AR", "/usr/share/fonts/truetype/freefont/FreeSerif.ttf"))
pdfmetrics.registerFont(TTFont("AR-B", "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf"))

S_AR = ParagraphStyle("ar", fontName="AR", fontSize=11, leading=18, alignment=TA_RIGHT)
S_AR_SM = ParagraphStyle("arsm", fontName="AR", fontSize=9.5, leading=15, alignment=TA_RIGHT)
S_GLOSS = ParagraphStyle("gloss", parent=S["small"], fontSize=8, leading=11, textColor=GREY, leftIndent=6)
S_TPL = ParagraphStyle("tpl", parent=S["mono"], fontSize=8.8, leading=12.5)
S_CELL = ParagraphStyle("cell", parent=S["val"], fontSize=7.9, leading=10.4)
S_CELL_B = ParagraphStyle("cellb", parent=S_CELL, fontName="DV-B")
S_H3 = ParagraphStyle("h3", fontName="DV-B", fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=6, spaceAfter=3)
S_QUOTE = ParagraphStyle("quote", parent=S["body"], leftIndent=10, textColor=colors.HexColor("#333333"), backColor=SKY, borderPadding=6)

_AR_CHARS = "؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿"
_AR_RUN = re.compile(r"[%s]+(?:[\s،؛؟\.\/\-…]+[%s]+)*" % (_AR_CHARS, _AR_CHARS))


def mixed(text, size):
    """Shape + reorder short Arabic runs embedded in Latin (LTR) markup text and set the Arabic font on them."""
    def rep(m):
        return '<font name="AR" size="%.1f">%s</font>' % (size, get_display(arabic_reshaper.reshape(m.group(0))))
    return _AR_RUN.sub(rep, text)


def Paragraph(text, style, **kw):
    """Paragraph wrapper: Arabic-only styles are already shaped by ar(); Latin styles get inline Arabic runs fixed."""
    if not str(style.fontName).startswith("AR"):
        text = mixed(text, style.fontSize + 1.6)
    return RawParagraph(text, style, **kw)


def ar(text, style=S_AR, width=None):
    """Arabic paragraph: shape + bidi per wrapped line so line order survives reportlab's wrapping."""
    width = width or (A4[0] - 3.2 * cm - 20)
    words = text.split()
    lines, cur = [], []

    def vis(ws):
        return get_display(arabic_reshaper.reshape(" ".join(ws)))

    for w in words:
        cand = cur + [w]
        if cur and stringWidth(vis(cand), style.fontName, style.fontSize) > width:
            lines.append(vis(cur))
            cur = [w]
        else:
            cur = cand
    if cur:
        lines.append(vis(cur))
    return Paragraph("<br/>".join(esc(l) for l in lines), style)


def ar_block(paragraphs, gloss=None, width=None):
    """Arabic paragraphs (one per list item; '' = blank line) inside a light box, optional Turkish gloss below."""
    inner = []
    for p in paragraphs:
        if p == "":
            inner.append(Spacer(1, 5))
        else:
            inner.append(ar(p, S_AR, width=(width or (A4[0] - 3.2 * cm)) - 24))
    t = Table([[inner]], colWidths=[width or (A4[0] - 3.2 * cm)])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.5, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    out = [t]
    if gloss:
        out += [Spacer(1, 3), Paragraph("<b>Türkçesi:</b> " + esc(gloss), S_GLOSS)]
    return out


def bullets(items, style=None):
    return [Paragraph(b, style or S["bullet"], bulletText="•") for b in items]


def box(text, width=None):
    t = Table([[Paragraph(text, S["val"])]], colWidths=[width or (A4[0] - 3.2 * cm)])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SKY), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def simple_table(header, rows, widths, font=S_CELL, header_bg=SKY, zebra=True):
    data = [[Paragraph("<b>%s</b>" % h, font) for h in header]]
    for r in rows:
        data.append([c if not isinstance(c, str) else Paragraph(c, font) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), header_bg), ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
          ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
          ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    if zebra:
        for i in range(1, len(data)):
            if i % 2 == 0:
                st.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
    t.setStyle(TableStyle(st))
    return t


def prio_chip(p):
    col = {"A": GREEN, "B": BLUE, "C": GREY}[p]
    t = Table([[Paragraph("<b>%s</b>" % p, ParagraphStyle("pc", fontName="DV-B", fontSize=8, textColor=colors.white, alignment=1))]], colWidths=[0.7 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), col), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


def on_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(1.6 * cm, 1.0 * cm, "Uçuş Saati (ucussaati.org) — Körfez Ülkeleri Yazışma ve Yaklaşım Rehberi · %s" % TODAY)
    canvas.drawRightString(w - 1.6 * cm, 1.0 * cm, "Sayfa %d" % doc.page)
    canvas.setStrokeColor(LINE)
    canvas.line(1.6 * cm, 1.35 * cm, w - 1.6 * cm, 1.35 * cm)
    canvas.restoreState()


# ====================================================================== per-institution approach notes
# (country key, substring of name_en) -> (kime hitap, dil, öncelik, not)
LANG = {"AR": "AR asıl (+EN)", "AR+EN": "AR + EN", "EN+AR": "EN asıl + AR özet", "EN": "EN", "TR": "TR (resmî yazı)"}
APPROACH = {
    # -------------------------------------------------------------- UAE
    ("uae", "Ministry of Education (MoE)"): ("Bakan Ofisi ('Contact the Minister' formu) + Müşteri Hizmetleri (ccc.moe@moe.gov.ae); yazıda 'Undersecretary / International Cooperation' hitabı", "EN+AR", "A",
        "Federal devlet okulları için tek yetkili. Abu Dabi Büyükelçiliği'nin takdim notasıyla birlikte gönderin. 'UAE Centennial 2071', 'We the UAE 2031' ve ulusal uzay/havacılık stratejisine atıf; 3-5 devlet okulu / 2 haftalık pilot önerin."),
    ("uae", "Ministry of Higher Education"): ("Bakan Ofisi ('Contact the Minister' formu)", "EN", "C",
        "Okul değil üniversite odaklı. Yalnızca üniversite kampüsünde etkinlik veya öğrenci gönüllü ortaklığı için bilgilendirme yazısı yeterli."),
    ("uae", "Knowledge and Human Development Authority"): ("Genel Müdür Aisha Miran ofisi; 'Partnerships / What Works' ekibi (info@khda.gov.ae)", "EN", "A",
        "Dubai özel okullarının düzenleyicisi; onay değil bilgilendirme + okullara duyuru desteği isteyin ('What Works' ağı). 'Education 33' stratejisine atıf; okul seçimini KHDA'nın önerisine bırakın."),
    ("uae", "Abu Dhabi Department of Education and Knowledge"): ("Activity Platform ekibi (activityplatform@adek.gov.ae) - sağlayıcı kaydı; Chairman ofisine bilgi kopyası", "EN+AR", "A",
        "Abu Dabi okullarında etkinlik için önce 'Activity Platform'a sağlayıcı olarak kayıt gerekir; çocuk koruma ve güvenlik belgeleri zorunlu. 'Empowered' öğrenci programına içerik olarak da sunun."),
    ("uae", "Sharjah Private Education Authority"): ("Başkan Dr. Muhadditha Al Hashimi ofisi (info@spea.shj.ae)", "EN+AR", "B",
        "Şarika özel okulları. Şarika'nın 'çocuk dostu şehir' ve aile vurgusuna uygun dil; Rubu' Qarn ile birleşik teklif güçlü olur."),
    ("uae", "Sharjah Education Academy"): ("Başkanlık ofisi (info@sea.ac.ae)", "EN", "C",
        "Öğretmen akademisi: öğretmenlere yönelik 'havacılıkla STEM öğretimi' eğitmen eğitimi (train-the-trainer) teklif edin."),
    ("uae", "Emirates Schools Establishment"): ("Genel Müdür Dr. Rabaa Al Sumaiti ofisi ('Contact the DG' formu)", "EN+AR", "B",
        "Devlet okullarının işletmecisi (MoE'ye bağlı). MoE yazısına paralel bilgilendirme; okul listesi ve tarih planlaması fiilen burada yapılır."),
    ("uae", "Dubai Cares"): ("CEO Dr. Tariq Al Gurg; Programs / Partnerships ekibi (info@dubaicares.ae)", "EN", "B",
        "Küresel eğitim vakfı; fon değil ağ/lojistik ortağı olarak yaklaşın ('Volunteer Emirates' programı). Deprem bölgesi okul deneyiminiz güçlü referans."),
    ("uae", "Emirates Foundation"): ("CEO Maytha Al Habsi; 'Think Science' program ekibi", "EN", "A",
        "Gençlik STEM programı 'Think Science' ile doğrudan örtüşür; Think Science Fair veya yaz programına simülatör atölyesi olarak teklif edin."),
    ("uae", "Mohammed bin Rashid Al Maktoum Knowledge Foundation"): ("Genel Müdür Jamal bin Huwaireb ofisi (info@mbrf.ae)", "EN+AR", "B",
        "Bilgi/okuma vakfı; 'Knowledge Summit' ve okul programlarında yer isteyin. Arapça sunum dosyası ekleyin."),
    ("uae", "General Civil Aviation Authority"): ("Genel Müdür Saif Al Suwaidi ofisi; Kurumsal İletişim (customercare@ / info@gcaa.gov.ae)", "EN+AR", "B",
        "Düzenleyici otorite: para değil himaye (patronage), logo kullanımı ve açılışa katılım isteyin. ICAO 'Next Generation of Aviation Professionals' temasına atıf."),
    ("uae", "Dubai Civil Aviation Authority"): ("Genel Müdür Mohammed Lengawi ofisi (iletişim formu)", "EN+AR", "B",
        "Dubai havacılık otoritesi; Dubai Airshow (Kasım 2027) gençlik/eğitim alanında ortaklık ve himaye."),
    ("uae", "Emirates Aviation University"): ("Rektör Prof. Ahmad Al Ali ofisi; Outreach / Admissions (eau.admissions@emirates.com)", "EN", "B",
        "Emirates Group'un üniversitesi: simülatör/laboratuvar mekânı, öğrenci gönüllüler ve 'kampüs günü' ortaklığı; Emirates CSR'a köprü."),
    ("uae", "UAE Space Agency"): ("Genel Müdür Salem Al Qubaisi ofisi; Space Education / Outreach (form)", "EN+AR", "B",
        "'Havacılıktan uzaya' köprüsü; Dünya Uzay Haftası (4-10 Ekim) etkinliklerine katılım teklif edin."),
    ("uae", "Federal Youth Authority"): ("Direktör Khalid Al Nuaimi ofisi; Youth Hubs yönetimi", "EN+AR", "B",
        "Youth Hub'lar hazır mekân. Gençlik İşleri Devlet Bakanı Dr. Sultan Al Neyadi astronot: havacılık/uzay ilgisi yüksek, yazıda referans verin."),
    ("uae", "Hamdan Bin Rashid"): ("Genel Sekreterlik / Eğitim Ödülleri birimi (info@ha.ae)", "EN+AR", "B",
        "BAE'nin en köklü eğitim vakfı; ödül programındaki okul ağına erişim isteyin. Arapça yazı burada önemli."),
    ("uae", "Arab Youth Center"): ("İcra Direktörlüğü (info@arabyouthcenter.org)", "EN+AR", "C",
        "Bölgesel gençlik merkezi; 'Arab Youth Pioneers' ağıyla Körfez çapında tanıtım vitrini."),
    ("uae", "Mohammed Bin Rashid Space Centre"): ("Education & Outreach ekibi (info@mbrsc.ae)", "EN", "B",
        "Okul programlarına eklemlenme; astronot programı ve 'Emirates Mars Mission' vurgusu çocuklar için çekici."),
    ("uae", "Rubu' Qarn"): ("Genel Direktörlük (info@rqsharjah.ae); Sharjah Children merkezleri", "EN+AR", "B",
        "Okul dışı merkez ağı; hafta sonu/yaz atölyeleri için ideal. Şarika hükümdar ailesinin himayesinde: protokol dili özenli olsun."),
    ("uae", "Emirates Flight Training Academy"): ("Akademi Direktörlüğü / Communications (site formu, LinkedIn)", "EN", "C",
        "Pilot akademisi; ilham ziyareti ve gönüllü eğitmen desteği. Emirates Group CSR yazısıyla birlikte gidin."),
    ("uae", "Etihad Aviation Training"): ("Head of Training / Sales (site formu)", "EN", "C",
        "Ticari eğitim merkezi; simülatör mekânı ve 'open day' ortaklığı; Etihad CSR ekibiyle koordineli."),
    # -------------------------------------------------------------- QATAR
    ("qatar", "Ministry of Education and Higher Education"): ("Uluslararası İş Birliği Dairesi Direktörü Dr. Nouf Al-Suwaidi + Okul ve Öğrenci İşleri Dairesi; Bakan Lolwah Al Khater adına resmî yazı (info@edu.gov.qa)", "AR+EN", "A",
        "Devlet okulları için tek onay makamı. Doha Eğitim Müşavirliği takdimiyle gidin; 'Qatar National Vision 2030' ve Eğitim Stratejisi'ne atıf; Arapça resmî yazı şart, İngilizce çeviri ekli."),
    ("qatar", "Qatar Foundation for Education"): ("Pre-University Education Başkanı Abeer Al Khalifa; info@qf.org.qa (basın ofisi yalnızca bilgi kopyası)", "EN", "A",
        "Education City ve Qatar Academy okulları; 'QF community programmes' çerçevesinde pilot. Kurumsal, kısa, İngilizce sunum; QF'nin kendi görsel kimliğine saygı."),
    ("qatar", "Qatar Foundation Pre-University Education"): ("Qatar Academy Doha Okul Direktörü; PUE ofisi (qataracademy@qf.org.qa)", "EN", "B",
        "Doğrudan okul: QF ön onayı alındığında en hızlı pilot burada yapılır. IB müfredatına 'STEM enrichment' olarak konumlandırın."),
    ("qatar", "Education Above All"): ("CEO Fahad Al-Sulaiti; partnerships@eaa.org.qa", "EN", "A",
        "Türkiye deprem bölgesi okul deneyiminiz EAA'nın 'education in emergencies' misyonuyla örtüşür; ROTA (Reach Out To All) ile Katar içi gençlik programı önerin."),
    ("qatar", "Silatech"): ("CEO Sabah Al-Haidoos; 'partner with us' formu", "EN", "C",
        "Gençlik istihdamı odaklı; havacılık kariyer farkındalığı açısından çerçeveleyin."),
    ("qatar", "Ministry of Sports and Youth"): ("Gençlik İşleri Müsteşar Yardımcılığı; Gençlik Merkezleri Dairesi (iletişim formu)", "AR+EN", "B",
        "Gençlik merkezleri okul dışı mekân sağlar; Arapça resmî yazı gerekir."),
    ("qatar", "Qatar Civil Aviation Authority"): ("Başkan (v.) Mohammed Al-Hajri ofisi; Halkla İlişkiler (pr@caa.gov.qa)", "AR+EN", "B",
        "Himaye ve açılış katılımı; 'Katar havacılık sektörü için gelecek nesil' söylemi. Para istemeyin."),
    ("qatar", "Qatar Aeronautical Academy"): ("Yönetim Kurulu Başkanı ofisi / Akademi Müdürü (info@qaa.edu.qa)", "EN+AR", "B",
        "Havacılık akademisi: simülatör mekânı, öğrenci mentorlar, ortak 'aviation day'."),
    ("qatar", "Qatar Airways"): ("Yalnızca çevrimiçi sponsorluk başvuru formu (Group CEO'ya doğrudan yazmayın)", "EN", "B",
        "'Community / education sponsorship' kategorisi; nakit değil ayni destek isteyin (ekipman kargosu, uçuş, mekân). Başvuru en az 3 ay önce."),
    ("qatar", "Qatar Research, Development and Innovation"): ("Genel Sekreter Omar Al-Ansari ofisi (info@qrdi.org.qa)", "EN", "C",
        "Ar-Ge konseyi; 'STEM yetenek havuzu' söylemiyle destek/duyuru ortaklığı."),
    ("qatar", "Qatar Science & Technology Park"): ("communications@qstp.org.qa", "EN", "C",
        "Teknoloji parkı; community outreach etkinlikleri ve mekân."),
    ("qatar", "Qatar Scientific Club"): ("Yönetim Kurulu Başkanı Fahad Al-Kuwari (info@qsc.org.qa)", "AR+EN", "A",
        "Gençlik bilim kulübü; en doğal yerel ortak. Ortak atölye serisi ve ekipmanın kulüpte konuşlanması teklif edin; Arapça iletişim tercih edilir."),
    ("qatar", "Hamad Bin Khalifa University"): ("Student Affairs (student.engagement@hbku.edu.qa)", "EN", "C",
        "Üniversite öğrencileri gönüllü olarak; kampüs mekânı."),
    ("qatar", "Qatar University"): ("Young Scientists Center (QUYSCworkshops@qu.edu.qa); Prof. Noora Al-Thani", "EN+AR", "B",
        "Okullara STEM atölyesi götüren mevcut program (Al Bairaq); kendi takvimlerine eklemlenmeyi isteyin."),
    ("qatar", "Qatar National Library"): ("Education & Outreach (qnlinfo@qnl.qa)", "EN", "C",
        "Çocuk programları ve etkinlik alanı."),
    ("qatar", "Qatar Museums"): ("Eğitim ekibi (education@qm.org.qa); Dadu Çocuk Müzesi (Daduschools@qm.org.qa)", "EN", "B",
        "Okul programları birimi ve Dadu ile çocuk odaklı etkinlik; müze mekânı prestij sağlar."),
    ("qatar", "Qatar Charity"): ("CEO ofisi / Uluslararası Programlar (info@qcharity.org)", "AR+EN", "C",
        "Türkiye'de aktif; deprem bölgesi okul çalışmasını birlikte yürütme fikri. Katar içi okullar için değil."),
    # -------------------------------------------------------------- SAUDI
    ("saudi", "Ministry of Education (MoE)"): ("Uluslararası İş Birliği Genel Müdürlüğü'ne (الإدارة العامة للتعاون الدولي) Bakan Yousef Al-Benyan adına resmî yazı; Tawasul portalı + Riyad Eğitim Müşavirliği kanalı", "AR", "A",
        "Yazı Arapça, hicri+miladi tarihli, imzalı ve mühürlü; İngilizce çeviri ek. Vision 2030 / İnsan Kabiliyeti Geliştirme Programı'na atıf; kız okulları için kadın eğitmen ekibini açıkça belirtin; sınav dönemleri (Aralık, Mayıs) dışında tarih önerin."),
    ("saudi", "Mawhiba"): ("Genel Sekreter ofisi; Programlar ve Ortaklıklar birimi (iletişim formu)", "AR+EN", "A",
        "Üstün yetenekli öğrenciler; yaz zenginleştirme programına havacılık atölyesi olarak girin. MoE'nin resmî ortağı: MoE yazınıza atıf yapın."),
    ("saudi", "Misk"): ("Misk Schools yönetimi + Misk Hub iletişim formu", "EN+AR", "B",
        "Kraliyet vakfı; kurumsal ve sofistike sunum. Misk Schools için doğrudan okul pilotu, Misk Hub gençlik programı için atölye."),
    ("saudi", "General Authority of Civil Aviation"): ("Resmî yazışma adresi achq@gaca.gov.sa - Başkan Abdulaziz Al-Duailej adına; Kurumsal İletişim", "AR", "B",
        "Himaye ve 'Saudi Aviation Strategy' insan kaynağı hedeflerine atıf; GACA'nın gençlik programlarına eklemlenme."),
    ("saudi", "Saudi Academy of Civil Aviation"): ("Akademi Direktörlüğü; ICAO ASTC koordinatörü", "AR+EN", "C",
        "Cidde'de mekân ve eğitmen desteği; Cidde Eğitim Ataşeliği ile birlikte."),
    ("saudi", "Prince Sultan Aviation Academy"): ("Akademi Genel Müdürlüğü (psaa.sbu@saudiairlines.com)", "EN+AR", "C",
        "Saudia'nın akademisi; Saudia CSR ile birlikte 'simülatör deneyimi günü'."),
    ("saudi", "Saudi Aviation Club"): ("Yönetim Kurulu; medya/kurumsal iletişim (media@ / info@sac.com.sa)", "AR", "B",
        "Hava sporları kulübü; gençlik havacılık günü ortaklığı ve Thumamah havaalanı mekânı."),
    ("saudi", "Saudi Space Agency"): ("İletişim formu; uzay eğitim programları birimi", "AR+EN", "C",
        "Uzay ajansı gençlik programları ('Saudi Space Academy'); havacılık-uzay köprüsü."),
    ("saudi", "Saudi Federation for Cybersecurity"): ("Drone programları birimi (info@safcsp.org.sa)", "AR+EN", "B",
        "Drone/programlama gençlik etkinlikleri düzenler; simülatörü 'drone & flight' atölyesi olarak sunun."),
    ("saudi", "Ithra"): ("Eğitim ve Gençlik Programları (iletişim formu)", "EN+AR", "B",
        "Aramco kültür merkezi; 'Ithra Youth' ve okul ziyaret programları için mekân ve bütçe imkânı yüksek."),
    # -------------------------------------------------------------- KUWAIT
    ("kuwait", "Ministry of Education (State of Kuwait)"): ("Eğitim İşleri Müsteşar Yardımcısı; Okul Etkinlikleri Genel Müdürlüğü; Bakan Sayed Jalal Al-Tabtabaei adına yazı - Kuveyt Eğitim Müşavirliği aracılığıyla", "AR", "A",
        "Bakanlık e-posta yayımlamıyor: Arapça resmî yazı Müşavirlik aracılığıyla elden/nota ile iletilmeli. Altı eğitim bölgesi ayrı bilgilendirilir; devlet okulları cinsiyete göre ayrıdır."),
    ("kuwait", "Ministry of Higher Education"): ("Kültürel İlişkiler Müsteşar Yardımcılığı", "AR", "C",
        "Okul odaklı değil; yalnızca bilgilendirme."),
    ("kuwait", "Public Authority for Applied Education"): ("Genel Müdür Dr. Hassan Al-Fajjam ofisi (iletişim formu)", "AR+EN", "C",
        "Uygulamalı eğitim kurumu; havacılık/teknoloji bölümleriyle ortak etkinlik."),
    ("kuwait", "Kuwait Foundation for the Advancement of Sciences"): ("Genel Müdür Ameenah Farhan ofisi; Bilim Kültürü Programları", "EN+AR", "A",
        "Kuveyt STEM ekosisteminin çatısı: TSCK ve Sabah Al-Ahmad Merkezi'ni yönetir; tek yazıyla üç kuruma ulaşırsınız."),
    ("kuwait", "Scientific Center"): ("Genel Müdür Musaed Al-Yassin; Eğitim Programları (info@tsck.org.kw)", "EN+AR", "A",
        "Bilim merkezi: simülatörü hafta sonu/yaz kampı etkinliği olarak teklif edin; okul gruplarını merkez kendisi getirir."),
    ("kuwait", "Sabah Al-Ahmad Center"): ("Merkez Direktörlüğü (telefon)", "AR+EN", "B",
        "Üstün yetenekli çocuklar; yaz programı içeriği."),
    ("kuwait", "Kuwait Science Club"): ("Yönetim Kurulu Başkanı Talal Al-Kharafi; kulüp irtibatı", "AR", "A",
        "FAI üyesi bilim kulübü: havacılık ve model uçak bölümü var; en doğal yerel ortak. Arapça yazışın, telefonla takip edin."),
    ("kuwait", "LOYAC"): ("Kurucu Fareah Al-Saqqaf (contact@loyac.org)", "EN", "B",
        "Gençlik STK'sı: gönüllü gençler ve okul ağı; İngilizce ve samimi kurumsal ton yeterli."),
    ("kuwait", "INJAZ Kuwait"): ("CEO ofisi (info@injaz-kuwait.org)", "EN", "C",
        "Kariyer/girişimcilik eğitimi; okul erişim ağı."),
    ("kuwait", "Directorate General of Civil Aviation"): ("Sivil Havacılık Başkanı ofisi (iletişim formu; aip@ yalnızca yönlendirme)", "AR", "B",
        "Himaye ve etkinlik açılışı; Kuveyt havacılık gençlik programlarına atıf."),
    ("kuwait", "Public Authority for Youth"): ("Genel Müdür (v.) Nasser Al-Sheikh; gençlik merkezleri", "AR", "B",
        "Gençlik merkezleri mekân sağlar; Arapça yazı."),
    ("kuwait", "Kuwait Airways"): ("Kurumsal İletişim / CSR (form)", "EN+AR", "C",
        "Havayolu CSR; kargo/ulaşım ayni desteği."),
    ("kuwait", "Sheikh Abdullah Al-Salem"): ("Eğitim Programları (info@ascckw.com)", "EN+AR", "B",
        "Bilim/uzay müzesi kompleksi; mekân ve okul gezisi entegrasyonu."),
    ("kuwait", "Kuwait Teachers Society"): ("Yönetim Kurulu (telefon / sosyal medya)", "AR", "C",
        "Öğretmenler derneği; öğretmenler üzerinden okullara duyuru."),
    # -------------------------------------------------------------- BAHRAIN
    ("bahrain", "Ministry of Education (Kingdom of Bahrain)"): ("Bakan Dr. Mohammed bin Mubarak Juma adına yazı; Öğrenci Etkinlikleri Müdürlüğü (customerservices@ + moe@moe.gov.bh)", "AR+EN", "A",
        "Küçük ülke, hızlı karar. Manama Büyükelçiliği takdimi; 'Bahrain Vision 2030' ve dijital dönüşüm vurgusu; Arapça resmî yazı + İngilizce e-posta."),
    ("bahrain", "Education and Training Quality Authority"): ("Chief Executive ofisi (info@bqa.gov.bh)", "EN", "C",
        "Denetim kurumu; yalnızca bilgilendirme."),
    ("bahrain", "Tamkeen"): ("Chief Executive Maha Mofeez ofisi (support@tamkeen.bh)", "EN", "C",
        "Fon kurumu; yerel gönüllü/eğitmen eğitimi desteği için."),
    ("bahrain", "Ministry of Youth Affairs"): ("Bakan Rawan Tawfeeqi ofisi; Gençlik Merkezleri Müdürlüğü (info@mya.gov.bh)", "AR+EN", "A",
        "Gençlik merkezleri ve Bilim Merkezi bu bakanlığa bağlı: okul dışı erişim için en hızlı kapı."),
    ("bahrain", "Bahrain Science Center"): ("Merkez Direktörlüğü (bsc@mya.gov.bh)", "EN+AR", "A",
        "Simülatör kurulumu için ideal mekân; okul gruplarını merkez getirir."),
    ("bahrain", "INJAZ Bahrain"): ("CEO ofisi (iletişim formu)", "EN", "C", "Okul ağı ve gönüllü mentorlar."),
    ("bahrain", "Civil Aviation Affairs"): ("Sivil Havacılık Müsteşarlığı (telefon)", "AR+EN", "B",
        "Himaye; Bahrain International Airshow ile bağlantı."),
    ("bahrain", "Gulf Air"): ("CSR & Sponsorship Committee (form)", "EN", "B",
        "Havayolu CSR: 'Gulf Air youth/education' etkinliği; ekipman taşıma ve mekân desteği."),
    ("bahrain", "Gulf Aviation Academy"): ("CEO Kaptan Dhaffer Al Abbasi (info@gaa.aero); Corporate Communications", "EN", "A",
        "Havacılık akademisi: simülatör mekânı + eğitmen desteği; Bahreyn'deki en hızlı havacılık ortağı."),
    ("bahrain", "Bahrain Airport Company"): ("CEO ofisi (feedback@bac.bh)", "EN", "C", "Havalimanı şirketi; mekân/PR desteği."),
    ("bahrain", "Bahrain International Airshow"): ("Organizasyon komitesi (form) - Ulaştırma Bakanlığı", "EN", "B",
        "18-20 Kasım 2026 airshow: 'Family/Education' alanında stand ve okul günü; hemen başvurun."),
    ("bahrain", "Bahrain Polytechnic"): ("CEO ofisi (ceo.office@polytechnic.bh)", "EN", "C", "Üniversite; öğrenci gönüllü ve mekân."),
    ("bahrain", "University of Bahrain"): ("Mühendislik Fakültesi Dekanı", "EN", "C", "Mekân ve öğrenci gönüllü."),
    ("bahrain", "Bahrain Society of Engineers"): ("Yönetim Kurulu (mohandis@bse.bh / conferences@)", "EN+AR", "C",
        "Mühendisler derneği; gençlik STEM etkinliklerinde ortak."),
    # -------------------------------------------------------------- OMAN
    ("oman", "Ministry of Education (Sultanate of Oman)"): ("Uluslararası İş Birliği Genel Müdürlüğü'ne hitaben moe@moe.gov.om; Bakan Dr. Madiha Al Shaibaniya adına resmî yazı", "AR+EN", "A",
        "Bakanlık önerileri bu adrese davet ediyor. Umman'da süreç yavaş ama düzenli; 'Oman Vision 2040' vurgusu; Muskat Büyükelçiliği takdimi."),
    ("oman", "Ministry of Culture, Sports and Youth"): ("Gençlik Müsteşarlığı (gov.om formu)", "AR", "B", "Gençlik merkezleri mekân."),
    ("oman", "Civil Aviation Authority"): ("Başkan Nayef Al Abri ofisi (customerservice@caa.gov.om)", "AR+EN", "B", "Himaye ve açılış katılımı."),
    ("oman", "Oman Air"): ("CSR / Oman Air Training (form)", "EN", "C", "Yeni CEO Eylül 2026'da başladı: 1-2 ay bekleyip CSR ekibine yazın."),
    ("oman", "Oman Airports"): ("CSR / Training Centre (form)", "EN", "C", "Havalimanı mekânı."),
    ("oman", "SalamAir"): ("CSR (form)", "EN", "C", "Yeni CEO Ekim 2026; sonra yazın."),
    ("oman", "Oman Aviation Academy"): ("CEO ofisi (info@omanaviation.com)", "EN", "A",
        "Havacılık akademisi: simülatör mekânı + eğitmen; Muskat ve Sohar kampüsleri."),
    ("oman", "INJAZ Oman"): ("CEO Khaula Al Harthy (telefon)", "EN", "C", "Okul ağı."),
    ("oman", "Sultan Qaboos Higher Centre"): ("Genel Sekreterlik (telefon / form)", "AR", "B",
        "Divan'a bağlı kültür-bilim merkezi: protokol dili çok özenli, Arapça yazı."),
    ("oman", "Oman Society of Astronomy"): ("Yönetim Kurulu (telefon)", "AR+EN", "C", "Astronomi derneği; gönüllü ve tanıtım ağı."),
    ("oman", "Oman Children's Museum"): ("Müze Müdürlüğü (telefon)", "AR+EN", "B", "Çocuk müzesi; hafta sonu atölyesi."),
    # -------------------------------------------------------------- TURKISH & REGIONAL
    ("turkish_regional", "Türkiye in Abu Dhabi"): ("Büyükelçi Lütfullah Göktaş (embassy.abudhabi@mfa.gov.tr)", "TR", "A",
        "BAE'de eğitim müşavirliği yok: Büyükelçilik hem takdim notası hem MoE/ADEK muhatabı bulma konusunda tek kapı. Tanıtım toplantısı isteyin."),
    ("turkish_regional", "Türkiye in Dubai"): ("Başkonsolos (consulate.dubai@mfa.gov.tr)", "TR", "A",
        "Dubai/KHDA ve Türk iş dünyası (TBC Dubai) için; KHDA'ya takdim ve Türk okul/veli ağı."),
    ("turkish_regional", "Türkiye in Doha"): ("Büyükelçi (yeni atanan Yakup Caymazoğlu) / Maslahatgüzar (embassy.doha@mfa.gov.tr)", "TR", "A",
        "Büyükelçi değişimi Ağustos 2026: yazıyı makama (Büyükelçilik) yazın, Eğitim Müşavirliği'ne kopyalayın."),
    ("turkish_regional", "Türkiye in Riyadh"): ("Büyükelçi Prof. Dr. Emrullah İşler; Eğitim Müşavirliği (embassy.riyadh@mfa.gov.tr)", "TR", "A",
        "Suudi MoE için nota kanalı; Riyad'daki Türk okulu (Maarif) pilot mekân olabilir."),
    ("turkish_regional", "Türkiye in Jeddah"): ("Başkonsolos Mustafa Ünal; Eğitim Ataşeliği (consulate.jeddah@mfa.gov.tr)", "TR", "A",
        "Cidde/Mekke bölgesi eğitim müdürlüğü ve SACA/Saudia için."),
    ("turkish_regional", "Türkiye in Kuwait"): ("Büyükelçi (yeni atanan Can Oğuz); Eğitim Müşavirliği (embassy.kuwait@mfa.gov.tr)", "TR", "A",
        "Kuveyt MoE e-posta yayımlamadığı için yazınızı Müşavirlik elden iletir."),
    ("turkish_regional", "Türkiye in Manama"): ("Büyükelçi Dr. Ayşe Hilal Sayan Koytak (embassy.manama@mfa.gov.tr)", "TR", "A",
        "Bahreyn MoE ve Gençlik Bakanlığı için takdim; YEE Manama koordinatörlüğü ile birlikte."),
    ("turkish_regional", "Türkiye in Muscat"): ("Büyükelçi Prof. Dr. Muhammet Hekimoğlu (embassy.muscat@mfa.gov.tr)", "TR", "A",
        "Umman MoE için takdim; eğitim müşavirliği yok, doğrudan Büyükelçilik."),
    ("turkish_regional", "Turkish Embassy in Riyadh (Ministry"): ("Eğitim Müşaviri (riyad@meb.gov.tr)", "TR", "A",
        "MEB'in Suudi Arabistan temsilcisi; MoE ile mevcut protokol kanalını kullanır. Önce burayı arayın."),
    ("turkish_regional", "Jeddah (Ministry"): ("Eğitim Ataşesi (cidde@meb.gov.tr)", "TR", "A", "Cidde bölge eğitim müdürlüğü ile temas."),
    ("turkish_regional", "Turkish Embassy in Kuwait (Ministry"): ("Eğitim Müşaviri (iletişim sayfası; X: @KuveytEM)", "TR", "A", "Kuveyt MoE'ye yazınızı elden iletir."),
    ("turkish_regional", "Turkish Embassy in Doha (Ministry"): ("Eğitim Müşaviri (doha@meb.gov.tr)", "TR", "A", "Katar MOEHE'ye takdim; Türk okulu ile pilot."),
    ("turkish_regional", "Directorate General for European Union"): ("Genel Müdürlük; Yurt Dışı Teşkilatı Daire Başkanlığı (abdigm.meb.gov.tr iletişim)", "TR", "A",
        "MEB'in yurt dışı eğitim iş birliği birimi: 'yurt dışında eğitim faaliyeti' bilgilendirmesi ve destek/takdim yazısı isteyin; müşavirliklere talimat bu birimden gider."),
    ("turkish_regional", "Turkish Maarif Foundation"): ("Genel Müdürlük / Yurt Dışı Okullar (iletisim@turkiyemaarif.org)", "TR", "B",
        "Körfez'deki Maarif okulları (Suudi Arabistan) ilk pilot mekân ve yerel referans olabilir."),
    ("turkish_regional", "Yunus Emre Institute - Headquarters"): ("Başkanlık; Yurt Dışı Merkezler (iletisim@yee.org.tr)", "TR", "B",
        "Doha ve Manama merkezleri için merkezden yönlendirme isteyin."),
    ("turkish_regional", "Yunus Emre Institute - Doha"): ("Merkez Müdürü (doha@yee.org.tr)", "TR", "B", "Doha'da mekân, tanıtım ve yerel ilişki ağı."),
    ("turkish_regional", "Yunus Emre Institute - Manama"): ("Koordinatör Serdar Yörüsün", "TR", "B", "Bahreyn'de mekân ve yerel ağ."),
    ("turkish_regional", "TİKA"): ("Başkanlık; Orta Doğu ve Afrika Dairesi", "TR", "C",
        "Körfez'de ofisi yok; proje bazlı malzeme/lojistik desteği için başvuru."),
    ("turkish_regional", "Arab Bureau of Education"): ("Genel Müdür Dr. Mohammed Al-Muqbil'e Arapça resmî yazı (abegs.org/en/contact-us)", "AR", "B",
        "Altı Körfez bakanlığını koordine eder: 'Körfez çapında ortak okul programı' teklifi; bakanlıklara gönderdiğiniz yazıların kopyasını ekleyin."),
    ("turkish_regional", "ICESCO"): ("Eğitim Sektörü Direktörlüğü (contact@icesco.org)", "AR+EN", "C",
        "Türkiye üyedir; 'ICESCO himayesinde' etiketi Arap kurumlarında ağırlık katar."),
    ("turkish_regional", "ALECSO"): ("Eğitim Dairesi (iletişim formu)", "AR", "C", "Arap Birliği eğitim örgütü; himaye/duyuru."),
    ("turkish_regional", "UNESCO Regional Office"): ("Eğitim Programı Uzmanı (doha@unesco.org)", "EN", "B",
        "UNESCO Doha ofisi altı Körfez ülkesinden sorumlu; STEM/çocuk programında UNESCO ortaklığı kapı açar."),
}


def approach_for(key, inst):
    for (k, sub), v in APPROACH.items():
        if k == key and sub.lower() in inst["name_en"].lower():
            return v
    return None


# ====================================================================== build
def build():
    data = load_data()
    keys = [k for k in COUNTRY_ORDER if k in data]
    doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm, topMargin=1.5 * cm, bottomMargin=1.8 * cm,
                            title="Uçuş Saati — Körfez Ülkeleri Yazışma ve Yaklaşım Rehberi", author="Uçuş Saati iş birliği çalışması")
    W = A4[0] - doc.leftMargin - doc.rightMargin
    st = []

    # ---------------------------------------------------------------- cover
    st += [Spacer(1, 4.5 * cm), Paragraph("Körfez Ülkeleri", S["title"]), Paragraph("Yazışma ve Yaklaşım Rehberi", S["title"]), Spacer(1, 0.6 * cm),
           Paragraph("Uçuş Saati (ucussaati.org) için: eğitim bakanlıkları, eğitim otoriteleri, vakıflar, gençlik kurumları, havacılık otoriteleri ve "
                     "Türk temsilciliklerine nasıl yazılır, mailde nelere dikkat edilir, Arapça mı İngilizce mi yazılır, kurum kurum yaklaşım ve hazır şablonlar",
                     S["subtitle"]), Spacer(1, 1.2 * cm),
           box("<b>Bu rehber, 4 Eylül 2026 tarihli 'İletişim Rehberi' PDF'inin tamamlayıcısıdır.</b> İletişim bilgileri (e-posta, telefon, adres, kaynak bağlantıları) "
               "orada; bu dokümanda ise <b>nasıl</b> yazılacağı vardır: dil kararı, protokol, unvanlar, zamanlama, kurum türüne göre oyun planı, 109 kurumun her biri "
               "için tek satırlık yaklaşım notu ve Arapça / İngilizce / Türkçe şablonlar."),
           Spacer(1, 0.8 * cm), Paragraph("Hazırlanma tarihi: %s" % TODAY, S["subtitle"]), PageBreak()]

    # ---------------------------------------------------------------- 1. golden rules
    st.append(Paragraph("1. Özet: 10 Altın Kural", S["h1"]))
    st.append(Paragraph("Körfez'de resmî kurumlarla yazışmanın mantığı Türkiye'dekinden farklı değil ama daha hiyerarşik, daha protokol odaklı ve daha "
                        "ilişki temellidir. Aşağıdaki on kural, rehberin geri kalanının özetidir.", S["body"]))
    st.append(Spacer(1, 4))
    rules = [
        "<b>Devlet-devlet kapısı önce.</b> Bir bakanlığa 'soğuk' mail atmayın; önce ilgili T.C. Büyükelçiliği / Eğitim Müşavirliği'nden takdim yazısı (nota) alın ve bunu ekleyin. Körfez'de yabancı bir STK'nın bakanlıkla doğrudan iş yapması istisnadır; elçilik referansı olan bir STK ise 'devlet misafiri' muamelesi görür.",
        "<b>Kuruma ve unvana yazın, kişiye değil.</b> Muhatap 'Uluslararası İş Birliği Genel Müdürlüğü' veya 'Sayın Genel Müdür'dür; kişi adı biliniyorsa unvan + ad. Bakanlara yazılan mektup Bakan Ofisi'ne gider, yanıt ilgili genel müdürlükten gelir; bu normaldir.",
        "<b>İki dilli paket.</b> E-posta gövdesi İngilizce (kısa) + altında Arapça özet paragrafı; ek olarak imzalı-mühürlü <b>Arapça resmî yazı (خطاب)</b> PDF'i ve İngilizce çevirisi. Suudi Arabistan, Kuveyt ve Umman bakanlıklarında Arapça asıl dil; vakıflar ve emirlik otoritelerinde İngilizce yeterli (bkz. Bölüm 2).",
        "<b>Tek ve net talep.</b> Her yazıda tek şey isteyin: 'ön onay (موافقة مبدئية) + 3-5 pilot okul + tarih aralığı + bir irtibat kişisi'. Para, sponsorluk, MoU istemeyin; bunlar ilk pilotun ardından gelir.",
        "<b>'Ücretsiz' değil, 'Bakanlığa maliyet yok'.</b> Körfez'de 'bedava' değer algısını düşürür. 'Tamamen gönüllü finanse edilen, Bakanlığa hiçbir maliyet getirmeyen, ortak markalı bir sosyal sorumluluk programı' deyin; ev sahibi kurumu 'stratejik ortak / ev sahibi ortak' olarak konumlandırın.",
        "<b>Ulusal vizyona bağlayın.</b> Saudi Vision 2030, Qatar National Vision 2030, Bahrain Vision 2030, UAE Centennial 2071 / We the UAE 2031, Kuwait Vision 2035, Oman Vision 2040 ve ulusal havacılık-uzay stratejileri. Bir cümle yeter; okuyan bürokrat için yazıyı 'içeriden' hale getirir.",
        "<b>Güven paketini baştan verin.</b> Çocuk koruma politikası, gönüllülerin adli sicil belgesi, sigorta, simülatörün teknik-elektrik güvenlik özeti, Türkiye'den referans mektupları (okul müdürü, il millî eğitim, valilik) ve fotoğraf-izin protokolü. Bunlar sorulmadan önce verildiğinde süreç haftalar kazanır.",
        "<b>Cinsiyet ayrımına hazır olduğunuzu söyleyin.</b> Suudi Arabistan, Kuveyt, Katar ve Bahreyn devlet okulları kız-erkek ayrıdır; kız okullarına kadın eğitmen gerekir. Uçuş Saati'nin güçlü kadın gönüllü kadrosu burada gerçek bir avantajdır; açıkça yazın.",
        "<b>Kısa mail, güçlü ekler, kurumsal kimlik.</b> Gövde en fazla 200 kelime; 3-4 PDF ek; kurumsal adresten (contact@ucussaati.org) gönderim; imzada ad, unvan, telefon (WhatsApp), web sitesi ve kurum logosu. Toplu (BCC) gönderim ve genel 'Dear Sir/Madam' yok.",
        "<b>Sabır ve telefon.</b> Bakanlıklardan yanıt 3-8 hafta sürebilir. 7 iş günü sonra Arapça bilen biri telefonla 'yazımız ulaştı mı, hangi birime havale edildi' diye sorar; 14. gün kısa hatırlatma maili; 21. gün Büyükelçilik/Müşavirlik nezdinde takip. Karar çoğu zaman ilk yüz yüze veya çevrim içi toplantıda şekillenir; toplantıyı isteyin.",
    ]
    for i, r in enumerate(rules, 1):
        st.append(Paragraph("<b>%d.</b> %s" % (i, r), S["bullet"]))
    st.append(PageBreak())

    # ---------------------------------------------------------------- 2. language decision
    st.append(Paragraph("2. Dil Kararı: Arapça mı, İngilizce mi?", S["h1"]))
    st.append(Paragraph("<b>Kısa cevap: Evet, Arapça yazın; ama tek başına değil, iki dilli.</b> Körfez bakanlıklarının resmî yazışma dili Arapçadır ve gelen "
                        "evrak Arapça kayıt sisteminden (الاتصالات الإدارية) geçer; İngilizce bir e-posta çoğu bakanlıkta 'çeviri bekleyen evrak' olur. Öte yandan "
                        "karar vericilerin ve vakıf/otorite kadrolarının büyük kısmı İngilizceyi profesyonel dil olarak kullanır. Bu yüzden en yüksek yanıt oranını "
                        "veren format şudur:", S["body"]))
    st.append(Spacer(1, 4))
    st.append(box("<b>Önerilen format ('iki dilli paket'):</b> (1) E-posta konusu İngilizce + Arapça; (2) gövde: 120-180 kelimelik İngilizce metin, altında 4-5 cümlelik "
                  "Arapça özet (Şablon 9); (3) ekler: <b>Arapça resmî yazı</b> (antetli, tarihli, imzalı, mühürlü PDF - Şablon 3) + İngilizce çevirisi + tanıtım "
                  "broşürü (EN+AR) + Büyükelçilik takdim yazısı. Suudi Arabistan, Kuveyt ve Umman bakanlıklarında sırayı ters çevirin: Arapça gövde önce, İngilizce altta."))
    st.append(Spacer(1, 8))
    st.append(Paragraph("Neden iki dil?", S["h2"]))
    st += bullets([
        "<b>Yasal/kurumsal zorunluluk:</b> Suudi Arabistan'da kamu kurumlarının yazışma dili Arapçadır (Arapça dil politikası); Katar'da 2019 tarihli Arapça Dilini Koruma Kanunu resmî iletişimin Arapça olmasını şart koşar; Kuveyt ve Umman bakanlıkları fiilen yalnızca Arapça evrak işler. BAE ve Bahreyn bu konuda en esnek ülkelerdir.",
        "<b>Saygı ve ciddiyet sinyali:</b> Arapça yazı, 'bu kurum bize gerçekten emek verdi' mesajı verir; özellikle bakan ofisleri ve kraliyet vakıflarında (Misk, Rubu' Qarn, Sultan Qaboos Merkezi) fark yaratır.",
        "<b>Operasyonel gerçek:</b> Yanıt İngilizce gelse bile havale ve iç yazışma Arapçadır. Arapça özet, evrakın doğru birime hızlı havale edilmesini sağlar.",
        "<b>Ama kötü Arapça, İngilizceden daha zararlıdır.</b> Makine çevirisi hatalı hitap ve yanlış unvan üretir; bu ciddiyetsizlik olarak okunur. Kural: Arapça metni mutlaka anadili Arapça olan biri (Türkiye'deki Arap öğrenci/akademisyen, Suriyeli/Iraklı gönüllü, yeminli tercüman) son okusun; resmî yazıda Modern Standart Arapça (فصحى) ve resmî kayıt kullanılsın. Bu rehberdeki şablonlar bu kayıtta yazıldı, yine de kontrol ettirin.",
        "<b>Telefon takibi Arapça olmalı:</b> Bakanlık santrallerinde ve evrak birimlerinde İngilizce zayıftır; ekipte Arapça konuşan bir 'takipçi' olması yanıt süresini yarıya indirir.",
    ])
    st.append(Spacer(1, 8))
    st.append(Paragraph("Ülke ve kurum türüne göre dil matrisi", S["h2"]))
    rows = [
        ["Suudi Arabistan", "Bakanlık, GACA, eğitim müdürlükleri: <b>Arapça asıl</b> + İngilizce çeviri", "Mawhiba, Misk, Ithra, SAFCSP: İngilizce gövde + Arapça yazı ekli", "Akademiler (SACA, PSAA), Saudia CSR: İngilizce yeterli"],
        ["Kuveyt", "MoE, DGCA, PAY: <b>Arapça asıl</b>; yazı Müşavirlik eliyle", "KFAS, TSCK, SACGC: İngilizce gövde + Arapça özet", "LOYAC, INJAZ: İngilizce"],
        ["Umman", "MoE, MCSY, SQHCCS: <b>Arapça asıl</b> + İngilizce", "CAA, Oman Air, Oman Airports: İngilizce + Arapça yazı", "Oman Aviation Academy, INJAZ: İngilizce"],
        ["Katar", "MOEHE, MSY, QCAA: Arapça resmî yazı + İngilizce gövde", "QF, EAA, QRDI, QSTP, QM, QNL: İngilizce", "Qatar Scientific Club: Arapça tercih; Qatar Airways: form (İngilizce)"],
        ["Bahreyn", "MoE, Gençlik Bakanlığı, CAA: Arapça yazı + İngilizce gövde", "BQA, Tamkeen, Bilim Merkezi: İngilizce", "GAA, Gulf Air, BAC, BIAS, üniversiteler: İngilizce"],
        ["BAE", "MoE, ESE, GCAA, DCAA, UAESA, FYA: İngilizce gövde + Arapça yazı ekli (ağırlık katar)", "KHDA, ADEK, SPEA, Dubai Cares, Emirates Foundation: İngilizce", "MBRF, Hamdan Vakfı, Rubu' Qarn, Arab Youth Center: İngilizce + Arapça özet"],
        ["Bölgesel", "ABEGS, ALECSO: <b>Arapça</b>", "ICESCO: Arapça veya İngilizce (Fransızca da resmî)", "UNESCO Doha: İngilizce"],
        ["Türk kurumları", "Büyükelçilik, Müşavirlik, MEB ABDİGM, Maarif, YEE, TİKA: <b>Türkçe resmî yazı</b>", "", "Elçiliğe göndereceğiniz Arapça/İngilizce bakanlık yazısının taslağını da ekleyin; düzeltebilirler"],
    ]
    st.append(simple_table(["Ülke / grup", "Bakanlık ve devlet otoriteleri", "Vakıflar, gençlik ve bilim kurumları", "Havacılık kurumları, üniversiteler, STK'lar"],
                           rows, [2.6 * cm, 5.4 * cm, 5.0 * cm, W - 13.0 * cm]))
    st.append(Spacer(1, 8))
    st.append(Paragraph("Arapça yazıda teknik ayrıntılar", S["h2"]))
    st += bullets([
        "Yön: Arapça metin sağdan sola; e-posta istemcisinde paragraf hizasını sağa alın (Outlook/Gmail 'right-to-left' düğmesi). PDF'te Arapça metni Word/LibreOffice ile hazırlayın; bu rehberdeki Arapça bloklar kopyalanabilir.",
        "Tarih: Suudi Arabistan'da resmî yazılarda hicri tarih esas, miladi 'الموافق' ile eklenir (örnek: 23/3/1448هـ الموافق 5/9/2026م). Diğer ülkelerde miladi yeterli; hicri eklemek zarar vermez. Hicri tarihi güncel takvimden kontrol edin.",
        "Sayılar: Doğu Arap rakamları (٠١٢٣) Körfez'de yaygın ama Batı rakamları (0123) resmî yazılarda kabul görür; tutarlı olun.",
        "İsimler: Türkçe özel adları Arapça harflerle yazarken standart transkripsiyon kullanın (Uçuş Saati = ساعة طيران; Türkiye = تركيا / الجمهورية التركية). Kurum adını hem Arapça hem Latin harflerle verin.",
        "Konu satırı: Arapça konu satırları bazı e-posta sistemlerinde bozulabilir; konuyu 'İngilizce | Arapça' şeklinde yazın (Şablon 8).",
    ])
    st.append(PageBreak())

    # ---------------------------------------------------------------- 3. anatomy of the e-mail
    st.append(Paragraph("3. Mailde Nelere Dikkat Etmeli", S["h1"]))
    st.append(Paragraph("3.1 Gönderim öncesi kimlik ve altyapı", S["h2"]))
    st += bullets([
        "<b>Gönderen adresi:</b> yalnızca kurumsal alan adı (contact@ucussaati.org veya ad.soyad@ucussaati.org). Gmail/Hotmail adresleri Körfez'de kamu kurumlarınca spam veya bireysel talep olarak okunur. SPF/DKIM kaydınızın çalıştığını bir test gönderimiyle doğrulayın; .gov.sa ve .gov.kw sunucuları sıkı filtreler.",
        "<b>Gönderen adı:</b> 'Uçuş Saati | Flight Hours Initiative' gibi kurum adı + kişi adı. İmza: ad, unvan (İngilizce ve Arapça: مدير المبادرة vb.), telefon (+90, WhatsApp'ta aktif), web sitesi, LinkedIn, logo.",
        "<b>Web sitesi ve LinkedIn:</b> Yazıyı alan yetkili ilk iş sizi arar. ucussaati.org'da İngilizce (mümkünse Arapça) bir 'About / Partners / Impact' sayfası, ekip fotoğrafları, rakamlar (ulaşılan öğrenci, okul, il) ve basın haberleri hazır olsun.",
        "<b>Ekler:</b> en fazla 4 PDF, toplam 8 MB altı; dosya adları İngilizce ve açıklayıcı (UcusSaati_Brochure_EN-AR.pdf, UcusSaati_Official_Letter_AR.pdf, Embassy_Letter.pdf, Safeguarding_Policy.pdf). Video için bağlantı verin, dosya eklemeyin.",
    ])
    st.append(Paragraph("3.2 Konu satırı ve hitap", S["h2"]))
    st += bullets([
        "Konu satırı: ne + kim + 'maliyet yok' + ülke. Örnek: <i>Proposal: free aviation-education workshops for schools in Qatar — Uçuş Saati (Türkiye) | مقترح تعاون: ورش تعليمية في مجال الطيران لطلاب المدارس</i>. 'Urgent', 'Re:' gibi hileler kullanmayın.",
        "Hitap İngilizce: <i>Your Excellency</i> (bakan, müsteşar, büyükelçi), <i>Dear Dr./Eng./Captain [Soyad]</i> (unvan kullanımı Körfez'de çok önemlidir), kurum adına yazıyorsanız <i>Dear Director of International Cooperation</i>. Kadın yöneticilere <i>Dear Ms./Dr. [Ad Soyad]</i>; 'Mrs.' kullanmayın.",
        "Hitap Arapça: bakanlara <b>معالي</b>, müsteşar/genel müdür/büyükelçi/CEO'lara <b>سعادة</b>, hanedan üyelerine <b>صاحب/صاحبة السمو</b>; ardından <b>المحترم/المحترمة</b>. Ayrıntılı sözlük aşağıda (3.5).",
        "Şeyh unvanı: kişi adında 'Sheikh/Sheikha' varsa asla atlamayın (Sheikha Hind bint Hamad Al Thani, Sheikh Hamad bin Khalifa bin Ahmed Al Thani). 'bin/bint' zincirini kısaltmayın; soyadı 'Al Thani', 'Al Maktoum', 'Al Khalifa', 'Al Said' hanedan adıdır.",
    ])
    st.append(Paragraph("3.3 Gövde: 5 paragraf, 200 kelime", S["h2"]))
    st += bullets([
        "<b>1) Kim ve neden yazıyoruz</b> (2 cümle): kurum, statü (gönüllü, kâr amacı gütmeyen), neyi teklif ettiğiniz, elçilik referansı.",
        "<b>2) Ne yapıyoruz ve kanıt</b> (3 cümle): taşınabilir simülatör + atölye formatı; rakamlar (öğrenci, okul, il, gönüllü sayısı, kadın gönüllü oranı); deprem bölgesi okullarındaki çalışma; bir cümle etki (öğrenci geri bildirimi/ölçüm).",
        "<b>3) Teklif</b> (3 cümle): '[Ülke]'de [dönem] içinde 3-5 okulda, her okulda 1 gün, günde ~120 öğrenci' gibi somut pilot; kimin neyi karşıladığı: 'ekipman, eğitmen, içerik ve seyahat bizde; Bakanlıktan onay, okul seçimi, salon + elektrik + (varsa) şehir içi ulaşım'.",
        "<b>4) Ulusal bağlam ve güven</b> (2 cümle): ulusal vizyon/strateji cümlesi; çocuk koruma, sigorta, kadın eğitmen, Arapça konuşan ekip üyesi.",
        "<b>5) Tek talep + kapanış</b> (2 cümle): '15 dakikalık çevrim içi tanıtım toplantısı ve doğru birime yönlendirme'; teşekkür; imza. Ekleri tek satırda listeleyin.",
    ])
    st.append(Paragraph("3.4 Yapılmaması gerekenler", S["h2"]))
    st += bullets([
        "Aynı maili birden fazla kuruma <b>toplu</b> göndermek, CC'de rakip kurumları göstermek, 'Dear Sir/Madam' ile başlamak.",
        "Para, sponsorluk, uçak bileti, otel istemek (ilk yazıda). Ayni destek isteği ancak havayolu/CSR formlarında ve açıkça 'in-kind' diye.",
        "Siyaset, din, bölgesel meseleler, Türkiye-ülke ilişkilerinin siyasi yönü. Türk-Arap dostluğu ve ortak tarih vurgusu bir cümle olabilir, fazlası değil.",
        "Abartılı vaat ('pilot yetiştiriyoruz', 'geleceğin havacılarını seçiyoruz'). Doğru çerçeve: <i>farkındalık, ilham, STEM'e ilgi</i>.",
        "Çocuk fotoğrafı ve okul adı içeren görselleri izinsiz paylaşmak. Ekteki fotoğraflar izinli olsun; Körfez'de çocukların görüntüsü çok hassas bir konudur; program sırasında da veli izni olmayan çekim yapılmayacağını yazın.",
        "Cuma günü mail atmak, Ramazan'ın son 10 günü ve bayram haftası göndermek, gece yarısı göndermek (yerel saatle Pazartesi-Çarşamba 09:00-11:00 idealdir).",
        "Takipte agresiflik: 7 iş günü geçmeden ikinci mail yok; 'Did you see my email?' yerine yeni bir bilgi ekleyerek yazın (yeni referans, tarih önerisi, kısa video).",
    ])
    st.append(Spacer(1, 6))
    st.append(Paragraph("3.5 Arapça unvan ve kalıp sözlüğü", S["h2"]))
    gl = [
        ("معالي", "Ma'âlî", "Ekselansları (bakan düzeyi)", "معالي الوزير / معالي الدكتورة ... - bakanlara; İngilizce 'H.E.' karşılığı"),
        ("سعادة", "Sa'âdat", "Sayın / Ekselans (müsteşar, genel müdür, büyükelçi, CEO)", "سعادة المدير العام / سعادة السفير / سعادة الرئيس التنفيذي"),
        ("صاحب / صاحبة السمو", "Sâhib(at) es-Sumuvv", "Yüksek Hazretleri (hanedan)", "Şeyha Moza (صاحبة السمو), BAE-Katar-Kuveyt hanedanı; Bahreyn veliaht: صاحب السمو الملكي; Umman veliaht: صاحب السمو السيد; Suudi prensler: صاحب السمو الملكي الأمير"),
        ("الشيخ / الشيخة", "eş-Şeyh / eş-Şeyha", "Şeyh / Şeyha", "Hanedan ve ileri gelenler; unvanla birlikte: معالي الشيخ حمد بن خليفة"),
        ("الدكتور/ة · المهندس/ة · الكابتن", "ed-Duktûr, el-Muhendis, el-Kabten", "Dr. · Müh. · Kaptan (pilot)", "Körfez'de akademik/mesleki unvan isimden önce mutlaka kullanılır: سعادة الدكتورة، سعادة المهندس، الكابتن ظافر"),
        ("المحترم / المحترمة", "el-Muhterem(e)", "Sayın (ismin ardından)", "سعادة المدير العام ... المحترم"),
        ("السلام عليكم ورحمة الله وبركاته", "es-Selâmu aleykum ve rahmetullâhi ve berekâtuh", "Selamlama", "Resmî yazı ve e-posta açılışı; Türkiye'den gelen yazıda doğal ve iyi karşılanır"),
        ("تحية طيبة وبعد،", "Tahiyye tayyibe ve ba'd", "İyi dileklerle, konuya gelince", "Açılış formülü; selamdan sonra veya tek başına"),
        ("نتشرف بأن نرفع لمعاليكم / نتقدم إلى سعادتكم", "Neteşerrefu bi-en nerfe'a li-ma'âlîkum", "Ekselanslarına arz etmekten şeref duyarız", "Talep giriş kalıbı"),
        ("دون أي مقابل مالي / بدون أي تكلفة على الوزارة", "dûne eyyi mukâbil mâlî", "Hiçbir ücret karşılığı olmadan / Bakanlığa maliyet olmadan", "'Ücretsiz' (مجاناً) yerine bunu kullanın"),
        ("مبادرة تطوعية غير ربحية", "mübâdere tatavvu'iyye gayr ribhiyye", "Gönüllü, kâr amacı gütmeyen girişim", "Kurum tanımı"),
        ("محاكي طيران متنقل · ورشة عمل تعريفية", "muhâkî tayarân mutenakkil · verşet 'amel ta'rîfiyye", "Taşınabilir uçuş simülatörü · tanıtım atölyesi", "Program tanımı"),
        ("الإدارة العامة للتعاون الدولي · إدارة الأنشطة الطلابية", "el-idâre el-'âmme li-t-te'âvun ed-duvelî", "Uluslararası İş Birliği Genel Müdürlüğü · Öğrenci Etkinlikleri Müdürlüğü", "Muhatap birimler"),
        ("خطاب تعريف / خطاب دعم · موافقة مبدئية · مذكرة تفاهم", "hitâb ta'rîf · muvâfaka mebde'iyye · muzekkiret tefâhum", "Takdim/destek yazısı · ön onay · mutabakat zaptı", "Süreç terimleri"),
        ("مرفق طيّه", "murfak tayyeh", "Ekte sunulmuştur", "Ekler cümlesi"),
        ("وتفضلوا بقبول فائق الاحترام والتقدير", "ve tefaddalû bi-kabûl fâik el-ihtirâm ve-t-takdîr", "Üstün saygılarımızı kabul buyurun", "Kapanış; bakanlara: وتفضلوا معاليكم..."),
    ]
    grows = []
    for a, oku, tr_, use in gl:
        grows.append([ar(a, S_AR_SM, width=4.3 * cm), Paragraph(esc(oku), S_CELL), Paragraph(esc(tr_), S_CELL), Paragraph(esc(use), S_CELL)])
    st.append(simple_table(["Arapça", "Okunuş", "Türkçesi", "Kullanım"], grows, [4.7 * cm, 3.3 * cm, 4.0 * cm, W - 12.0 * cm]))
    st.append(PageBreak())

    # ---------------------------------------------------------------- 4. timing
    st.append(Paragraph("4. Zamanlama: Ne Zaman Yazılır, Ne Zaman Yapılır", S["h1"]))
    trows = [
        ["Hafta sonu", "BAE: Cumartesi-Pazar. Suudi Arabistan, Katar, Kuveyt, Bahreyn, Umman: Cuma-Cumartesi. Mail için en iyi zaman: Pazartesi-Çarşamba, yerel saat 09:00-11:00 (Türkiye ile fark: Körfez +0/+1 saat)."],
        ["Okul yılı 2026-27", "Suudi Arabistan: 23 Ağustos 2026 - Haziran 2027 (3 dönem). BAE, Katar, Bahreyn, Kuveyt, Umman: Eylül 2026 başı - Haziran 2027. Etkinlik için en uygun pencereler: <b>5 Ekim - 26 Kasım 2026</b>, <b>17 Ocak - 4 Şubat 2027</b>, <b>21 Mart - 6 Mayıs 2027</b>."],
        ["Sınav dönemleri", "Aralık ortası - Ocak başı ve Mayıs - Haziran: okullar kapalı kapı. Bu dönemlere etkinlik önermeyin; yazı yazılabilir ama yanıt yavaştır."],
        ["Ramazan 2027", "Yaklaşık 8 Şubat - 9 Mart 2027 (hilale göre ±1 gün). Okul saatleri kısalır, kamu mesaisi 5 saate iner, yanıtlar çok yavaşlar; son 10 gün ve Ramazan Bayramı (~10-13 Mart 2027) haftasında mail göndermeyin. Ramazan'dan 3 hafta önce gönderilen yazı bayram sonrasına kalır; buna göre planlayın."],
        ["Kurban Bayramı 2027", "Yaklaşık 16-19 Mayıs 2027; öncesinde Hac dönemi (Suudi Arabistan'da kamu yavaş)."],
        ["Ulusal günler", "Suudi 23 Eylül; Umman 18 Kasım; BAE 2-3 Aralık; Bahreyn 16-17 Aralık; Katar 18 Aralık; Kuveyt 25-26 Şubat. Tatil haftasında yazışma yavaş; ama Ulusal Gün haftası okullarda etkinlik dönemidir: 'Ulusal Gün'e özel havacılık günü' teklifi ilgi çeker (Suudi Ulusal Günü'nde hava gösterileri gelenektir)."],
        ["Yaz", "Temmuz-Ağustos: okullar kapalı, yöneticiler izinde, kamu 'yaz mesaisi'. Bu dönemde yalnızca vakıf/bilim merkezi yaz programları için yazın."],
        ["Yanıt süreleri", "Bakanlıklar 3-8 hafta (havale + birim değerlendirmesi + Bakan Ofisi onayı); emirlik otoriteleri 2-4 hafta; vakıflar ve bilim merkezleri 1-3 hafta; havayolu CSR formları 4-8 hafta; Büyükelçilikler 1-2 hafta."],
        ["Takip planı", "T+7 iş günü: Arapça telefon ('yazımız ulaştı mı, hangi birime havale edildi, kimi arayabiliriz'). T+14: kısa hatırlatma maili + yeni bir bilgi (referans, video, tarih). T+21: Büyükelçilik/Müşavirlik'ten sorma. T+30: ilgili genel müdürlüğe doğrudan yazı (elçilik bilgisiyle). T+45: alternatif kapı (vakıf/bilim merkezi üzerinden). Sosyal medya DM'i kullanmayın; LinkedIn'den yalnızca bağlantı isteği + kısa not."],
        ["Etkinlik gününde", "Namaz vakitlerine göre ara verin (öğle/ikindi); Cuma'ya etkinlik koymayın; kız/erkek okulu için eğitmen cinsiyetini eşleştirin; kıyafet resmî ve muhafazakâr (kadınlar için uzun kollu/dizaltı, Suudi Arabistan'da abaya zorunlu değil ama saygı görür); ev sahibi bayrağı ve Türk bayrağı birlikte, ev sahibi bayrağı protokol tarafında; okul müdürüne küçük bir hediye (kitap/plaket) adettir."],
    ]
    st.append(simple_table(["Konu", "Ne yapmalı"], [[Paragraph("<b>%s</b>" % a, S_CELL), Paragraph(b, S_CELL)] for a, b in trows], [3.2 * cm, W - 3.2 * cm]))
    st.append(PageBreak())

    # ---------------------------------------------------------------- 5. playbooks by type
    st.append(Paragraph("5. Kurum Türüne Göre Oyun Planı", S["h1"]))
    st.append(Paragraph("Her kurum türü için: hedef, kime yazılır, hangi dilde, mesajın omurgası, ne istenir / ne istenmez, ekler ve tuzaklar.", S["body"]))
    pb = [
        ("5.1 Eğitim bakanlıkları (MoE / MOEHE)", [
            "<b>Hedef:</b> devlet okullarında pilot için yazılı ön onay ve okul listesi. Bakanlık olmadan devlet okuluna girilmez.",
            "<b>Kime:</b> Bakan adına, 'Uluslararası İş Birliği Genel Müdürlüğü'ne (kopya: Okul/Öğrenci Etkinlikleri Müdürlüğü). Yazı Bakan Ofisi'ne kayıtlanır, havale edilir.",
            "<b>Dil:</b> Arapça resmî yazı (imzalı, mühürlü, antetli) + İngilizce çeviri; e-posta gövdesi iki dilli. Suudi/Kuveyt/Umman: Arapça asıl.",
            "<b>Omurga:</b> elçilik referansı → kurum ve kanıtlar → somut pilot (okul sayısı, gün, öğrenci) → 'Bakanlığa maliyet yok, biz karşılıyoruz' → ulusal vizyon → güven paketi → tek talep (ön onay + toplantı).",
            "<b>İsteyin:</b> ön onay, okul seçimi, irtibat kişisi, salon/elektrik. <b>İstemeyin:</b> para, konaklama, MoU, basın açıklaması.",
            "<b>Ekler:</b> resmî yazı, broşür EN+AR, elçilik takdimi, çocuk koruma politikası, teknik güvenlik özeti, referans mektupları.",
            "<b>Tuzaklar:</b> yalnızca e-posta ile kalmak (Suudi ve Kuveyt'te yazıyı elçilik nota ile de iletin); kişiye yazmak; sınav dönemi önermek; kız okulları için erkek ekip önermek.",
        ]),
        ("5.2 Emirlik / bölge eğitim otoriteleri (KHDA, ADEK, SPEA, ESE)", [
            "<b>Hedef:</b> özel okullara erişim için 'bilgi dâhilinde' onay ve okullara duyuru; ADEK'te sağlayıcı kaydı.",
            "<b>Kime:</b> Genel Müdür/Chairman ofisi + ilgili birim (ADEK Activity Platform, KHDA partnerships).",
            "<b>Dil:</b> İngilizce; Arapça özet nezaket. <b>Ton:</b> düzenleyiciyle konuşan bir 'kaliteli program sağlayıcısı' gibi: standartlar, güvenlik, ölçme.",
            "<b>Omurga:</b> program tanımı → güvenlik ve çocuk koruma → okul yükü sıfır → önerilen okul profili (devlet/özel, sınıf düzeyi) → 'okulları siz seçin veya duyurun'.",
            "<b>Tuzaklar:</b> ADEK'te platform kaydı olmadan okullara doğrudan gitmek; KHDA'dan 'onay' beklemek (KHDA onaylamaz, bilgilendirilir ve destekler).",
        ]),
        ("5.3 Vakıflar ve kraliyet vakıfları (QF, EAA, Dubai Cares, Emirates Foundation, Mawhiba, Misk, KFAS, Hamdan, MBRF)", [
            "<b>Hedef:</b> ev sahibi ortak: mevcut okul/gençlik programlarına eklemlenme, mekân, yerel gönüllü, bazen bütçe (siz istemeden).",
            "<b>Kime:</b> Programlar/Ortaklıklar direktörü; CEO'ya nezaket kopyası. Kraliyet vakıflarında (Misk, QF, Rubu' Qarn) protokol dili ve görsel kalite üst düzey.",
            "<b>Dil:</b> İngilizce asıl; Arapça yazı ekli. <b>Ton:</b> eşit ortak; 'sizin misyonunuza şu şekilde katkı veririz' + veriyle etki.",
            "<b>Omurga:</b> vakfın kendi programına atıf (Think Science, Al Bairaq, Mawhiba yaz programı, ROTA) → nasıl entegre olunur → ortak markalama teklifi → pilot → ölçme/raporlama vaadi.",
            "<b>Tuzaklar:</b> bağış istemek; vakfın programını bilmeden genel yazı; uzun sunumlar (2 sayfalık 'concept note' idealdir).",
        ]),
        ("5.4 Gençlik kurumları ve bilim merkezleri (TSCK, Bahreyn Bilim Merkezi, Qatar Scientific Club, Kuveyt Bilim Kulübü, FYA, PAY, MYA, ASCC)", [
            "<b>Hedef:</b> okul dışı erişim: hafta sonu/yaz atölyeleri, simülatörün merkezde konuşlanması, okul gruplarının merkeze getirilmesi.",
            "<b>Kime:</b> Genel Müdür + Eğitim Programları sorumlusu. Bilim kulüpleri ve gençlik merkezlerinde telefon/WhatsApp ile ilişki hızlı kurulur.",
            "<b>Dil:</b> Kulüpler ve bakanlığa bağlı merkezler Arapça; bilim merkezleri İngilizce + Arapça.",
            "<b>Omurga:</b> 'hazır etkinlik paketi' (süre, kapasite, yaş grubu, alan/elektrik ihtiyacı) → ortak takvim → merkezin kendi duyuru kanalları.",
            "<b>Tuzaklar:</b> ekipmanın gümrük/taşıma planını konuşmamak (geçici ithalat / ATA karnesi); alan ve elektrik gereksinimini geç söylemek.",
        ]),
        ("5.5 Sivil havacılık otoriteleri (GCAA, DCAA, QCAA, GACA, DGCA, Bahreyn CAA, Umman CAA)", [
            "<b>Hedef:</b> resmî himaye (patronage), logo kullanımı, açılışa yetkili katılımı, bazen havalimanı/akademi mekânı. Onlar okul açmaz; itibar kapısıdır.",
            "<b>Kime:</b> Başkan/Genel Müdür ofisi; Kurumsal İletişim. GACA'da resmî yazışma adresi (achq@gaca.gov.sa) kullanın.",
            "<b>Dil:</b> Arapça yazı + İngilizce. <b>Omurga:</b> ICAO 'Next Generation of Aviation Professionals' ve ulusal havacılık stratejisi → gençlik farkındalığı → himaye talebi → eğitim bakanlığı yazısına atıf.",
            "<b>Tuzaklar:</b> sertifika/lisans ima eden ifadeler; simülatörün 'eğitim cihazı' sanılması (bu bir farkındalık aracıdır, FSTD değildir; bunu açıkça yazın).",
        ]),
        ("5.6 Havayolları, havalimanları ve havacılık akademileri (Emirates, Etihad, Qatar Airways, Saudia, Gulf Air, Oman Air, Kuwait Airways; EAU, GAA, QAA, OAA, SACA, PSAA, EFTA)", [
            "<b>Hedef:</b> ayni destek (mekân, simülatör salonu, eğitmen gönüllü, ekipman kargosu, uçuş), kurumsal gönüllülük, 'aviation day' ortaklığı.",
            "<b>Kime:</b> Havayollarında yalnızca CSR/sponsorluk formu veya CSR ekibi (CEO'ya yazmayın); akademilerde CEO/Direktör ofisi.",
            "<b>Dil:</b> İngilizce. <b>Omurga:</b> CSR önceliklerine (gençlik, STEM, ulusal yetenek) uyum → ölçülebilir çıktı → medya/itibar değeri → net ayni talep listesi.",
            "<b>Tuzaklar:</b> nakit istemek; başvuruyu etkinlikten 3 aydan kısa süre önce yapmak; yönetim değişimi dönemleri (Oman Air Eylül 2026, SalamAir Ekim 2026).",
        ]),
        ("5.7 Üniversiteler ve Ar-Ge kurumları (EAU, HBKU, QU, KAUST, UoB, Polytechnic, QRDI, QSTP)", [
            "<b>Hedef:</b> öğrenci gönüllü, kampüs mekânı, akademik ölçme-değerlendirme ortağı (etki araştırması), STEM outreach takvimine giriş.",
            "<b>Kime:</b> Outreach / Student Affairs / ilgili fakülte dekanlığı. <b>Dil:</b> İngilizce.",
            "<b>Omurga:</b> mevcut outreach programına ek → karşılıklı fayda (öğrencilere gönüllülük saati) → araştırma iş birliği fikri.",
        ]),
        ("5.8 Türk temsilcilikleri ve kurumları (Büyükelçilikler, Eğitim Müşavirlikleri, MEB ABDİGM, Maarif, YEE, TİKA)", [
            "<b>Hedef:</b> takdim yazısı/nota, doğru muhatap bilgisi, tanıtım toplantısı, Türk okulu pilotu, mekân ve yerel ağ.",
            "<b>Kime:</b> Büyükelçi/Başkonsolos makamına resmî yazı; Eğitim Müşaviri/Ataşesi'ne kopya; ABDİGM'e bilgilendirme ve destek talebi. <b>Dil:</b> Türkçe resmî yazı (Şablon 6).",
            "<b>Omurga:</b> kurum tanıtımı (tüzel kişilik, dernek/vakıf statüsü, MEB ile Türkiye'deki iş birlikleri) → hedef ülke ve kurumlar → talep (takdim + yönlendirme) → ekler (bakanlığa gidecek yazı taslağı, broşür).",
            "<b>Tuzaklar:</b> elçiliği atlayıp sonra sorun çıkınca başvurmak; siyasi dil; Ankara'daki ABDİGM'i bilgilendirmemek (müşavirlikler oradan talimat alır).",
        ]),
        ("5.9 Bölgesel ve uluslararası kuruluşlar (ABEGS, ICESCO, ALECSO, UNESCO Doha)", [
            "<b>Hedef:</b> himaye, çok ülkeli çerçeve, bakanlık toplantılarında gündem, 'UNESCO/ICESCO ortaklığında' etiketi.",
            "<b>Kime:</b> Genel Müdür (ABEGS), Eğitim Sektörü Direktörlüğü (ICESCO/ALECSO), Eğitim Programı Uzmanı (UNESCO Doha). <b>Dil:</b> ABEGS/ALECSO Arapça; ICESCO Arapça/İngilizce; UNESCO İngilizce.",
            "<b>Omurga:</b> Körfez çapında ortak program vizyonu → ülke bakanlıklarına gönderilen yazılara atıf → SDG 4 (nitelikli eğitim) ve STEM eşitliği → himaye/ortak duyuru talebi.",
            "<b>Tuzaklar:</b> bu kuruluşların okul açtırabileceğini düşünmek (açtıramaz; itibar ve koordinasyon sağlar).",
        ]),
    ]
    for title, items in pb:
        st.append(KeepTogether([Paragraph(title, S["h2"])] + bullets(items)))
        st.append(Spacer(1, 4))
    st.append(PageBreak())

    # ---------------------------------------------------------------- 6. per-institution table
    st.append(Paragraph("6. Kurum Kurum Yaklaşım Tablosu", S["h1"]))
    st.append(Paragraph("İletişim Rehberi'ndeki 109 kurumun her biri için: kime hitap edilecek, hangi dilde yazılacak, öncelik ve tek satır yaklaşım notu. "
                        "Öncelik: <b>A</b> = ilk dalga (ilk 4 hafta), <b>B</b> = ikinci dalga veya destekleyici ortak, <b>C</b> = bilgilendirme / fırsat çıkarsa.", S["body"]))
    st.append(Spacer(1, 4))
    leg = Table([[prio_chip("A"), Paragraph("İlk dalga: devlet okullarına erişimi açan veya en doğal ortak olan kurumlar", S_CELL),
                  prio_chip("B"), Paragraph("İkinci dalga: mekân, himaye, ağ sağlayan kurumlar", S_CELL),
                  prio_chip("C"), Paragraph("Bilgilendirme / fırsat", S_CELL)]], colWidths=[0.9 * cm, 6.2 * cm, 0.9 * cm, 5.4 * cm, 0.9 * cm, W - 14.3 * cm])
    leg.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    st.append(leg)
    st.append(Spacer(1, 6))
    missing = []
    for k in keys:
        d = data[k]
        insts = sort_institutions(d["institutions"])
        rows = []
        for inst in insts:
            ap = approach_for(k, inst)
            if not ap:
                missing.append((k, inst["name_en"]))
                continue
            kime, dil, pr, note = ap
            name = "<b>%s</b>" % esc(inst["name_en"])
            if k == "turkish_regional" and inst.get("gulf_country"):
                name += "<br/><font color='#5A6472'>%s</font>" % esc(short_country(inst["gulf_country"]))
            mails = [e["address"] for e in inst.get("emails") or [] if e.get("address")]
            chan = mailto(mails[0]) if mails else (link(inst["contact_form_url"], "iletişim formu") if inst.get("contact_form_url") else esc(" / ".join(inst.get("phones") or [])[:40]))
            rows.append([Paragraph(name, S_CELL), Paragraph(esc(kime) + "<br/>" + chan, S_CELL), Paragraph(esc(LANG[dil]), S_CELL), prio_chip(pr), Paragraph(esc(note), S_CELL)])
        st.append(Paragraph("6.%d %s" % (keys.index(k) + 1, esc(d["country_tr"])), S["h2"]))
        st.append(simple_table(["Kurum", "Kime hitap / kanal", "Dil", "Önc.", "Yaklaşım notu"], rows, [4.0 * cm, 4.6 * cm, 1.9 * cm, 1.0 * cm, W - 11.5 * cm]))
        st.append(Spacer(1, 6))
    if missing:
        print("MISSING APPROACH NOTES:", missing)
    st.append(PageBreak())

    # ---------------------------------------------------------------- 7. templates
    st.append(Paragraph("7. Şablonlar", S["h1"]))
    st.append(Paragraph("Köşeli parantez içindeki alanları doldurun. Arapça metinleri anadili Arapça olan birine son okutun; Türkçe karşılıkları anlamı kontrol etmeniz için verilmiştir.", S["body"]))
    st.append(Spacer(1, 6))

    st.append(Paragraph("Şablon 1 — Bakanlığa İngilizce e-posta (Uluslararası İş Birliği birimi)", S["h2"]))
    st.append(Paragraph(
        "Subject: Proposal for a volunteer aviation-education programme for schools in [Country] — no cost to the Ministry | "
        "مقترح تعاون: برنامج تعليمي تطوعي في مجال الطيران لطلاب المدارس<br/><br/>"
        "Your Excellency, / Dear Director of International Cooperation,<br/><br/>"
        "With the kind introduction of the Embassy of the Republic of Türkiye in [City] (letter attached), I am writing on behalf of Uçuş Saati "
        "(\"Flight Hours\", www.ucussaati.org), a non-profit, volunteer-run aviation-education initiative from Türkiye.<br/><br/>"
        "Our team of more than 60 volunteers — pilots, engineers, teachers and university students, a large share of them women — brings portable "
        "flight simulators and hands-on aviation workshops to primary and secondary schools. Since [year] we have reached [number] students in "
        "[number] schools across [number] provinces, including schools in the earthquake-affected regions of Türkiye. Independent feedback shows "
        "[one sentence of impact].<br/><br/>"
        "We would be honoured to bring the programme to [Country] in cooperation with the Ministry: a pilot of 3–5 government schools between [month] "
        "and [month] [year], one day per school for approximately 120 students. Uçuş Saati covers the simulators, instructors, content and travel "
        "entirely from volunteer funding; we would ask the Ministry only for its endorsement, the selection of host schools and a classroom or hall "
        "with electricity. Female instructors are available for girls' schools, and an Arabic-speaking coordinator will accompany the team.<br/><br/>"
        "The programme supports [Vision 2030 / national strategy] goals on STEM and future skills. Our safeguarding policy, volunteer background-check "
        "practice, insurance cover and technical safety summary are attached.<br/><br/>"
        "May I request a short online meeting with the relevant department to present the programme? We would be grateful for your guidance on the "
        "appropriate channel.<br/><br/>"
        "Please accept, Your Excellency, the assurances of my highest consideration.<br/><br/>"
        "[Name] — [Role], Uçuş Saati (Türkiye)<br/>[Phone / WhatsApp] · contact@ucussaati.org · www.ucussaati.org<br/>"
        "Attachments: Official letter (AR/EN) · Programme brochure (EN/AR) · Embassy introduction · Safeguarding policy & safety summary", S_TPL))
    st.append(Spacer(1, 8))

    st.append(Paragraph("Şablon 2 — Bakanlığa Arapça e-posta", S["h2"]))
    st += ar_block([
        "الموضوع: مقترح تعاون لتنفيذ برنامج تعليمي تطوعي في مجال الطيران لطلاب المدارس في [الدولة] – مبادرة «ساعة طيران» (تركيا)",
        "",
        "سعادة مدير عام الإدارة العامة للتعاون الدولي المحترم،",
        "السلام عليكم ورحمة الله وبركاته، وتحية طيبة وبعد،",
        "",
        "يسرّني أن أتوجه إلى سعادتكم، بتعريف كريم من سفارة جمهورية تركيا في [المدينة] (الخطاب مرفق)، باسم مبادرة «ساعة طيران» (Uçuş Saati)، وهي مبادرة تركية تطوعية غير ربحية تهدف إلى تعريف طلاب المدارس بعلوم الطيران من خلال أجهزة محاكاة طيران متنقلة وورش عمل تفاعلية يقدمها فريق من الطيارين والمهندسين والمعلمين والمتطوعين، تشكّل النساء نسبة كبيرة منه.",
        "",
        "وقد استفاد من برامجنا منذ عام [السنة] أكثر من [العدد] طالب وطالبة في [العدد] مدرسة في [العدد] محافظة تركية، بما في ذلك مدارس المناطق المتضررة من الزلازل.",
        "",
        "ونتشرف بأن نقترح على وزارتكم الموقرة تنفيذ برنامج تجريبي في ثلاث إلى خمس مدارس حكومية خلال الفترة من [الشهر] إلى [الشهر] [السنة]، بواقع يوم واحد لكل مدرسة ولنحو 120 طالباً، وذلك دون أي تكلفة على الوزارة؛ إذ تتكفل المبادرة بتوفير أجهزة المحاكاة والمدربين والمحتوى التعليمي ونفقات السفر من تمويلها التطوعي، فيما نأمل من الوزارة التكرم بالموافقة المبدئية وترشيح المدارس المستضيفة وتوفير قاعة مناسبة مزودة بالتيار الكهربائي. وتتوفر لدينا مدربات لمدارس البنات، ويرافق الفريق منسق يتحدث اللغة العربية.",
        "",
        "ويأتي هذا البرنامج داعماً لأهداف [رؤية 2030 / الاستراتيجية الوطنية] في مجال العلوم والتقنية ومهارات المستقبل. ومرفق طيّه سياسة حماية الطفل المعتمدة لدينا، وملخص السلامة الفنية، ووثيقة التأمين، والملف التعريفي بالمبادرة.",
        "",
        "ويسعدنا تقديم عرض تعريفي قصير للإدارة المختصة عن بُعد في الوقت الذي ترونه مناسباً، كما نرجو التكرم بإرشادنا إلى القناة الرسمية المناسبة لاستكمال الإجراءات.",
        "",
        "شاكرين لسعادتكم حسن تعاونكم، وتفضلوا بقبول فائق الاحترام والتقدير.",
        "",
        "[الاسم] – [المنصب]، مبادرة ساعة طيران (Uçuş Saati) – جمهورية تركيا",
        "الهاتف/واتساب: [الرقم] | البريد الإلكتروني: contact@ucussaati.org | www.ucussaati.org",
        "المرفقات: الخطاب الرسمي (عربي/إنجليزي) – الملف التعريفي – خطاب تعريف السفارة – سياسة حماية الطفل وملخص السلامة",
    ], gloss="Konu: [Ülke] okullarında havacılık alanında gönüllü eğitim programı için iş birliği önerisi. Hitap: Sayın Uluslararası İş Birliği Genel Müdürü. "
             "Selamlama. 1) Türkiye Büyükelçiliği'nin takdimiyle, gönüllü ve kâr amacı gütmeyen Uçuş Saati adına yazıyorum; taşınabilir simülatörler ve atölyelerle "
             "çocukları havacılıkla tanıştırıyoruz; ekipte pilotlar, mühendisler, öğretmenler; kadın gönüllü oranı yüksek. 2) [yıl]dan beri [sayı] öğrenci, [sayı] okul, "
             "[sayı] il; deprem bölgesi okulları dâhil. 3) 3-5 devlet okulunda, okul başına 1 gün, ~120 öğrenci ile pilot; Bakanlığa maliyet yok, ekipman-eğitmen-içerik-"
             "seyahat bizde; Bakanlıktan ön onay, okul seçimi ve elektrikli salon; kız okulları için kadın eğitmen; Arapça konuşan koordinatör. 4) Ulusal vizyon "
             "hedeflerine destek; çocuk koruma politikası, güvenlik özeti, sigorta ve broşür ekte. 5) Kısa çevrim içi tanıtım toplantısı ve doğru resmî kanal için "
             "yönlendirme talebi. Kapanış: teşekkür ve üstün saygılar. İmza ve ekler.")
    st.append(PageBreak())

    st.append(Paragraph("Şablon 3 — Arapça resmî yazı (خطاب رسمي) yapısı", S["h2"]))
    st.append(Paragraph("Antetli kâğıda (logo, tam kurum adı Türkçe-İngilizce-Arapça, adres, web) yazılır; ıslak imza ve <b>kurum mührü</b> bulunur; PDF olarak eklenir ve "
                        "mümkünse Büyükelçilik aracılığıyla aslı da iletilir. Suudi Arabistan'da hicri tarih zorunlu kabul edilir; diğer ülkelerde nezakettir. "
                        "'بسم الله الرحمن الرحيم' satırı Suudi Arabistan ve Kuveyt'te yaygındır, diğerlerinde isteğe bağlıdır.", S["body"]))
    st.append(Spacer(1, 4))
    st += ar_block([
        "[الترويسة: شعار المبادرة – Uçuş Saati / مبادرة ساعة طيران – جمهورية تركيا]",
        "",
        "التاريخ: [..]/[..]/1448هـ الموافق [..]/[..]/2026م          الرقم: [..]/2026          المرفقات: ([..]) مرفقات",
        "",
        "معالي وزير التعليم                                                      المحترم",
        "وزارة التعليم – [الدولة]",
        "عن طريق: الإدارة العامة للتعاون الدولي",
        "",
        "الموضوع: مقترح تعاون لتنفيذ برنامج «ساعة طيران» التعليمي التطوعي في مدارس [الدولة]",
        "",
        "السلام عليكم ورحمة الله وبركاته، وبعد:",
        "",
        "نتشرف بأن نرفع لمعاليكم أطيب التحيات، وأن نتقدم إليكم باسم مبادرة «ساعة طيران» (Uçuş Saati)، وهي مبادرة تركية تطوعية غير ربحية تُعنى بتعريف طلاب المدارس بعلوم الطيران عبر أجهزة محاكاة طيران متنقلة وورش عمل تفاعلية، وذلك بتعريف كريم من سفارة جمهورية تركيا لدى [الدولة] (الخطاب رقم [..] مرفق).",
        "",
        "[فقرة الإنجازات والأرقام كما في النموذج 2]",
        "",
        "[فقرة المقترح: عدد المدارس، الفترة، ما تتكفل به المبادرة، ما نأمله من الوزارة – كما في النموذج 2]",
        "",
        "وإذ نؤكد لمعاليكم التزامنا الكامل بأنظمة الوزارة وتعليماتها، وبسياسة حماية الطفل المرفقة، وبعدم تصوير الطلاب إلا بموافقة خطية من أولياء الأمور، نأمل التكرم بالموافقة المبدئية على المقترح وتوجيه الإدارة المختصة للتنسيق معنا.",
        "",
        "وتفضلوا معاليكم بقبول فائق الاحترام والتقدير،،،",
        "",
        "[الاسم الكامل]",
        "[المنصب] – مبادرة ساعة طيران (Uçuş Saati)، جمهورية تركيا",
        "التوقيع: ______________                                    الختم",
        "الهاتف: [..] | البريد الإلكتروني: contact@ucussaati.org | www.ucussaati.org",
        "",
        "نسخة إلى: سفارة جمهورية تركيا لدى [الدولة] – الملحقية التعليمية",
    ], gloss="Antet; hicri+miladi tarih, sayı, ek adedi. Muhatap: Sayın Eğitim Bakanı, Eğitim Bakanlığı – [Ülke], Uluslararası İş Birliği Genel Müdürlüğü aracılığıyla. "
             "Konu: Uçuş Saati gönüllü eğitim programının [Ülke] okullarında uygulanması için iş birliği önerisi. Selamlama. Giriş: Ekselanslarına saygılarımızı arz eder, "
             "Türkiye Büyükelçiliği'nin takdimiyle gönüllü ve kâr amacı gütmeyen Uçuş Saati adına başvururuz. [Başarılar/rakamlar paragrafı] [Teklif paragrafı]. "
             "Bakanlık mevzuatına, ekteki çocuk koruma politikasına ve velilerin yazılı izni olmadan öğrenci görüntüsü alınmayacağına tam bağlılığımızı teyit ederek "
             "ön onay ve ilgili birimin koordinasyon için görevlendirilmesini rica ederiz. Kapanış: üstün saygılar. Ad, unvan, imza, mühür, iletişim. Kopya: Türkiye Büyükelçiliği – Eğitim Müşavirliği.")
    st.append(PageBreak())

    st.append(Paragraph("Şablon 4 — Vakıf / gençlik kurumu / bilim merkezine İngilizce e-posta (ortaklık tonu)", S["h2"]))
    st.append(Paragraph(
        "Subject: Partnership idea: bringing free flight-simulator workshops to [Programme name] — Uçuş Saati (Türkiye)<br/><br/>"
        "Dear [Dr./Ms./Mr. Name] / Dear [Programmes] Team,<br/><br/>"
        "I have been following [Foundation]'s [programme, e.g. Think Science / Al Bairaq / summer camps] and believe our initiative could add a "
        "memorable hands-on element to it.<br/><br/>"
        "Uçuş Saati (\"Flight Hours\", www.ucussaati.org) is a volunteer-run, non-profit initiative from Türkiye. With portable flight simulators and a "
        "60-strong team of pilots, engineers and educators, we have delivered aviation workshops to [number] students in [number] schools, with a focus "
        "on rural and earthquake-affected communities. [One sentence of measured impact.]<br/><br/>"
        "We would like to propose a pilot in [Country]: [2–4] workshop days hosted at [venue / your centre / partner schools] during [month–month], "
        "reaching around [number] young people aged [8–16]. We bring the equipment, instructors (female instructors available) and content at no cost; "
        "we would look to [Foundation] as host partner for the venue, outreach to schools or youth, and co-branding of the event.<br/><br/>"
        "A two-page concept note and photos are attached. Could we schedule a 20-minute call in the coming two weeks?<br/><br/>"
        "Kind regards,<br/>[Name] — [Role], Uçuş Saati<br/>[Phone / WhatsApp] · contact@ucussaati.org · www.ucussaati.org", S_TPL))
    st.append(Spacer(1, 8))

    st.append(Paragraph("Şablon 5 — Havacılık otoritesi / havayolu CSR / akademi (himaye ve ayni destek)", S["h2"]))
    st.append(Paragraph(
        "Subject: Request for patronage / in-kind support: youth aviation-awareness programme in [Country] — Uçuş Saati (Türkiye)<br/><br/>"
        "Dear [Captain / Eng. / Dr. Name] / Dear CSR &amp; Sponsorship Team,<br/><br/>"
        "Uçuş Saati is a non-profit, volunteer-run initiative from Türkiye that introduces schoolchildren to aviation through portable flight simulators "
        "and workshops led by pilots and engineers ([number] students reached since [year]).<br/><br/>"
        "In cooperation with [Ministry of Education / Foundation] we are preparing a pilot programme in [Country] in [month–month] [year] for [number] "
        "students. In line with [Authority/Airline]'s commitment to developing the next generation of aviation professionals, we would be honoured to "
        "request: (1) [Authority]'s patronage and the participation of a representative at the opening event; (2) in-kind support such as [a training-centre "
        "venue for one day / transport of 2 simulator units (approx. [x] kg) / volunteer pilots for the workshops]. We are not requesting financial "
        "sponsorship. Please note the simulators are awareness tools, not certified training devices.<br/><br/>"
        "[Authority/Airline] would be recognised as [Patron / Aviation Partner] in all programme materials, subject to your brand guidelines. A concept "
        "note and our safety summary are attached.<br/><br/>"
        "Thank you for considering this request.<br/><br/>"
        "Kind regards,<br/>[Name] — [Role], Uçuş Saati · [Phone / WhatsApp] · contact@ucussaati.org", S_TPL))
    st.append(PageBreak())

    st.append(Paragraph("Şablon 6 — Türkiye Büyükelçiliği / Eğitim Müşavirliği'ne Türkçe yazı", S["h2"]))
    st.append(Paragraph(
        "Konu: Uçuş Saati havacılık eğitimi programının [Ülke] okullarında uygulanması – takdim ve destek talebi<br/><br/>"
        "Sayın Büyükelçim, (Başkonsolosluk için: Sayın Başkonsolosum; Müşavirlik için: Sayın Müşavirim)<br/><br/>"
        "Uçuş Saati, [dernek/vakıf/girişim statüsü, kuruluş yılı] olup taşınabilir uçuş simülatörleri ve gönüllü pilot, mühendis ve eğitimcilerden oluşan "
        "60'ı aşkın ekibiyle ilkokul ve ortaokul öğrencilerine ücretsiz havacılık atölyeleri düzenlemektedir. Bugüne kadar [sayı] ilde [sayı] okulda [sayı] "
        "öğrenciye ulaşılmış; deprem bölgesi okullarında [il/ilçe] çalışmaları [kurum] iş birliğiyle yürütülmüştür (broşür ve basın haberleri ekte).<br/><br/>"
        "Programımızı, herhangi bir ücret talep etmeksizin, [Ülke] Eğitim Bakanlığı ve ilgili kurumlarla iş birliği içinde [ay-ay yıl] döneminde 3-5 okulda "
        "pilot olarak uygulamayı hedefliyoruz. Bu çerçevede Büyükelçiliğinizden; (1) [Ülke] Eğitim Bakanlığı Uluslararası İş Birliği birimine hitaben bir "
        "takdim yazısı/nota ile başvurumuzun iletilmesini, (2) muhatap birim ve yetkili konusunda yönlendirmenizi, (3) uygun görülürse Büyükelçilikte veya "
        "çevrim içi kısa bir tanıtım toplantısı imkânını saygılarımızla arz ederiz. Bakanlığa sunmayı planladığımız Arapça/İngilizce yazı taslağı, çocuk "
        "koruma politikamız ve teknik güvenlik özetimiz ekte bilgilerinize sunulmuştur.<br/><br/>"
        "Bilgilerinize ve gereğini saygılarımla arz ederim.<br/><br/>"
        "[Ad Soyad] – [Unvan], Uçuş Saati<br/>[Telefon] · contact@ucussaati.org · www.ucussaati.org<br/>"
        "Ekler: 1) Kurum tanıtım dosyası 2) Bakanlık yazı taslağı (AR/EN) 3) Çocuk koruma politikası 4) Referans yazıları<br/>"
        "Dağıtım: T.C. Millî Eğitim Bakanlığı AB ve Dış İlişkiler Genel Müdürlüğü (bilgi)", S_TPL))
    st.append(Spacer(1, 8))

    st.append(Paragraph("Şablon 7 — Hatırlatma / takip (İngilizce ve Arapça)", S["h2"]))
    st.append(Paragraph(
        "Subject: Follow-up: aviation-education programme proposal for [Country] schools (sent [date])<br/><br/>"
        "Dear [Name/Department],<br/>Further to our letter of [date] regarding a volunteer aviation-education pilot for schools in [Country], I would be grateful "
        "to know whether it has reached the relevant department, and whether we may provide any further information. Since our letter, [new item: e.g. the "
        "Embassy has kindly issued its introduction / we completed a programme for 400 students in X / we can now offer dates in March]. A 15-minute call "
        "at your convenience would be very welcome.<br/>Kind regards, [Name]", S_TPL))
    st.append(Spacer(1, 4))
    st += ar_block([
        "الموضوع: متابعة – مقترح برنامج «ساعة طيران» التعليمي لمدارس [الدولة] (المرسل بتاريخ [التاريخ])",
        "",
        "سعادة [الاسم/الإدارة] المحترم، تحية طيبة وبعد،",
        "إلحاقاً بخطابنا المؤرخ في [التاريخ] بشأن مقترح تنفيذ برنامج تعليمي تطوعي في مجال الطيران لطلاب المدارس في [الدولة]، نود التأكد من وصوله إلى الإدارة المختصة، ويسعدنا تقديم أي معلومات إضافية. ومنذ خطابنا، [معلومة جديدة: صدر خطاب التعريف من السفارة / أنجزنا برنامجاً لـ400 طالب في ... / أصبح بإمكاننا اقتراح مواعيد في شهر مارس]. كما يسعدنا ترتيب اجتماع قصير عن بُعد في الوقت المناسب لكم.",
        "وتفضلوا بقبول فائق الاحترام والتقدير،",
        "[الاسم] – مبادرة ساعة طيران",
    ], gloss="Konu: Takip – [tarih]te gönderilen Uçuş Saati eğitim programı önerisi. [Tarih]li yazımıza ek olarak, önerinin ilgili birime ulaştığını teyit etmek ve ek bilgi "
             "sunmak isteriz; yazımızdan bu yana [yeni bilgi]; kısa bir çevrim içi toplantı öneririz. Saygılar.")
    st.append(Spacer(1, 8))

    st.append(Paragraph("Şablon 8 — Konu satırı örnekleri", S["h2"]))
    st += bullets([
        "EN: <i>Proposal: free aviation-education workshops for schools in [Country] — Uçuş Saati (Türkiye)</i>",
        "EN: <i>Request for endorsement: volunteer flight-simulator programme for [Country] schools (no cost to the Ministry)</i>",
        "EN: <i>Partnership idea for [Programme]: hands-on aviation workshops for young people — Uçuş Saati</i>",
        "EN (elçilik referanslı): <i>Introduced by the Embassy of Türkiye: aviation-education pilot for [Country] schools</i>",
    ])
    st += ar_block([
        "مقترح تعاون: برنامج تعليمي تطوعي في مجال الطيران لطلاب المدارس – مبادرة ساعة طيران (تركيا)",
        "طلب موافقة مبدئية: ورش عمل تعريفية بعلوم الطيران في مدارس [الدولة] – دون أي تكلفة على الوزارة",
        "بتعريف من سفارة جمهورية تركيا: برنامج تجريبي لتعليم الطيران في مدارس [الدولة]",
    ], gloss="1) İş birliği önerisi: okul öğrencileri için havacılık alanında gönüllü eğitim programı. 2) Ön onay talebi: [Ülke] okullarında havacılık tanıtım atölyeleri – Bakanlığa maliyet yok. 3) Türkiye Büyükelçiliği'nin takdimiyle: [Ülke] okullarında havacılık eğitimi pilot programı.")
    st.append(Spacer(1, 8))

    st.append(Paragraph("Şablon 9 — İngilizce mailin altına eklenecek Arapça özet paragrafı", S["h2"]))
    st += ar_block([
        "ملخص باللغة العربية: مبادرة «ساعة طيران» (Uçuş Saati) مبادرة تركية تطوعية غير ربحية تقدّم ورش عمل تعريفية بعلوم الطيران لطلاب المدارس باستخدام أجهزة محاكاة طيران متنقلة، دون أي مقابل مالي. نتشرف باقتراح تنفيذ برنامج تجريبي في مدارس [الدولة] بالتعاون مع [الجهة] خلال [الفترة]، ونأمل التكرم بتحويل هذه الرسالة إلى الإدارة المختصة. الخطاب الرسمي باللغة العربية مرفق. للتواصل: [الاسم]، [الهاتف]، contact@ucussaati.org",
    ], gloss="Arapça özet: Uçuş Saati, taşınabilir uçuş simülatörleriyle okul öğrencilerine ücret talep etmeksizin havacılık tanıtım atölyeleri sunan gönüllü, kâr amacı gütmeyen bir Türk girişimidir. [Ülke] okullarında [kurum] iş birliğiyle [dönem]de pilot program öneriyoruz; bu yazının ilgili birime havalesini rica ederiz. Arapça resmî yazı ektedir. İletişim: ...")
    st.append(PageBreak())

    # ---------------------------------------------------------------- 8. checklist
    st.append(Paragraph("8. Gönderim Öncesi Kontrol Listesi", S["h1"]))
    chk = [
        "Doğru kurum, doğru birim, doğru unvan (İletişim Rehberi'ndeki karttan kontrol edildi; bakan/genel müdür adı bu hafta içinde bir kez daha teyit edildi).",
        "Kurumsal gönderen adresi (@ucussaati.org), test maili ile spam kontrolü yapıldı; imzada telefon/WhatsApp ve web sitesi var.",
        "Konu satırı İngilizce | Arapça; gövde ≤ 200 kelime; Arapça özet paragrafı altta (Şablon 9).",
        "Arapça resmî yazı: antetli, hicri+miladi tarih (Suudi), sayı, imza, mühür; anadili Arapça biri son okudu.",
        "Ekler: resmî yazı (AR+EN), broşür (EN+AR), Büyükelçilik takdim yazısı, çocuk koruma politikası + güvenlik özeti + sigorta; toplam < 8 MB; dosya adları düzgün.",
        "Tek talep açık: ön onay + 3-5 okul + tarih penceresi + irtibat kişisi + 15 dk toplantı. Para/sponsorluk isteği yok (CSR formları hariç, orada da 'in-kind').",
        "Ulusal vizyon cümlesi ve kurumun kendi programına atıf var; 'ücretsiz' yerine 'Bakanlığa maliyet yok' kullanıldı.",
        "Kadın eğitmen, Arapça konuşan koordinatör, fotoğraf-izin protokolü ve simülatörün 'farkındalık aracı' olduğu yazıldı.",
        "Gönderim zamanı: Pazartesi-Çarşamba, yerel 09:00-11:00; hafta sonu (Cum-Cmt / Cmt-Paz), bayram ve Ramazan'ın son 10 günü değil.",
        "CC: yalnızca Büyükelçilik/Müşavirlik (bilgi); BCC ve toplu gönderim yok; her kuruma ayrı, kişiselleştirilmiş mail.",
        "Takip takvimi ajandaya girildi: T+7 telefon (Arapça), T+14 hatırlatma, T+21 elçilik, T+30 alternatif kapı.",
        "Ekipman lojistiği ön planı hazır: geçici ithalat (ATA karnesi veya gümrük muafiyeti için ev sahibi kurum yazısı), elektrik (220-240 V), alan (m²), kurulum süresi.",
    ]
    for i, c in enumerate(chk, 1):
        st.append(Paragraph("☐ &nbsp;%s" % c, S["bullet"]))
    st.append(Spacer(1, 10))
    st.append(box("<b>Son söz:</b> Körfez'de kapıyı açan üç şey: doğru protokol (elçilik + Arapça resmî yazı), tek ve somut talep, sabırlı telefon takibi. "
                  "İlk pilot gerçekleştiğinde fotoğraflar (izinli) ve ev sahibi kurumun teşekkür yazısı, sonraki tüm ülkelerde en güçlü ekiniz olur."))

    doc.build(st, onFirstPage=on_page, onLaterPages=on_page)
    return OUT


if __name__ == "__main__":
    print("Wrote", build())
