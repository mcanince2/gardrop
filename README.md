<p align="center">
  <img src="assets/banner.png" alt="Gardrop" width="100%">
</p>

<h1 align="center">Gardrop</h1>

<p align="center">
  A personal AI wardrobe — photograph your clothes, build a digital closet,
  and preview full outfits on an AI-generated model with <b>virtual try-on</b>.
</p>

<p align="center">
  <a href="https://github.com/mcanince2/gardrop/actions/workflows/ci.yml"><img src="https://github.com/mcanince2/gardrop/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/flask-3.x-000000.svg" alt="Flask">
  <img src="https://img.shields.io/badge/AI-Google%20Gemini-ff7a59.svg" alt="Gemini">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="License: MIT">
</p>

---

## ✨ Features

- **Digital wardrobe** — snap a photo of any garment and it's added to your closet.
- **Auto background removal** — clothes are cut out cleanly with [`rembg`](https://github.com/danielgatis/rembg).
- **Ghost-mannequin & model generation** — Gemini turns flat photos into clean product shots and on-model looks.
- **Virtual try-on** — combine items into a full outfit and preview them on an AI model.
- **Outfit generation & saving** — build, generate and keep your favorite combinations.
- **Pinterest import** *(optional)* — pull clothing photos straight from your boards.
- **Local-first** — everything runs on your machine in a SQLite database; no cloud account required.

## 📸 Screenshots

<p align="center">
  <img src="assets/screenshots/wardrobe.png" alt="Gardrop wardrobe & virtual try-on" width="100%">
</p>

<p align="center"><i>Your digital closet — browse items by category, build outfits, and preview them on an AI model.</i></p>

## 📦 Requirements

- Python 3.10+
- A free [Google Gemini API key](https://aistudio.google.com/apikey)

## 🚀 Quick Start

```bash
# 1. Clone
git clone https://github.com/mcanince2/gardrop.git
cd gardrop

# 2. (recommended) create a virtual environment
python3 -m venv venv && source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure your API key (see below)
cp .env.example .env
#   then open .env and paste your Gemini key

# 5. Run
python app.py
```

Open **http://localhost:5050** in your browser. The SQLite database and image
folders are created automatically on first run.

## 🔑 API Keys & `.env`

Gardrop reads its keys from a local **`.env`** file, which is **git-ignored** and
never committed. Copy the template and fill it in:

```bash
cp .env.example .env
```

```ini
# .env
GEMINI_API_KEY=your-gemini-key-here     # required — https://aistudio.google.com/apikey
PINTEREST_APP_ID=                        # optional — for Pinterest import
PINTEREST_APP_SECRET=                    # optional
```

> 💡 You can also enter your keys at runtime from the in-app **Settings** panel
> instead of using `.env` — handy if you don't want to touch files.

**Where to get the keys**
- **Gemini (required):** https://aistudio.google.com/apikey — free tier available.
- **Pinterest (optional):** create an app at https://developers.pinterest.com/apps/
  and copy the App ID & secret. Skip this entirely if you don't need Pinterest import.

## 🗂️ Project Structure

```
gardrop/
├── app.py               # Flask app: routes, AI calls, SQLite, image pipeline
├── templates/
│   └── index.html       # Single-page UI
├── static/              # Generated images (uploads/ghosts/models/generated) — auto-created
├── requirements.txt
├── .env.example         # Copy to .env and add your keys
└── wardrobe.db          # SQLite DB — auto-created, git-ignored
```

## 🛠️ Tech

Flask · Google Gemini (`google-genai`) · Pillow · rembg / onnxruntime · SQLite · vanilla JS frontend.

## 🤝 Contributing

Pull requests and issues are welcome — new garment categories, better prompts, and
UI polish are all appreciated.

## 📄 License

[MIT](LICENSE) © 2026 mcanince2
