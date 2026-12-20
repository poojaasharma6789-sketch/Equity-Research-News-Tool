# Equity Research News Tool

Streamlit app that fetches news with NewsAPI and writes grounded equity-research summaries with LangChain and Groq.

## Features
- News Research: query -> NewsAPI -> LangChain prompt -> Groq summary (executive summary, developments, implications, risks, sources)
- Company Research (company, ticker, focus areas), Historical Analysis (coverage per period with chart), Research Insights (no live news)
- Filters: dates, language, sort, websites, source filter, article count; article cards with images and links
- Sentiment analysis, saved queries, downloads (.md, .txt, .csv)
- Model selection from the models your Groq account offers
- Optional login (`APP_USERS`), clear error messages

## Setup
1. Python 3.10+; `python -m venv .venv` and activate it.
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add `GROQ_API_KEY` and `NEWS_API_KEY` (never commit `.env`).
4. `python -m streamlit run app.py`

Windows: double-click `RUN_WINDOWS.bat`. Mac/Linux: `./RUN_MAC_LINUX.sh`.

## Groq model
The guide uses `llama-3.3-70b-versatile`. Groq retired it for free/developer accounts on 16 Aug 2026, so the default is `openai/gpt-oss-120b`. Change `GROQ_MODEL` or use the sidebar selector. Model lists change; check https://console.groq.com/docs/models.

## Workflow
User query -> Streamlit -> NewsAPI -> article metadata -> LangChain prompt -> Groq LLM -> summary and sources.

## Tests
`python -m unittest discover -s tests -t .` (offline; APIs are faked, 14 tests).

## Deployment
Put keys in the platform's secrets (see `.streamlit/secrets.toml.example`), set `APP_USERS` for login. Never commit keys.
NewsAPI's free Developer plan is for development only (not staging or production), has a 24-hour article delay, 100 requests/day and about one month of history. A public deployment needs a paid plan.

## Limitations
NewsAPI gives metadata and short descriptions, not full articles. AI output can be wrong: verify against the original articles. Sentiment is a rough estimate. Not investment advice. Live API runs were not tested here (no keys); the app logic is tested with fakes.
