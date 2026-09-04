# -*- coding: utf-8 -*-
"""Build the Gulf education/aviation contacts PDF for Uçuş Saati from research JSON files."""
import glob
import json
import os
import re
import sys
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

HERE = os.path.dirname(os.path.abspath(__file__))
RESEARCH_DIR = os.environ.get("RESEARCH_DIR", os.path.join(HERE, "research"))
OUT_PDF = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "ucussaati_korfez_iletisim_rehberi.pdf")
TODAY = "4 Eylül 2026"

# ---------------------------------------------------------------- fonts
pdfmetrics.registerFont(TTFont("DV", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV", boldItalic="DV-B")

NAVY = colors.HexColor("#0B2545")
BLUE = colors.HexColor("#1F6FB2")
SKY = colors.HexColor("#E8F1FA")
GREY = colors.HexColor("#5A6472")
LIGHT = colors.HexColor("#F4F6F8")
LINE = colors.HexColor("#D5DBE3")
GREEN = colors.HexColor("#1E7B3A")
ORANGE = colors.HexColor("#B8720A")
RED = colors.HexColor("#B23A3A")

S = {
    "title": ParagraphStyle("title", fontName="DV-B", fontSize=26, leading=32, textColor=NAVY, alignment=TA_CENTER),
    "subtitle": ParagraphStyle("subtitle", fontName="DV", fontSize=13, leading=18, textColor=GREY, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=18, leading=23, textColor=NAVY, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=13, leading=17, textColor=BLUE, spaceBefore=8, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="DV", fontSize=9.2, leading=13, textColor=colors.black),
    "small": ParagraphStyle("small", fontName="DV", fontSize=7.6, leading=10.5, textColor=GREY),
    "label": ParagraphStyle("label", fontName="DV-B", fontSize=8.2, leading=11, textColor=GREY),
    "val": ParagraphStyle("val", fontName="DV", fontSize=8.6, leading=11.8, textColor=colors.black),
    "cardname": ParagraphStyle("cardname", fontName="DV-B", fontSize=10.5, leading=13.5, textColor=colors.white),
    "cardsub": ParagraphStyle("cardsub", fontName="DV", fontSize=8.2, leading=10.5, textColor=colors.HexColor("#D6E4F5")),
    "chip": ParagraphStyle("chip", fontName="DV-B", fontSize=7.6, leading=10, textColor=colors.white, alignment=TA_CENTER),
    "bullet": ParagraphStyle("bullet", fontName="DV", fontSize=9.2, leading=13, leftIndent=12, bulletIndent=2),
    "mono": ParagraphStyle("mono", fontName="DV", fontSize=8.6, leading=12, textColor=colors.black, leftIndent=8, backColor=LIGHT, borderPadding=6),
}

CATEGORY_TR = {
    "ministry": "Bakanlık",
    "education_authority": "Eğitim Otoritesi",
    "public_school_operator": "Devlet Okulları İşletmecisi",
    "foundation": "Vakıf",
    "aviation": "Havacılık",
    "youth": "Gençlik",
    "university": "Üniversite",
    "association": "Dernek / STK",
    "regional_body": "Bölgesel Kuruluş",
    "embassy": "Büyükelçilik",
    "consulate": "Başkonsolosluk",
    "education_counsellor": "Eğitim Müşavirliği",
    "maarif": "Türkiye Maarif Vakfı",
    "yunus_emre": "Yunus Emre Enstitüsü",
    "tika": "TİKA",
    "meb": "T.C. MEB",
    "business_council": "İş Konseyi",
    "school": "Okul",
    "other": "Diğer",
}
CATEGORY_ORDER = [
    "ministry", "education_authority", "public_school_operator", "regional_body", "foundation", "youth",
    "aviation", "university", "association", "embassy", "consulate", "education_counsellor", "meb",
    "maarif", "yunus_emre", "tika", "business_council", "school", "other",
]
STATUS = {
    "verified": ("DOĞRULANDI", GREEN),
    "partially_verified": ("KISMEN DOĞRULANDI", ORANGE),
    "unverified": ("DOĞRULANAMADI", RED),
}
COUNTRY_ORDER = ["uae", "qatar", "saudi", "kuwait", "bahrain", "oman", "turkish_regional"]


def esc(t):
    return escape(str(t or "")).replace("\n", "<br/>")


SHORT_COUNTRY = {
    "Birleşik Arap Emirlikleri (BAE)": "BAE", "UAE": "BAE", "Qatar": "Katar", "Saudi Arabia": "Suudi Arabistan",
    "Kuwait": "Kuveyt", "Bahrain": "Bahreyn", "Oman": "Umman", "Türkiye (HQ)": "Türkiye", "Regional": "Bölgesel",
    "Körfez'deki Türk Kurumları ve Bölgesel Kuruluşlar": "Türkiye / Bölgesel",
}


def short_country(name):
    return SHORT_COUNTRY.get(name, name)


# Research-process boilerplate the agents repeated in every note; the methodology section already explains it once.
BOILERPLATE = [
    r"Direct fetch of the official site was blocked by the egress proxy \(HTTP 403 policy denial\) in this session, so confirmation came from search-engine snippets of pages on the official domain \(search restricted to that domain\) on 2026-09-04\.\s*",
    r"Direct fetch of the official page was impossible in this research session: the network egress proxy returned 403 for the domain\. Data below was taken verbatim from search-engine excerpts of the official contact page \(URL in source_url\), not from a direct page load; a one-click re-check of the source URL is recommended before mass-mailing\.\s*",
    r"(Checked|Verified on|On) 2026-09-04[.:]?\s*",
    r"2026-09-04:\s*",
]


PROCESS_WORDS = ("egress", "search budget", "blocked by the proxy", "blocked by egress", "could not be fetched", "could not be opened",
                 "was blocked", "were blocked", "not be re-verified in this session", "this session", "this research session", "sandbox")


def clean_note(t):
    """Drop the agents' research-process sentences (network blocks, search quotas); keep what was confirmed and where."""
    t = t or ""
    for b in BOILERPLATE:
        t = re.sub(b, "", t)
    parts = re.split(r"(?<=[.;])\s+(?=[A-ZİŞĞÜÖÇ(\'\"0-9])", t)
    kept = [p for p in parts if not any(w in p.lower() for w in PROCESS_WORDS)]
    out = " ".join(kept).strip(" |;")
    out = re.sub(r"\|\|\s*\|\|", "||", out)
    return out


OVERVIEW_TR = {
    "uae": "BAE'de eğitim federal ve emirlik düzeyinde bölünmüştür: Federal Eğitim Bakanlığı (MoE) ulusal müfredatı belirler ve Temmuz 2024 yeniden "
           "yapılanmasından sonra devlet okullarını doğrudan yönetir (Emirates Schools Establishment ve Federal Erken Eğitim Otoritesi Bakanlığa bağlandı); "
           "yükseköğretim ayrı bir bakanlıktadır (MOHESR). Özel okullar emirlik düzeyinde düzenlenir: Dubai'de KHDA, Abu Dabi'de ADEK, Şarika'da SPEA. "
           "Devlet okullarında etkinlik için MoE onayı; özel okullarda okul yönetiminin daveti ve ilgili otoritenin bilgisi gerekir. Pratik yol: (1) MoE'ye "
           "resmî yazı (ccc.moe@moe.gov.ae) ve Türkiye Büyükelçiliği takdimi, (2) Dubai için KHDA, Abu Dabi için ADEK 'Activity Platform' kaydı, "
           "(3) Dubai Cares, Emirates Foundation, MBRF veya Hamdan Vakfı gibi yerel bir vakfı ya da GCAA / Emirates Aviation University gibi bir havacılık "
           "kurumunu yerel ortak olarak kazanmak. Hafta sonu Cumartesi-Pazar; okul yılı Eylül-Haziran.",
    "qatar": "Katar'da K-12 eğitim, Eğitim ve Yükseköğretim Bakanlığı (MOEHE) tarafından merkezi olarak yönetilir; devlet okullarındaki her etkinlik Bakanlığın "
             "Okul ve Öğrenci İşleri Dairesi (Programlar ve Etkinlikler Bölümü) onayını gerektirir, özel okullar da Bakanlık uyumlu Arapça/İngilizce materyal ister. "
             "Giriş noktaları: MOEHE Uluslararası İş Birliği Dairesi (Direktör Dr. Nouf Khalid Al-Suwaidi, aynı zamanda Katar UNESCO Millî Komisyonu Genel Sekreteri), "
             "Qatar Foundation'ın okul eğitimi kolu (Pre-University Education) ve Education Above All Vakfı. Qatar Scientific Club ile Qatar Museums'un eğitim birimi "
             "hazır atölye altyapısı sunar; Qatar Airways sponsorluk başvuruları çevrimiçi formla alınır. Doha Büyükelçiliği bünyesinde MEB Eğitim Müşavirliği vardır. "
             "Hafta sonu Cuma-Cumartesi.",
    "saudi": "Suudi Arabistan'da K-12 eğitim Riyad'daki Eğitim Bakanlığı (MoE) tarafından merkezi olarak yönetilir; devlet okulları yaklaşık 47 bölge/il eğitim "
             "müdürlüğü (Riyad, Cidde/Mekke, Doğu Bölgesi vb.) aracılığıyla işletilir, özel/uluslararası okullar Bakanlığın özel eğitim dairesince lisanslanır. "
             "Devlet okulunda etkinlik için Bakanlık veya ilgili eğitim müdürlüğünün (Öğrenci Etkinlikleri birimi) onayı gerekir; standart yol, Bakanlığın "
             "Uluslararası İş Birliği birimine Arapça + İngilizce resmî yazı ve Tawasul portalı üzerinden başvurudur (Bakanlık genel e-posta yayımlamaz). "
             "Üstün yetenekli/STEM programları Mawhiba ile ortak yürütülür. Öneriler: Riyad Eğitim Müşavirliği veya Cidde Eğitim Ataşeliği'nden takdim yazısı alın, "
             "sınav dönemleri dışında tarih önerin (okul yılı Ağustos sonu - Haziran), Vision 2030 havacılık insan kaynağı hedeflerine atıf yapın. Hafta sonu Cuma-Cumartesi.",
    "kuwait": "Kuveyt'te K-12 eğitim Eğitim Bakanlığı (MoE) tarafından merkezi yönetilir; devlet okulları altı eğitim bölgesine (Başkent, Hawalli, Farwaniya, Ahmadi, "
              "Jahra, Mubarak Al-Kabeer) bağlıdır ve Eğitim İşleri Müsteşar Yardımcılığı'na (Okul Etkinlikleri Genel Müdürlüğü dâhil) rapor verir; özel okullar "
              "Bakanlığın Özel Eğitim sektörünce denetlenir. Okul içi etkinlik için MoE onayı (Okul Etkinlikleri / ilgili eğitim bölgesi) gerekir. KFAS ve bağlı "
              "kuruluşları (Bilim Merkezi TSCK, Sabah Al-Ahmad Üstün Yetenek Merkezi) ile FAI üyesi Kuveyt Bilim Kulübü (havacılık sporları, model uçak) STEM için "
              "en güçlü ortaklardır. Kuveyt Büyükelçiliği bünyesinde MEB Eğitim Müşavirliği vardır. Kuveyt'te kabine değişimleri sıktır; bakan adlarını gönderim "
              "öncesi kontrol edin. Hafta sonu Cuma-Cumartesi.",
    "bahrain": "Bahreyn'de K-12 sistem Eğitim Bakanlığı (Isa Town) tarafından merkezi yönetilir; devlet okulları doğrudan Bakanlığa (Okul İşleri Genel Müdürlüğü, "
               "Öğrenci Etkinlikleri Müdürlüğü) bağlıdır, özel okullar Özel Okullar Lisanslama ve Takip Müdürlüğü'nce denetlenir. Devlet okulunda etkinlik için "
               "Bakanlık onayı, özel okulda Bakanlığın bilgisi ve okul sahibinin rızası gerekir. Gençlik İşleri Bakanlığı'na bağlı Bahreyn Bilim Merkezi ve model "
               "gençlik merkezleri okul dışı atölyeler için hazır mekânlardır; Gulf Aviation Academy ve Bahrain International Airshow (18-20 Kasım 2026) havacılık "
               "temalı ortaklık fırsatı sunar. Manama Büyükelçiliği ve Yunus Emre Enstitüsü Manama Koordinatörlüğü Türk kanallarıdır. Hafta sonu Cuma-Cumartesi.",
    "oman": "Umman'da okul sistemi Muskat'taki Eğitim Bakanlığı tarafından merkezi yönetilir; devlet okulları valilik düzeyindeki eğitim genel müdürlükleri, özel "
            "okullar Özel Okullar Genel Müdürlüğü aracılığıyla denetlenir. Ocak 2026'da Yükseköğretim, Araştırma ve İnovasyon Bakanlığı, Eğitim Bakanlığı ile "
            "birleştirildi (Kraliyet Kararnamesi 14/2026). Bakanlık, önerileri açıkça moe@moe.gov.om adresine davet eder; yazıda Uluslararası İş Birliği Genel "
            "Müdürlüğü'ne hitap edilmeli. Kültür, Spor ve Gençlik Bakanlığı gençlik merkezlerini, Sivil Havacılık Otoritesi ve Oman Aviation Academy havacılık ayağını "
            "destekleyebilir. Muskat Büyükelçiliği'nde ayrı eğitim müşavirliği yoktur; doğrudan Büyükelçilik kanalı kullanılır. Hafta sonu Cuma-Cumartesi.",
}


def link(url, text=None):
    if not url:
        return ""
    u = str(url).strip()
    if not re.match(r"^https?://", u):
        u = "https://" + u
    return '<link href="%s" color="#1F6FB2"><u>%s</u></link>' % (escape(u), esc(text or url))


def mailto(addr):
    return '<link href="mailto:%s" color="#1F6FB2"><b>%s</b></link>' % (escape(addr), esc(addr))


def load_data():
    data = {}
    for path in glob.glob(os.path.join(RESEARCH_DIR, "*.json")):
        key = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as f:
            data[key] = json.load(f)
    return data


def sort_institutions(insts):
    def k(i):
        cat = i.get("category", "other")
        return (CATEGORY_ORDER.index(cat) if cat in CATEGORY_ORDER else 99, i.get("name_en", ""))
    return sorted(insts, key=k)


def status_chip(st):
    label, col = STATUS.get(st, ("BİLİNMİYOR", GREY))
    t = Table([[Paragraph(label, S["chip"])]], colWidths=[3.6 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), col),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("ROUNDEDCORNERS", [4, 4, 4, 4]),
    ]))
    return t


def institution_card(inst, width, show_country=False):
    rows = []

    def add(label, value_flowable):
        if value_flowable is None:
            return
        rows.append([Paragraph(label, S["label"]), value_flowable])

    if show_country and inst.get("gulf_country"):
        add("Ülke", Paragraph(esc(short_country(inst["gulf_country"])), S["val"]))
    cat = CATEGORY_TR.get(inst.get("category", "other"), inst.get("category", ""))
    city = inst.get("city") or ""
    add("Kategori / Şehir", Paragraph(esc(cat) + (" &nbsp;·&nbsp; " + esc(city) if city else ""), S["val"]))

    if inst.get("head_name") or inst.get("head_title"):
        head = "<b>%s</b>" % esc(inst.get("head_name") or "—")
        if inst.get("head_title"):
            head += " — " + esc(inst["head_title"])
        if inst.get("head_source_url"):
            head += " &nbsp;<font size='7' color='#5A6472'>[%s]</font>" % link(inst["head_source_url"], "kaynak")
        add("Yetkili", Paragraph(head, S["val"]))

    if inst.get("website"):
        add("Web", Paragraph(link(inst["website"]), S["val"]))

    emails = inst.get("emails") or []
    if emails:
        lines = []
        for e in emails:
            if not e.get("address"):
                continue
            ln = mailto(e["address"])
            if e.get("purpose"):
                ln += " &nbsp;<font color='#5A6472'>(%s)</font>" % esc(e["purpose"])
            if e.get("source_url"):
                ln += " &nbsp;<font size='7' color='#5A6472'>[%s]</font>" % link(e["source_url"], "kaynak")
            lines.append(ln)
        if lines:
            add("E-posta", Paragraph("<br/>".join(lines), S["val"]))
    else:
        add("E-posta", Paragraph("<font color='#B8720A'>Resmî sayfada açık e-posta yayımlanmıyor — iletişim formu/telefon kullanın.</font>", S["val"]))

    if inst.get("phones"):
        add("Telefon", Paragraph(esc(" &nbsp;|&nbsp; ".join(inst["phones"])).replace("&amp;nbsp;", "&nbsp;"), S["val"]))
    if inst.get("address"):
        add("Adres", Paragraph(esc(inst["address"]), S["val"]))
    if inst.get("contact_form_url"):
        add("İletişim formu", Paragraph(link(inst["contact_form_url"]), S["val"]))
    social = []
    if inst.get("linkedin"):
        social.append("LinkedIn: " + link(inst["linkedin"], inst["linkedin"].replace("https://", "").replace("http://", "")))
    if inst.get("x_twitter"):
        social.append("X: " + esc(inst["x_twitter"]))
    if social:
        add("Sosyal medya", Paragraph(" &nbsp;·&nbsp; ".join(social), S["val"]))
    if inst.get("relevance_tr"):
        add("Neden önemli", Paragraph(esc(inst["relevance_tr"]), S["val"]))
    if inst.get("verification_notes"):
        cn = clean_note(inst["verification_notes"])
        if cn:
            add("Doğrulama notu", Paragraph(esc(cn), S["small"]))

    # header row (spans both columns) -> one table, so a long card may split across pages without losing its header
    name = esc(inst.get("name_en", ""))
    sub = esc(inst.get("name_tr", ""))
    header_left = [Paragraph(name, S["cardname"])]
    if sub and sub != name:
        header_left.append(Paragraph(sub, S["cardsub"]))
    header = Table([[header_left, status_chip(inst.get("verification_status", ""))]],
                   colWidths=[width - 4.2 * cm - 12, 4.2 * cm])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    data = [[header, ""]] + rows
    body = Table(data, colWidths=[3.1 * cm, width - 3.1 * cm], repeatRows=0, splitByRow=1)
    body.setStyle(TableStyle([
        ("SPAN", (0, 0), (1, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 1), (-1, -2), 0.3, LINE),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("BACKGROUND", (0, 1), (0, -1), LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, 0), 5), ("BOTTOMPADDING", (0, 0), (-1, 0), 5),
    ]))
    return [body, Spacer(1, 9)]


def count_status(insts):
    c = {"verified": 0, "partially_verified": 0, "unverified": 0}
    for i in insts:
        st = i.get("verification_status", "unverified")
        c[st if st in c else "unverified"] += 1
    return c


def count_emails(insts):
    return sum(len([e for e in (i.get("emails") or []) if e.get("address")]) for i in insts)


def on_page(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(1.6 * cm, 1.0 * cm, "Uçuş Saati (ucussaati.org) — Körfez Ülkeleri Eğitim & Havacılık Kurumları İletişim Rehberi · Hazırlanma: %s" % TODAY)
    canvas.drawRightString(w - 1.6 * cm, 1.0 * cm, "Sayfa %d" % doc.page)
    canvas.setStrokeColor(LINE)
    canvas.line(1.6 * cm, 1.35 * cm, w - 1.6 * cm, 1.35 * cm)
    canvas.restoreState()


def build(priority_names):
    data = load_data()
    keys = [k for k in COUNTRY_ORDER if k in data] + [k for k in data if k not in COUNTRY_ORDER]
    doc = SimpleDocTemplate(OUT_PDF, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.8 * cm,
                            title="Uçuş Saati — Körfez Ülkeleri Eğitim & Havacılık Kurumları İletişim Rehberi",
                            author="Uçuş Saati iş birliği araştırması", subject="Doğrulanmış resmî iletişim bilgileri")
    W = A4[0] - doc.leftMargin - doc.rightMargin
    story = []

    # ------------------------------------------------------------ cover
    story += [Spacer(1, 4.2 * cm),
              Paragraph("Körfez Ülkeleri", S["title"]),
              Paragraph("Eğitim &amp; Havacılık Kurumları İletişim Rehberi", S["title"]),
              Spacer(1, 0.7 * cm),
              Paragraph("Uçuş Saati (ucussaati.org) etkinliklerinin BAE, Katar, Suudi Arabistan, Kuveyt, Bahreyn ve Umman'da "
                        "ücretsiz olarak düzenlenmesi için iş birliği yapılabilecek bakanlıklar, eğitim otoriteleri, vakıflar, "
                        "dernekler, havacılık kurumları ve Türk resmî temsilcilikleri", S["subtitle"]),
              Spacer(1, 1.2 * cm)]
    total_inst = sum(len(data[k]["institutions"]) for k in keys)
    total_mail = sum(count_emails(data[k]["institutions"]) for k in keys)
    total_ver = sum(count_status(data[k]["institutions"])["verified"] for k in keys)
    cover_tbl = Table([
        [Paragraph("<b>%d</b>" % total_inst, ParagraphStyle("n", parent=S["title"], fontSize=22)),
         Paragraph("<b>%d</b>" % total_mail, ParagraphStyle("n", parent=S["title"], fontSize=22)),
         Paragraph("<b>%d</b>" % total_ver, ParagraphStyle("n", parent=S["title"], fontSize=22))],
        [Paragraph("kurum", S["subtitle"]), Paragraph("resmî kaynakta görülen e-posta", S["subtitle"]),
         Paragraph("tam doğrulanmış kurum kaydı", S["subtitle"])],
    ], colWidths=[W / 3] * 3)
    cover_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, -1), SKY),
                                   ("TOPPADDING", (0, 0), (-1, 0), 12), ("BOTTOMPADDING", (0, 1), (-1, 1), 12)]))
    story += [cover_tbl, Spacer(1, 1.5 * cm),
              Paragraph("Hazırlanma tarihi: %s" % TODAY, S["subtitle"]),
              Paragraph("E-posta, telefon ve adresler kurumların resmî web siteleri / resmî devlet portalları esas alınarak "
                        "kontrol edilmiştir; her kaydın altında kaynak bağlantısı ve doğrulama notu yer alır. "
                        "Kullanmadan önce kaynak bağlantısına tek tıkla bakılması önerilir (bkz. Bölüm 1).", S["subtitle"]),
              PageBreak()]

    # ------------------------------------------------------------ about / method
    story.append(Paragraph("1. Bu Rehber Hakkında", S["h1"]))
    story.append(Paragraph(
        "Bu doküman, Uçuş Saati ekibinin Körfez ülkelerinde eğitim bakanlıkları ve ilgili kurumlarla <b>ücretsiz</b> havacılık "
        "atölyeleri / taşınabilir uçuş simülatörü etkinlikleri düzenlemek üzere iletişime geçebileceği kurumların "
        "<b>resmî</b> iletişim bilgilerini bir araya getirir. Amaç, doğru kapıya doğru kanaldan (kurumsal e-posta, uluslararası "
        "iş birliği birimi, iletişim formu) ulaşmaktır.", S["body"]))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Doğrulama yöntemi", S["h2"]))
    for b in [
        "Her e-posta adresi yalnızca kurumun <b>resmî web sitesinde, resmî devlet portalında</b> (u.ae, hukoomi.gov.qa, my.gov.sa, e.gov.kw, bahrain.bh, gov.om) "
        "ya da resmî uluslararası kuruluş kayıtlarında (ICAO, FAI, IAF, UNESCO vb.) görüldüyse listeye alındı. "
        "Tahmin veya isim kalıbı yoluyla hiçbir e-posta üretilmedi; üçüncü taraf ticari rehberlerdeki (ZoomInfo, Lusha vb.) adresler bilinçli olarak dışlandı.",
        "Her kaydın altında e-postanın görüldüğü <b>kaynak URL</b> ve yetkili adının teyit edildiği kaynak yer alır.",
        "Bakan / genel müdür adları Eylül 2026 itibarıyla resmî site veya güvenilir haber kaynaklarından (WAM, QNA, SPA, KUNA, BNA, ONA, Resmî Gazete) teyit edildi; "
        "kabine değişiklikleri sık olduğundan gönderim öncesi bir kez daha kontrol edilmesi önerilir.",
        "<b>Önemli sınırlama:</b> Araştırmanın yapıldığı ortamda kurum sitelerine doğrudan sayfa yüklemesi ağ politikası gereği engellendi. "
        "Bu nedenle doğrulama, resmî sayfaların <b>arama motoru dizinindeki güncel içeriği</b> (sayfa başlığı, adres, telefon ve e-posta alıntıları) üzerinden yapıldı. "
        "Bu yöntem resmî kaynağa dayanır; ancak toplu gönderim öncesi her kaydın kaynak bağlantısına bir kez tıklanarak canlı sayfayla karşılaştırılması önerilir.",
        "Teyit edilemeyen kayıtlar <b>KISMEN DOĞRULANDI</b> veya <b>DOĞRULANAMADI</b> olarak işaretlendi; iletişim bilgisi bulunamayan çevresel kurumlar listeden çıkarıldı.",
    ]:
        story.append(Paragraph(b, S["bullet"], bulletText="•"))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Durum etiketleri", S["h2"]))
    leg = Table([
        [status_chip("verified"), Paragraph("E-posta adresi, kurumun <b>kendi resmî alan adındaki</b> sayfanın (veya resmî devlet portalının) dizin içeriğinde birebir görüldü; kaynak bağlantısı kayıtta verilir.", S["val"])],
        [status_chip("partially_verified"), Paragraph("Telefon/adres resmî kaynakta görüldü ancak e-posta yayımlanmıyor; ya da e-posta resmî-ikincil bir kaynaktan (ICAO/FAI/IAF kaydı, üst kurum sayfası, arama özeti) geliyor. Gönderim öncesi teyit edin.", S["val"])],
        [status_chip("unverified"), Paragraph("Yalnızca web sitesi / iletişim formu bulunabildi. Kayıt yön göstermek için tutuldu; iletişim formu veya telefonla başlayın.", S["val"])],
    ], colWidths=[4.0 * cm, W - 4.0 * cm])
    leg.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story.append(leg)
    story.append(Spacer(1, 8))

    story.append(Paragraph("Ülkelere göre özet", S["h2"]))
    hs = ParagraphStyle("hs", parent=S["val"], fontSize=7.6, leading=10)
    rows = [[Paragraph("<b>Bölüm</b>", hs), Paragraph("<b>Kurum</b>", hs), Paragraph("<b>E-posta</b>", hs),
             Paragraph("<b>Doğrulandı</b>", hs), Paragraph("<b>Kısmen</b>", hs), Paragraph("<b>Doğrulanamadı</b>", hs)]]
    for k in keys:
        insts = data[k]["institutions"]
        c = count_status(insts)
        rows.append([Paragraph(esc(data[k]["country_tr"]), S["val"]), Paragraph(str(len(insts)), S["val"]),
                     Paragraph(str(count_emails(insts)), S["val"]), Paragraph(str(c["verified"]), S["val"]),
                     Paragraph(str(c["partially_verified"]), S["val"]), Paragraph(str(c["unverified"]), S["val"])])
    rows.append([Paragraph("<b>Toplam</b>", S["val"]), Paragraph("<b>%d</b>" % total_inst, S["val"]), Paragraph("<b>%d</b>" % total_mail, S["val"]),
                 Paragraph("<b>%d</b>" % total_ver, S["val"]),
                 Paragraph("<b>%d</b>" % sum(count_status(data[k]["institutions"])["partially_verified"] for k in keys), S["val"]),
                 Paragraph("<b>%d</b>" % sum(count_status(data[k]["institutions"])["unverified"] for k in keys), S["val"])])
    sum_tbl = Table(rows, colWidths=[W - 5 * 2.9 * cm] + [2.9 * cm] * 5, repeatRows=1)
    sum_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SKY), ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("BACKGROUND", (0, -1), (-1, -1), LIGHT), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (1, 0), (-1, -1), 3), ("RIGHTPADDING", (1, 0), (-1, -1), 3),
    ]))
    story.append(sum_tbl)
    story.append(Spacer(1, 8))
    story.append(Paragraph("Önemli notlar", S["h2"]))
    for b in [
        "Listelenen adresler <b>kurumsal</b> adreslerdir (bilgi, halkla ilişkiler, uluslararası iş birliği birimleri). Bakanların kişisel e-postaları kamuya açık değildir; "
        "bakanlara ulaşmanın resmî yolu Bakan Ofisi / Uluslararası İş Birliği Genel Müdürlüğü ve Türkiye'nin o ülkedeki Büyükelçiliği / Eğitim Müşavirliğidir.",
        "Körfez ülkelerinde devlet okullarında etkinlik düzenlemek için <b>bakanlık veya emirlik eğitim otoritesinin yazılı izni</b> gerekir; özel okullar için ise "
        "ilgili otoritenin (ör. Dubai'de KHDA, Abu Dabi'de ADEK) bilgisi dâhilinde okul yönetimiyle doğrudan anlaşılabilir.",
        "Resmî yazışmalarda Türkiye Büyükelçiliği'nden bir takdim/ön yazı alınması yanıt oranını belirgin şekilde artırır (bkz. Bölüm %d ve Ek A/B)." % (
            3 + keys.index("turkish_regional") if "turkish_regional" in keys else 3),
    ]:
        story.append(Paragraph(b, S["bullet"], bulletText="•"))
    story.append(Spacer(1, 14))

    # ------------------------------------------------------------ priority list
    story.append(Paragraph("2. Öncelikli Kapılar (İlk Temas Önerisi)", S["h1"]))
    story.append(Paragraph("Aşağıdaki kurumlar, devlet okullarına erişim yetkisi, ücretsiz STEM/gençlik programlarına açıklık ve havacılık ilgisi "
                           "ölçütlerine göre ilk temas için öne çıkarılmıştır. Ayrıntılı kartları ilgili ülke bölümünde yer alır. "
                           "Önerilen sıra: önce Türk Büyükelçiliği / Eğitim Müşavirliği ve MEB ABDİGM'den takdim yazısı, ardından bakanlıkların "
                           "uluslararası iş birliği birimleri, sonra emirlik otoriteleri ve vakıflar.", S["body"]))
    story.append(Spacer(1, 6))
    all_insts = []
    for k in keys:
        for i in data[k]["institutions"]:
            all_insts.append((k, data[k]["country_tr"], i))
    chan_style = ParagraphStyle("chan", parent=S["val"], fontSize=7.9, leading=10.5)
    prio_rows = [[Paragraph("<b>#</b>", S["val"]), Paragraph("<b>Kurum</b>", S["val"]), Paragraph("<b>Ülke</b>", S["val"]),
                  Paragraph("<b>İlk temas kanalı</b>", S["val"]), Paragraph("<b>Durum</b>", S["val"])]]
    n = 0
    for pkey, pname in priority_names:
        hit = None
        for k, ctr, i in all_insts:
            if k == pkey and pname.lower() in i.get("name_en", "").lower():
                hit = (k, ctr, i)
                break
        if not hit:
            continue
        n += 1
        k, ctr, i = hit
        mails = [e["address"] for e in (i.get("emails") or []) if e.get("address")]
        chan = mailto(mails[0]) if mails else (link(i["contact_form_url"], "İletişim formu") if i.get("contact_form_url") else esc(" / ".join(i.get("phones") or [])) or "—")
        if len(mails) > 1:
            chan += "<br/>" + "<br/>".join(mailto(m) for m in mails[1:3])
        if not mails and i.get("phones"):
            chan += "<br/><font color='#5A6472'>%s</font>" % esc(i["phones"][0])
        prio_rows.append([Paragraph(str(n), S["val"]),
                          Paragraph("<b>%s</b><br/><font size='7.5' color='#5A6472'>%s</font>" % (esc(i["name_en"]), esc(i.get("name_tr", ""))), S["val"]),
                          Paragraph(esc(short_country(i.get("gulf_country") or ctr)), S["val"]), Paragraph(chan, chan_style), status_chip(i.get("verification_status", ""))])
    pt = Table(prio_rows, colWidths=[0.9 * cm, 5.6 * cm, 2.3 * cm, W - 0.9 * cm - 5.6 * cm - 2.3 * cm - 3.9 * cm, 3.9 * cm], repeatRows=1)
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), SKY), ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(pt)
    story.append(PageBreak())

    # ------------------------------------------------------------ country chapters
    chapter = 3
    for k in keys:
        d = data[k]
        insts = sort_institutions(d["institutions"])
        c = count_status(insts)
        story.append(Paragraph("%d. %s" % (chapter, esc(d["country_tr"])), S["h1"]))
        story.append(Paragraph("<font color='#5A6472'>%d kurum · %d e-posta · %d doğrulandı · %d kısmen · %d doğrulanamadı</font>" % (
            len(insts), count_emails(insts), c["verified"], c["partially_verified"], c["unverified"]), S["body"]))
        story.append(Spacer(1, 4))
        overview = OVERVIEW_TR.get(k) or re.split(r"Önemli uyarı:", d.get("overview_notes") or "")[0].strip()
        if overview:
            ov = Table([[Paragraph("<b>Genel bakış ve yaklaşım notu:</b> " + esc(overview), S["val"])]], colWidths=[W])
            ov.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SKY), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                                    ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)]))
            story.append(ov)
            story.append(Spacer(1, 10))
        for inst in insts:
            story.extend(institution_card(inst, W, show_country=(k == "turkish_regional")))
        story.append(PageBreak())
        chapter += 1

    # ------------------------------------------------------------ appendix A: email template
    story.append(Paragraph("Ek A. İngilizce İlk Temas E-postası Şablonu", S["h1"]))
    story.append(Paragraph("Aşağıdaki metin, bakanlık / eğitim otoritesi uluslararası iş birliği birimlerine gönderilecek ilk e-posta için örnektir. "
                           "Köşeli parantez içindeki alanları doldurun; mümkünse Türkiye Büyükelçiliği'nin takdim yazısını ekleyin.", S["body"]))
    story.append(Spacer(1, 6))
    template = (
        "Subject: Proposal for a free aviation-education programme for schools in [Country] — Uçuş Saati (Türkiye)<br/><br/>"
        "Dear [Title and Name] / Dear International Cooperation Department,<br/><br/>"
        "My name is [Name], and I am writing on behalf of Uçuş Saati (\"Flight Hours\", www.ucussaati.org), a non-profit, volunteer-run "
        "aviation-education initiative from Türkiye. Our team of more than 60 volunteers — many of them pilots, engineers and university "
        "students — brings portable flight simulators and hands-on aviation workshops to primary and secondary school students, with a "
        "particular focus on rural and disadvantaged schools. Since [year] we have reached [number] students across [number] cities in Türkiye.<br/><br/>"
        "We would be honoured to bring the programme to schools in [Country] in cooperation with [Institution]. Our proposal is simple: "
        "we provide the simulators, the volunteer instructors and the workshop content <b>entirely free of charge</b>; we ask only for the "
        "Ministry's endorsement, the selection of host schools, and basic logistical support (a classroom or hall, electricity and, where "
        "possible, local transport).<br/><br/>"
        "A short programme brochure and photos from previous events are attached. We would be grateful for the opportunity to present the "
        "programme to the relevant department, online or in person, at your convenience.<br/><br/>"
        "Thank you for your time and consideration.<br/><br/>"
        "Kind regards,<br/>[Name] — [Role], Uçuş Saati<br/>[Phone] · [E-mail] · www.ucussaati.org"
    )
    story.append(Paragraph(template, S["mono"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Ek B. Yaklaşım Sırası (Önerilen Protokol)", S["h1"]))
    for b in [
        "<b>1) Türkiye Büyükelçiliği / Eğitim Müşavirliği:</b> Önce ilgili ülkedeki Türk Büyükelçiliği'ne (varsa Eğitim Müşavirliği'ne) programı tanıtın ve bakanlığa yönlendirme/takdim yazısı isteyin. "
        "Devlet-devlet kanalı Körfez'de en güçlü kapıdır.",
        "<b>2) Bakanlık Uluslararası İş Birliği birimi:</b> Bakanlığın uluslararası iş birliği / dış ilişkiler genel müdürlüğüne e-posta ve resmî yazı gönderin; gerekiyorsa iletişim formunu da paralel kullanın.",
        "<b>3) Emirlik / bölge eğitim otoritesi:</b> BAE'de KHDA (Dubai), ADEK (Abu Dabi) ve SPEA (Şarika) özel okullardan sorumludur; devlet okulları için Emirates Schools Establishment / Bakanlık gerekir.",
        "<b>4) Vakıflar ve gençlik kurumları:</b> Qatar Foundation, Dubai Cares, Mawhiba, KFAS, INJAZ gibi kurumlar, okullarla mevcut ağları sayesinde ev sahipliği ve yerel lojistik sağlayabilir.",
        "<b>5) Havacılık otoriteleri ve havayolları:</b> Sivil havacılık otoriteleri ile havayollarının kurumsal sosyal sorumluluk birimleri, etkinlikleri sponsorluk veya mekân (havacılık akademisi, eğitim merkezi) ile destekleyebilir.",
        "<b>6) Takip:</b> 10 iş günü içinde yanıt gelmezse telefonla teyit edin; Körfez'de hafta sonu Cuma-Cumartesi (Suudi Arabistan, Katar, Kuveyt, Bahreyn, Umman) veya Cumartesi-Pazar (BAE) olduğuna dikkat edin. Ramazan ve yaz tatili (Temmuz-Ağustos) dönemlerinde yanıt süreleri uzar.",
    ]:
        story.append(Paragraph(b, S["bullet"], bulletText="•"))

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    return OUT_PDF, total_inst, total_mail, total_ver


if __name__ == "__main__":
    PRIORITY = [  # (country file key, substring of name_en)
        ("uae", "Ministry of Education (MoE)"),
        ("uae", "Knowledge and Human Development Authority"),
        ("uae", "Abu Dhabi Department of Education and Knowledge"),
        ("qatar", "Ministry of Education and Higher Education"),
        ("qatar", "Qatar Foundation for Education"),
        ("qatar", "Education Above All"),
        ("saudi", "Ministry of Education (MoE)"),
        ("saudi", "Mawhiba"),
        ("kuwait", "Ministry of Education (State of Kuwait)"),
        ("kuwait", "Scientific Center"),
        ("bahrain", "Ministry of Education (Kingdom of Bahrain)"),
        ("bahrain", "Ministry of Youth Affairs"),
        ("oman", "Ministry of Education (Sultanate of Oman)"),
        ("turkish_regional", "Arab Bureau of Education"),
        ("turkish_regional", "Directorate General for European Union and Foreign Relations"),
        ("turkish_regional", "Education Counsellor's Office, Turkish Embassy in Riyadh"),
        ("turkish_regional", "Education Counsellor's Office, Turkish Embassy in Doha"),
        ("turkish_regional", "Embassy of the Republic of Türkiye in Abu Dhabi"),
        ("turkish_regional", "Turkish Maarif Foundation"),
    ]
    out = build(PRIORITY)
    print("Wrote", out)
