import os
import io
import uuid
import json
import base64
import sqlite3
from datetime import datetime
from pathlib import Path

import re
import hashlib
import requests
import urllib.parse

from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template, send_from_directory, redirect, session
from PIL import Image
from google import genai
from google.genai import types

# ── Config ──────────────────────────────────────────────────────────────
load_dotenv()

DEFAULT_GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
GHOST_DIR = BASE_DIR / "static" / "ghosts"
MODEL_DIR = BASE_DIR / "static" / "models"
GENERATED_DIR = BASE_DIR / "static" / "generated"
DB_PATH = BASE_DIR / "wardrobe.db"

for d in [UPLOAD_DIR, GHOST_DIR, MODEL_DIR, GENERATED_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Mutable API keys — updated via /api/settings
api_keys = {
    "gemini": DEFAULT_GEMINI_KEY,
    "openai": "",
}
client = genai.Client(api_key=api_keys["gemini"])

# Pinterest OAuth state
pinterest_state = {
    "app_id": os.getenv("PINTEREST_APP_ID", ""),
    "app_secret": os.getenv("PINTEREST_APP_SECRET", ""),
    "access_token": "",
    "username": "",
}

CATEGORIES = {
    "tops": ["T-Shirt", "Gömlek", "Kazak", "Sweatshirt", "Bluz", "Crop Top", "Polo"],
    "outerwear": ["Ceket", "Mont", "Kaban", "Yelek", "Trençkot", "Blazer", "Hırka"],
    "bottoms": ["Pantolon", "Jean", "Şort", "Etek", "Tayt", "Jogger", "Kargo"],
    "dresses": ["Elbise", "Tulum", "Overall"],
    "shoes": ["Spor Ayakkabı", "Bot", "Topuklu", "Sandalet", "Terlik", "Loafer", "Chelsea Bot"],
    "bags": ["Çanta", "Sırt Çantası", "Clutch", "Bel Çantası"],
    "accessories": ["Gözlük", "Şapka", "Saat", "Kolye", "Bileklik", "Küpe", "Yüzük", "Kravat", "Eşarp", "Kemer"],
    "socks": ["Çorap", "Diz Üstü Çorap"],
    "underwear": ["İç Giyim"],
}

app = Flask(__name__)
app.secret_key = uuid.uuid4().hex


# ── Database ────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    db = get_db()
    db.executescript("""
        CREATE TABLE IF NOT EXISTS wardrobe_items (
            id TEXT PRIMARY KEY,
            name TEXT,
            category TEXT,
            subcategory TEXT,
            original_path TEXT,
            ghost_path TEXT,
            color TEXT DEFAULT '',
            purchased INTEGER DEFAULT 1,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS body_models (
            id TEXT PRIMARY KEY,
            name TEXT,
            photo_path TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS generated_outfits (
            id TEXT PRIMARY KEY,
            model_id TEXT,
            item_ids TEXT,
            prompt TEXT,
            settings TEXT,
            result_path TEXT,
            created_at TEXT
        );
    """)
    db.commit()
    # Migrate: add purchased column if missing
    try:
        db.execute("SELECT purchased FROM wardrobe_items LIMIT 1")
    except sqlite3.OperationalError:
        db.execute("ALTER TABLE wardrobe_items ADD COLUMN purchased INTEGER DEFAULT 1")
        db.commit()
    db.close()


init_db()


# ── Helpers ─────────────────────────────────────────────────────────────
def save_upload(file_or_b64, directory, prefix="img"):
    uid = f"{prefix}_{uuid.uuid4().hex[:12]}"
    if isinstance(file_or_b64, str):
        if "," in file_or_b64:
            file_or_b64 = file_or_b64.split(",", 1)[1]
        data = base64.b64decode(file_or_b64)
        img = Image.open(io.BytesIO(data))
    else:
        img = Image.open(file_or_b64)

    if img.mode == "RGBA":
        path = directory / f"{uid}.png"
        img.save(path, "PNG")
    else:
        img = img.convert("RGB")
        path = directory / f"{uid}.png"
        img.save(path, "PNG")
    return str(path.relative_to(BASE_DIR)), img


def remove_background(img):
    """Remove background using rembg, fallback to Gemini."""
    try:
        from rembg import remove
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="PNG")
        img_bytes.seek(0)
        result = remove(img_bytes.read())
        return Image.open(io.BytesIO(result))
    except (ImportError, Exception) as e:
        print(f"rembg failed ({e}), trying Gemini...")
        return remove_bg_gemini(img)


def remove_bg_gemini(img):
    """Use Gemini to remove background."""
    try:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        img_data = buf.getvalue()

        response = client.models.generate_content(
            model="gemini-3.1-flash-image-preview",
            contents=[
                types.Part.from_bytes(data=img_data, mime_type="image/png"),
                "Bu kıyafet/aksesuar fotoğrafının arka planını tamamen kaldır. "
                "Sadece kıyafeti/aksesuarı transparan arka plan üzerinde göster. "
                "PNG formatında çıktı ver."
            ],
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"]
            ),
        )

        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image"):
                return Image.open(io.BytesIO(part.inline_data.data))

        return img.convert("RGBA")
    except Exception as e:
        print(f"Gemini bg removal failed: {e}")
        return img.convert("RGBA")


def redraw_garment(img):
    """Use Gemini 3 Pro to redraw the garment as a clean ghost/flat-lay without any human body."""
    try:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        img_data = buf.getvalue()

        response = client.models.generate_content(
            model="gemini-3-pro-image-preview",
            contents=[
                types.Part.from_bytes(data=img_data, mime_type="image/png"),
                "Look at this photo of a clothing item / accessory. "
                "Redraw ONLY the garment/item as a clean flat-lay or ghost mannequin product photo. "
                "IMPORTANT RULES: "
                "1) Remove ALL human body parts completely - no arms, legs, hands, feet, head, neck, skin, hair. "
                "2) Keep the garment's exact colors, patterns, textures, logos, prints, and design details EXACTLY as they are. "
                "3) The garment should look like it's laid flat on a surface or on an invisible ghost mannequin, showing its natural shape. "
                "4) Use a plain solid light gray (#E8E8E8) background. "
                "5) The result should look like a professional e-commerce product photo. "
                "6) Maintain the exact same garment - do NOT change or reinterpret the design. "
                "Generate a high quality product image."
            ],
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"]
            ),
        )

        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image"):
                return Image.open(io.BytesIO(part.inline_data.data))

        print("Gemini redraw returned no image, using original")
        return img
    except Exception as e:
        print(f"Garment redraw failed: {e}")
        return img


def categorize_with_gemini(img):
    """Use Gemini to categorize the clothing item."""
    try:
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        img_data = buf.getvalue()

        cats_str = json.dumps(CATEGORIES, ensure_ascii=False)
        response = client.models.generate_content(
            model="gemini-3.1-flash-image-preview",
            contents=[
                types.Part.from_bytes(data=img_data, mime_type="image/png"),
                f"""Bu kıyafet/aksesuar fotoğrafını analiz et.
                Aşağıdaki kategorilerden birine ata:
                {cats_str}

                JSON formatında yanıt ver (başka bir şey yazma):
                {{"category": "kategori_key", "subcategory": "alt_kategori", "name": "kısa isim", "color": "renk"}}
                """
            ],
        )

        text = response.text.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        return json.loads(text)
    except Exception as e:
        print(f"Categorization failed: {e}")
        return {"category": "accessories", "subcategory": "Diğer", "name": "Kıyafet", "color": ""}


# ── Routes ──────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/categories")
def get_categories():
    return jsonify(CATEGORIES)


# Wardrobe CRUD
@app.route("/api/wardrobe", methods=["GET"])
def get_wardrobe():
    db = get_db()
    items = db.execute("SELECT * FROM wardrobe_items ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify([dict(i) for i in items])


@app.route("/api/wardrobe/<item_id>", methods=["DELETE"])
def delete_item(item_id):
    db = get_db()
    item = db.execute("SELECT * FROM wardrobe_items WHERE id=?", (item_id,)).fetchone()
    if item:
        for p in [item["original_path"], item["ghost_path"]]:
            fp = BASE_DIR / p
            if fp.exists():
                fp.unlink()
        db.execute("DELETE FROM wardrobe_items WHERE id=?", (item_id,))
        db.commit()
    db.close()
    return jsonify({"ok": True})


@app.route("/api/upload", methods=["POST"])
def upload_item():
    """Upload a clothing item, remove bg, categorize, and save."""
    img_source = None
    if request.files and "image" in request.files:
        img_source = request.files["image"]
    elif request.is_json and request.json and "image" in request.json:
        img_source = request.json["image"]

    if img_source is None:
        return jsonify({"error": "No image provided"}), 400

    rel_path, img = save_upload(img_source, UPLOAD_DIR, "cloth")

    # Categorize
    cat_info = categorize_with_gemini(img)

    # Step 1: Redraw garment with Gemini (removes human, creates flat-lay/ghost)
    redrawn_img = redraw_garment(img)

    # Step 2: Remove background with rembg (clean transparent PNG)
    ghost_img = remove_background(redrawn_img)

    ghost_uid = f"ghost_{uuid.uuid4().hex[:12]}.png"
    ghost_path = GHOST_DIR / ghost_uid
    ghost_img.save(ghost_path, "PNG")
    ghost_rel = str(ghost_path.relative_to(BASE_DIR))

    # Save to DB
    item_id = uuid.uuid4().hex[:16]
    db = get_db()
    purchased = 1
    if request.is_json and request.json:
        purchased = 1 if request.json.get("purchased", True) else 0
    elif request.form:
        purchased = 0 if request.form.get("purchased") == "0" else 1

    db.execute(
        "INSERT INTO wardrobe_items VALUES (?,?,?,?,?,?,?,?,?)",
        (
            item_id,
            cat_info.get("name", "Kıyafet"),
            cat_info.get("category", "accessories"),
            cat_info.get("subcategory", "Diğer"),
            rel_path,
            ghost_rel,
            cat_info.get("color", ""),
            purchased,
            datetime.now().isoformat(),
        ),
    )
    db.commit()
    db.close()

    return jsonify({
        "id": item_id,
        "name": cat_info.get("name", "Kıyafet"),
        "category": cat_info.get("category", "accessories"),
        "subcategory": cat_info.get("subcategory", "Diğer"),
        "color": cat_info.get("color", ""),
        "purchased": purchased,
        "original_path": rel_path,
        "ghost_path": ghost_rel,
    })


@app.route("/api/wardrobe/<item_id>", methods=["PATCH"])
def update_item(item_id):
    data = request.json
    db = get_db()
    sets = []
    vals = []
    for key in ["name", "category", "subcategory", "color", "purchased"]:
        if key in data:
            sets.append(f"{key}=?")
            vals.append(data[key])
    if sets:
        vals.append(item_id)
        db.execute(f"UPDATE wardrobe_items SET {','.join(sets)} WHERE id=?", vals)
        db.commit()
    db.close()
    return jsonify({"ok": True})


# Body Models
@app.route("/api/models", methods=["GET"])
def get_models():
    db = get_db()
    models = db.execute("SELECT * FROM body_models ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify([dict(m) for m in models])


@app.route("/api/models", methods=["POST"])
def upload_model():
    name = request.form.get("name", "Model")
    if request.files and "image" in request.files:
        rel_path, img = save_upload(request.files["image"], MODEL_DIR, "model")
    elif request.is_json and request.json and "image" in request.json:
        rel_path, img = save_upload(request.json["image"], MODEL_DIR, "model")
    else:
        return jsonify({"error": "No image"}), 400

    # Remove background from model photo
    nobg_img = remove_background(img)
    nobg_uid = f"model_nobg_{uuid.uuid4().hex[:12]}.png"
    nobg_path = MODEL_DIR / nobg_uid
    nobg_img.save(nobg_path, "PNG")
    nobg_rel = str(nobg_path.relative_to(BASE_DIR))

    model_id = uuid.uuid4().hex[:16]
    db = get_db()
    db.execute("INSERT INTO body_models VALUES (?,?,?,?)",
               (model_id, name, nobg_rel, datetime.now().isoformat()))
    db.commit()
    db.close()
    return jsonify({"id": model_id, "name": name, "photo_path": nobg_rel})


@app.route("/api/models/<model_id>", methods=["DELETE"])
def delete_model(model_id):
    db = get_db()
    m = db.execute("SELECT * FROM body_models WHERE id=?", (model_id,)).fetchone()
    if m:
        fp = BASE_DIR / m["photo_path"]
        if fp.exists():
            fp.unlink()
        db.execute("DELETE FROM body_models WHERE id=?", (model_id,))
        db.commit()
    db.close()
    return jsonify({"ok": True})


# Virtual Try-On
@app.route("/api/tryon", methods=["POST"])
def virtual_tryon():
    """Generate a virtual try-on image using Gemini."""
    data = request.json
    model_id = data.get("model_id")
    item_ids = data.get("item_ids", [])
    pose = data.get("pose", "düz duruş")
    background = data.get("background", "stüdyo beyaz arka plan")
    season = data.get("season", "")
    time_of_day = data.get("time_of_day", "")
    custom_prompt = data.get("custom_prompt", "")

    db = get_db()
    body = db.execute("SELECT * FROM body_models WHERE id=?", (model_id,)).fetchone()
    if not body:
        db.close()
        return jsonify({"error": "Model bulunamadı"}), 404

    items = []
    for iid in item_ids:
        item = db.execute("SELECT * FROM wardrobe_items WHERE id=?", (iid,)).fetchone()
        if item:
            items.append(dict(item))
    db.close()

    if not items:
        return jsonify({"error": "Kıyafet seçilmedi"}), 400

    # Build Gemini request with multiple images
    contents = []

    # Add model photo
    model_path = BASE_DIR / body["photo_path"]
    with open(model_path, "rb") as f:
        model_data = f.read()
    contents.append(types.Part.from_bytes(data=model_data, mime_type="image/png"))
    contents.append("Bu kişinin tam boy fotoğrafı. Bu kişi modelimiz.")

    # Add each clothing item ghost
    for i, item in enumerate(items):
        ghost_path = BASE_DIR / item["ghost_path"]
        if os.path.exists(ghost_path):
            with open(ghost_path, "rb") as f:
                item_data = f.read()
            contents.append(types.Part.from_bytes(data=item_data, mime_type="image/png"))
            contents.append(f"Kıyafet {i+1}: {item['name']} ({item['subcategory']}, {item['category']})")

    # Build the prompt
    outfit_desc = ", ".join([f"{it['name']} ({it['subcategory']})" for it in items])
    prompt_parts = [
        f"Bu modeli şu kıyafetlerle giydir: {outfit_desc}.",
        f"Poz: {pose}.",
        f"Arka plan: {background}.",
    ]
    if season:
        prompt_parts.append(f"Mevsim/atmosfer: {season}.")
    if time_of_day:
        prompt_parts.append(f"Gün zamanı/ışık: {time_of_day}.")
    if custom_prompt:
        prompt_parts.append(f"Ek talimat: {custom_prompt}.")
    prompt_parts.append(
        "Fotogerçekçi bir görsel oluştur. Modelin yüzünü ve vücut yapısını koru. "
        "Kıyafetler doğal bir şekilde giydirilmiş olsun. "
        "Kıyafetlerin renkleri, desenleri ve detayları korunsun."
    )

    contents.append(" ".join(prompt_parts))

    try:
        response = client.models.generate_content(
            model="gemini-3-pro-image-preview",
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
            ),
        )

        result_path = None
        prompt_suggestion = ""

        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type and part.inline_data.mime_type.startswith("image"):
                result_uid = f"outfit_{uuid.uuid4().hex[:12]}.png"
                result_file = GENERATED_DIR / result_uid
                with open(result_file, "wb") as f:
                    f.write(part.inline_data.data)
                result_path = str(result_file.relative_to(BASE_DIR))
            elif part.text:
                prompt_suggestion = part.text

        if not result_path:
            return jsonify({"error": "Görsel oluşturulamadı. Lütfen tekrar deneyin."}), 500

        # Save to DB
        gen_id = uuid.uuid4().hex[:16]
        db = get_db()
        db.execute(
            "INSERT INTO generated_outfits VALUES (?,?,?,?,?,?,?)",
            (
                gen_id, model_id, json.dumps(item_ids),
                " ".join(prompt_parts), json.dumps(data),
                result_path, datetime.now().isoformat()
            ),
        )
        db.commit()
        db.close()

        return jsonify({
            "id": gen_id,
            "result_path": result_path,
            "prompt_suggestion": prompt_suggestion,
        })

    except Exception as e:
        return jsonify({"error": f"AI hatası: {str(e)}"}), 500


@app.route("/api/visual-tryon", methods=["POST"])
def visual_tryon():
    """Generate a visual try-on using placement data from the drag-and-drop canvas."""
    data = request.json
    model_id = data.get("model_id")
    placements = data.get("placements", [])
    background = data.get("background", "clean white studio backdrop")
    pose = data.get("pose", "keep the original pose")
    season = data.get("season", "")
    time_of_day = data.get("time_of_day", "")
    custom_prompt = data.get("custom_prompt", "")

    db = get_db()
    body = db.execute("SELECT * FROM body_models WHERE id=?", (model_id,)).fetchone()
    if not body:
        db.close()
        return jsonify({"error": "Model bulunamadı"}), 404

    # Collect items from placements
    items = []
    for p in placements:
        item = db.execute("SELECT * FROM wardrobe_items WHERE id=?", (p["item_id"],)).fetchone()
        if item:
            items.append({**dict(item), "zone": p.get("zone", "torso"),
                          "x": p.get("x_percent", 50), "y": p.get("y_percent", 50),
                          "size": p.get("size_percent", 15)})
    db.close()

    if not items:
        return jsonify({"error": "Kıyafet seçilmedi"}), 400

    # Build Gemini request
    contents = []

    # Add model photo
    model_path = BASE_DIR / body["photo_path"]
    with open(model_path, "rb") as f:
        model_data = f.read()
    contents.append(types.Part.from_bytes(data=model_data, mime_type="image/png"))
    contents.append("Bu kişinin tam boy fotoğrafı. Bu kişi modelimiz.")

    # Add each garment with its placement info
    for i, item in enumerate(items):
        ghost_path = BASE_DIR / item["ghost_path"]
        if os.path.exists(ghost_path):
            with open(ghost_path, "rb") as f:
                item_data = f.read()
            contents.append(types.Part.from_bytes(data=item_data, mime_type="image/png"))
            contents.append(
                f"Kıyafet {i+1}: {item['name']} ({item['subcategory']}, {item['category']}). "
                f"Bu kıyafeti modelin {item['zone']} bölgesine yerleştir."
            )

    # Build placement-aware prompt
    placement_desc = []
    for item in items:
        placement_desc.append(f"- {item['name']} → {item['zone']} bölgesine")

    prompt_parts = [
        "Bu modele aşağıdaki kıyafetleri giydir:",
        *placement_desc,
        f"Poz: {pose}.",
        f"Arka plan: {background}.",
    ]
    if season:
        prompt_parts.append(f"Mevsim/atmosfer: {season}.")
    if time_of_day:
        prompt_parts.append(f"Gün zamanı/ışık: {time_of_day}.")
    if custom_prompt:
        prompt_parts.append(f"Ek talimat: {custom_prompt}.")
    prompt_parts.append(
        "Fotogerçekçi bir görsel oluştur. Modelin yüzünü ve vücut yapısını koru. "
        "Kıyafetler doğal bir şekilde giydirilmiş olsun. "
        "Kıyafetlerin renkleri, desenleri ve detayları birebir korunsun. "
        "Kıyafetlerin vücut üzerindeki yerleşimi kullanıcının belirttiği bölgelere uygun olsun."
    )

    contents.append("\n".join(prompt_parts))

    try:
        response = client.models.generate_content(
            model="gemini-3-pro-image-preview",
            contents=contents,
            config=types.GenerateContentConfig(
                response_modalities=["IMAGE", "TEXT"],
            ),
        )

        result_path = None
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type and part.inline_data.mime_type.startswith("image"):
                result_uid = f"vto_{uuid.uuid4().hex[:12]}.png"
                result_file = GENERATED_DIR / result_uid
                with open(result_file, "wb") as f:
                    f.write(part.inline_data.data)
                result_path = str(result_file.relative_to(BASE_DIR))

        if not result_path:
            return jsonify({"error": "Görsel oluşturulamadı. Lütfen tekrar deneyin."}), 500

        # Save to DB
        gen_id = uuid.uuid4().hex[:16]
        item_ids = [it["id"] for it in items]
        db = get_db()
        db.execute(
            "INSERT INTO generated_outfits VALUES (?,?,?,?,?,?,?)",
            (
                gen_id, model_id, json.dumps(item_ids),
                "\n".join(prompt_parts), json.dumps(data),
                result_path, datetime.now().isoformat()
            ),
        )
        db.commit()
        db.close()

        return jsonify({"id": gen_id, "result_path": result_path})

    except Exception as e:
        return jsonify({"error": f"AI hatası: {str(e)}"}), 500


@app.route("/api/suggest-prompts", methods=["POST"])
def suggest_prompts():
    """Get styling prompt suggestions based on selected items."""
    data = request.json
    item_ids = data.get("item_ids", [])

    db = get_db()
    items = []
    for iid in item_ids:
        item = db.execute("SELECT * FROM wardrobe_items WHERE id=?", (iid,)).fetchone()
        if item:
            items.append(dict(item))
    db.close()

    if not items:
        return jsonify({"suggestions": []})

    outfit_desc = ", ".join([f"{it['name']} ({it['subcategory']}, {it['color']})" for it in items])

    try:
        response = client.models.generate_content(
            model="gemini-3.1-flash-image-preview",
            contents=f"""Bu kıyafet kombinasyonu için 5 farklı stil önerisi ver:
            Kıyafetler: {outfit_desc}

            Her öneri şunları içersin:
            - Poz önerisi
            - Arka plan önerisi
            - Mevsim/atmosfer
            - Işık/gün zamanı
            - Kısa stil notu

            JSON array formatında yanıt ver:
            [{{"pose": "...", "background": "...", "season": "...", "time": "...", "note": "..."}}]
            """,
        )
        text = response.text.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        suggestions = json.loads(text)
        return jsonify({"suggestions": suggestions})
    except Exception:
        return jsonify({"suggestions": [
            {"pose": "Düz duruş", "background": "Beyaz stüdyo", "season": "İlkbahar", "time": "Gündüz", "note": "Klasik lookbook stili"},
            {"pose": "Yürüyüş", "background": "Şehir sokağı", "season": "Sonbahar", "time": "Altın saat", "note": "Street style"},
            {"pose": "Oturma", "background": "Kafe", "season": "Kış", "time": "İç mekan", "note": "Rahat günlük stil"},
        ]})


# Generated outfits
@app.route("/api/generated", methods=["GET"])
def get_generated():
    db = get_db()
    outfits = db.execute("SELECT * FROM generated_outfits ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify([dict(o) for o in outfits])


@app.route("/api/generated/<outfit_id>", methods=["DELETE"])
def delete_generated(outfit_id):
    db = get_db()
    outfit = db.execute("SELECT * FROM generated_outfits WHERE id=?", (outfit_id,)).fetchone()
    if outfit:
        fp = BASE_DIR / outfit["result_path"]
        if fp.exists():
            fp.unlink()
        db.execute("DELETE FROM generated_outfits WHERE id=?", (outfit_id,))
        db.commit()
    db.close()
    return jsonify({"ok": True})


@app.route("/api/analyze-outfit", methods=["POST"])
def analyze_outfit():
    """AI outfit analysis — detailed scoring and critique for men's fashion."""
    data = request.json
    image_path = data.get("image_path", "")
    lang = data.get("lang", "tr")

    if not image_path:
        return jsonify({"error": "No image path provided"}), 400

    full_path = BASE_DIR / image_path
    if not full_path.exists():
        return jsonify({"error": "Image not found"}), 404

    with open(full_path, "rb") as f:
        img_data = f.read()

    lang_instructions = {
        "tr": "Türkçe yanıt ver.",
        "en": "Respond in English.",
        "de": "Antworte auf Deutsch.",
        "fr": "Réponds en français.",
        "es": "Responde en español.",
        "zh": "用中文回答。",
    }
    lang_instruction = lang_instructions.get(lang, "Respond in English.")

    try:
        response = client.models.generate_content(
            model="gemini-3.1-flash-image-preview",
            contents=[
                types.Part.from_bytes(data=img_data, mime_type="image/png"),
                f"""Analyze this men's outfit photo as a professional fashion consultant. {lang_instruction}

Score each criterion out of 10 with detailed comments:

1. **Color Harmony**: Color matching, contrast, tone balance
2. **Style Consistency**: How well pieces match in style (casual/formal/smart casual etc.)
3. **Fit & Silhouette**: How garments fit the body, silhouette balance
4. **Seasonal Appropriateness**: Weather/season suitability
5. **Accessories**: Accessory choice and balance
6. **Trend Awareness**: Proximity to current trends
7. **Overall Impact**: Overall effect and elegance

Respond ONLY in valid JSON format (no markdown, no extra text). All text values (comments, summary, pros, cons, suggestions) must be in the language specified above:
{{
  "overall_score": 8.5,
  "scores": {{
    "color_harmony": {{"score": 8, "comment": "..."}},
    "style_consistency": {{"score": 9, "comment": "..."}},
    "fit_silhouette": {{"score": 7, "comment": "..."}},
    "seasonal": {{"score": 8, "comment": "..."}},
    "accessories": {{"score": 6, "comment": "..."}},
    "trend": {{"score": 8, "comment": "..."}},
    "overall_impact": {{"score": 8, "comment": "..."}}
  }},
  "summary": "2-3 sentence evaluation",
  "pros": ["pro 1", "pro 2", "pro 3"],
  "cons": ["con 1", "con 2"],
  "suggestions": ["suggestion 1", "suggestion 2", "suggestion 3"]
}}"""
            ],
        )

        text = response.text.strip()
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()
        analysis = json.loads(text)
        return jsonify(analysis)

    except Exception as e:
        print(f"Outfit analysis failed: {e}")
        return jsonify({"error": f"Analiz hatası: {str(e)}"}), 500


# ── Pinterest OAuth & API ──────────────────────────────────────────────

def _pin_headers():
    return {"Authorization": f"Bearer {pinterest_state['access_token']}"}


def _download_and_import(img_url, import_as, model_name="Pinterest Model"):
    """Download image from URL and import as item or model."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                       "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    img_resp = requests.get(img_url, headers=headers, timeout=15)
    img_resp.raise_for_status()
    b64 = base64.b64encode(img_resp.content).decode()

    if import_as == "model":
        rel_path, img = save_upload(b64, MODEL_DIR, "model")
        nobg_img = remove_background(img)
        nobg_uid = f"model_nobg_{uuid.uuid4().hex[:12]}.png"
        nobg_path = MODEL_DIR / nobg_uid
        nobg_img.save(nobg_path, "PNG")
        nobg_rel = str(nobg_path.relative_to(BASE_DIR))
        model_id = uuid.uuid4().hex[:16]
        db = get_db()
        db.execute("INSERT INTO body_models VALUES (?,?,?,?)",
                   (model_id, model_name, nobg_rel, datetime.now().isoformat()))
        db.commit()
        db.close()
        return {"ok": True, "type": "model", "id": model_id, "name": model_name, "photo_path": nobg_rel}
    else:
        rel_path, img = save_upload(b64, UPLOAD_DIR, "cloth")
        cat_info = categorize_with_gemini(img)
        redrawn_img = redraw_garment(img)
        ghost_img = remove_background(redrawn_img)
        ghost_uid = f"ghost_{uuid.uuid4().hex[:12]}.png"
        ghost_path = GHOST_DIR / ghost_uid
        ghost_img.save(ghost_path, "PNG")
        ghost_rel = str(ghost_path.relative_to(BASE_DIR))
        item_id = uuid.uuid4().hex[:16]
        db = get_db()
        db.execute(
            "INSERT INTO wardrobe_items VALUES (?,?,?,?,?,?,?,?,?)",
            (item_id, cat_info.get("name", "Kıyafet"), cat_info.get("category", "accessories"),
             cat_info.get("subcategory", "Diğer"), rel_path, ghost_rel,
             cat_info.get("color", ""), 0, datetime.now().isoformat()),
        )
        db.commit()
        db.close()
        return {
            "ok": True, "type": "item", "id": item_id,
            "name": cat_info.get("name", "Kıyafet"),
            "category": cat_info.get("category", "accessories"),
            "subcategory": cat_info.get("subcategory", "Diğer"),
            "color": cat_info.get("color", ""),
            "purchased": 0, "original_path": rel_path, "ghost_path": ghost_rel,
        }


@app.route("/api/pinterest/connect", methods=["POST"])
def pinterest_connect():
    """Save Pinterest app credentials and return OAuth URL."""
    data = request.json
    app_id = (data.get("app_id") or "").strip() or pinterest_state["app_id"]
    app_secret = (data.get("app_secret") or "").strip() or pinterest_state["app_secret"]

    if not app_id or not app_secret:
        return jsonify({"error": "App ID ve App Secret gerekli. .env dosyasına veya ayarlara ekleyin."}), 400

    pinterest_state["app_id"] = app_id
    pinterest_state["app_secret"] = app_secret

    # Build OAuth URL
    redirect_uri = request.url_root.rstrip("/") + "/pinterest/callback"
    state = uuid.uuid4().hex
    session["pinterest_oauth_state"] = state

    auth_url = (
        f"https://www.pinterest.com/oauth/?"
        f"response_type=code"
        f"&client_id={urllib.parse.quote(app_id)}"
        f"&redirect_uri={urllib.parse.quote(redirect_uri)}"
        f"&scope=boards:read,pins:read,user_accounts:read"
        f"&state={state}"
    )
    return jsonify({"auth_url": auth_url})


@app.route("/pinterest/callback")
def pinterest_callback():
    """Handle Pinterest OAuth callback."""
    code = request.args.get("code")
    state = request.args.get("state")

    if not code:
        return "<h2>Pinterest bağlantısı iptal edildi.</h2><script>window.close()</script>"

    # Exchange code for token
    redirect_uri = request.url_root.rstrip("/") + "/pinterest/callback"
    try:
        resp = requests.post(
            "https://api.pinterest.com/v5/oauth/token",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
            },
            auth=(pinterest_state["app_id"], pinterest_state["app_secret"]),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=15,
        )
        resp.raise_for_status()
        token_data = resp.json()
        pinterest_state["access_token"] = token_data.get("access_token", "")

        # Get user info
        user_resp = requests.get(
            "https://api.pinterest.com/v5/user_account",
            headers=_pin_headers(),
            timeout=10,
        )
        if user_resp.ok:
            user_data = user_resp.json()
            pinterest_state["username"] = user_data.get("username", "")

    except Exception as e:
        return f"<h2>Hata: {e}</h2><script>setTimeout(()=>window.close(),3000)</script>"

    return (
        "<!DOCTYPE html><html><body style='background:#0a0a0f;color:#f0f0f5;font-family:sans-serif;"
        "display:flex;align-items:center;justify-content:center;height:100vh;flex-direction:column'>"
        "<h2 style='color:#16a34a'>Pinterest Bağlandı!</h2>"
        f"<p>@{pinterest_state['username']}</p>"
        "<script>window.opener&&window.opener.postMessage({type:'pinterest_connected'},'*');setTimeout(()=>window.close(),1500)</script>"
        "</body></html>"
    )


@app.route("/api/pinterest/status")
def pinterest_status():
    """Check Pinterest connection status."""
    connected = bool(pinterest_state["access_token"])
    has_env = bool(pinterest_state["app_id"] and pinterest_state["app_secret"])
    return jsonify({
        "connected": connected,
        "username": pinterest_state["username"] if connected else "",
        "has_env_credentials": has_env,
    })


@app.route("/api/pinterest/disconnect", methods=["POST"])
def pinterest_disconnect():
    """Disconnect Pinterest account."""
    pinterest_state["access_token"] = ""
    pinterest_state["username"] = ""
    return jsonify({"ok": True})


@app.route("/api/pinterest/boards")
def pinterest_boards():
    """List user's Pinterest boards."""
    if not pinterest_state["access_token"]:
        return jsonify({"error": "Pinterest bağlı değil"}), 401

    try:
        boards = []
        bookmark = ""
        while True:
            url = "https://api.pinterest.com/v5/boards?page_size=25"
            if bookmark:
                url += f"&bookmark={bookmark}"
            resp = requests.get(url, headers=_pin_headers(), timeout=10)
            resp.raise_for_status()
            data = resp.json()
            for b in data.get("items", []):
                cover = ""
                if b.get("media", {}).get("image_cover_url"):
                    cover = b["media"]["image_cover_url"]
                elif b.get("image", {}).get("60x60", {}).get("url"):
                    cover = b["image"]["60x60"]["url"]
                boards.append({
                    "id": b["id"],
                    "name": b.get("name", ""),
                    "description": b.get("description", ""),
                    "pin_count": b.get("pin_count", 0),
                    "cover": cover,
                })
            bookmark = data.get("bookmark", "")
            if not bookmark:
                break
        return jsonify({"boards": boards})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/pinterest/boards/<board_id>/pins")
def pinterest_board_pins(board_id):
    """List pins in a board."""
    if not pinterest_state["access_token"]:
        return jsonify({"error": "Pinterest bağlı değil"}), 401

    bookmark = request.args.get("bookmark", "")
    try:
        url = f"https://api.pinterest.com/v5/boards/{board_id}/pins?page_size=25"
        if bookmark:
            url += f"&bookmark={bookmark}"
        resp = requests.get(url, headers=_pin_headers(), timeout=10)
        resp.raise_for_status()
        data = resp.json()

        pins = []
        for p in data.get("items", []):
            img_url = ""
            if p.get("media", {}).get("images", {}).get("originals", {}).get("url"):
                img_url = p["media"]["images"]["originals"]["url"]
            elif p.get("media", {}).get("images", {}).get("600x", {}).get("url"):
                img_url = p["media"]["images"]["600x"]["url"]
            elif p.get("image", {}).get("original", {}).get("url"):
                img_url = p["image"]["original"]["url"]
            pins.append({
                "id": p.get("id", ""),
                "title": p.get("title", "") or p.get("description", "")[:60] or "Pin",
                "image": img_url,
                "description": p.get("description", ""),
            })
        return jsonify({"pins": pins, "bookmark": data.get("bookmark", "")})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/pinterest/saved")
def pinterest_saved():
    """List user's saved/favorite pins."""
    if not pinterest_state["access_token"]:
        return jsonify({"error": "Pinterest bağlı değil"}), 401

    bookmark = request.args.get("bookmark", "")
    try:
        url = "https://api.pinterest.com/v5/pins?page_size=25"
        if bookmark:
            url += f"&bookmark={bookmark}"
        resp = requests.get(url, headers=_pin_headers(), timeout=10)
        resp.raise_for_status()
        data = resp.json()

        pins = []
        for p in data.get("items", []):
            img_url = ""
            if p.get("media", {}).get("images", {}).get("originals", {}).get("url"):
                img_url = p["media"]["images"]["originals"]["url"]
            elif p.get("media", {}).get("images", {}).get("600x", {}).get("url"):
                img_url = p["media"]["images"]["600x"]["url"]
            elif p.get("image", {}).get("original", {}).get("url"):
                img_url = p["image"]["original"]["url"]
            pins.append({
                "id": p.get("id", ""),
                "title": p.get("title", "") or p.get("description", "")[:60] or "Pin",
                "image": img_url,
                "description": p.get("description", ""),
            })
        return jsonify({"pins": pins, "bookmark": data.get("bookmark", "")})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/pinterest/import-pin", methods=["POST"])
def pinterest_import_pin():
    """Import a pin's image as wardrobe item or model."""
    data = request.json
    img_url = (data.get("image_url") or "").strip()
    import_as = data.get("import_as", "item")
    model_name = data.get("model_name", "Pinterest Model")

    if not img_url:
        return jsonify({"error": "Görsel URL'si gerekli"}), 400

    try:
        result = _download_and_import(img_url, import_as, model_name)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": f"İçe aktarma hatası: {str(e)}"}), 500


@app.route("/api/settings", methods=["POST"])
def update_settings():
    """Update API keys at runtime."""
    global client
    data = request.json
    gemini_key = data.get("gemini_key", "").strip()
    openai_key = data.get("openai_key", "").strip()

    if gemini_key:
        api_keys["gemini"] = gemini_key
        client = genai.Client(api_key=gemini_key)
    else:
        api_keys["gemini"] = DEFAULT_GEMINI_KEY
        client = genai.Client(api_key=DEFAULT_GEMINI_KEY)

    api_keys["openai"] = openai_key

    return jsonify({"ok": True, "gemini_set": bool(gemini_key), "openai_set": bool(openai_key)})


@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Return which keys are configured (not the keys themselves)."""
    return jsonify({
        "gemini_set": bool(api_keys["gemini"]),
        "gemini_from_env": bool(os.getenv("GEMINI_API_KEY")),
        "openai_set": bool(api_keys["openai"]),
        "pinterest_connected": bool(pinterest_state["access_token"]),
        "pinterest_username": pinterest_state["username"],
    })


@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory(BASE_DIR / "static", filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=True)
