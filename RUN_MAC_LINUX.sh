#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
if grep -qE 'your-groq-api-key|your-newsapi-key' .env; then
  echo "Add your Groq and NewsAPI keys in .env, then run this script again."
  exit 0
fi
python -m streamlit run app.py
