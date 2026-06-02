# Contributing to Gardrop

Thanks for your interest in improving Gardrop! 🎉

## Development setup

```bash
git clone https://github.com/mcanince2/gardrop.git
cd gardrop

python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # add your Gemini key
python app.py                 # http://localhost:5050
```

The SQLite database and image folders are created automatically on first run.

## Guidelines

- Keep pull requests focused — one feature or fix per PR.
- Match the existing code style (Python: PEP 8-ish, vanilla JS in the template).
- **Never commit secrets.** Check that `.env`, `wardrobe.db`, and `static/`
  uploads stay out of your commits (they are git-ignored by default).
- New garment categories, better AI prompts, and UI polish are all welcome.

## Reporting bugs / requesting features

Use the issue templates — they help us reproduce and prioritize quickly.

## Code of Conduct

This project follows our [Code of Conduct](.github/CODE_OF_CONDUCT.md).
