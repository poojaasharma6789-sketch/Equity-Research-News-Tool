# Equity Research News Tool — हिंदी गाइड

## 1. ज़रूरी चीज़ें
- Python 3.10 या नया, इंटरनेट
- Groq API key: https://console.groq.com/keys
- NewsAPI key: https://newsapi.org/

## 2. शुरू करना (Windows)
1. ZIP extract करें, फ़ोल्डर VS Code में खोलें, Terminal खोलें।
2. ये commands चलाएँ:
```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
3. `.env` खोलकर अपनी दोनों keys डालें। `GROQ_MODEL=openai/gpt-oss-120b` रहने दें।
4. चलाएँ: `python -m streamlit run app.py`
5. ब्राउज़र में http://localhost:8501 खोलें।

आसान तरीका: `RUN_WINDOWS.bat` पर double-click करें।

## 3. ज़रूरी बात: Groq मॉडल
PDF में `llama-3.3-70b-versatile` लिखा है, लेकिन Groq ने उसे 16 अगस्त 2026 से free अकाउंट के लिए बंद कर दिया है। इसलिए यहाँ `openai/gpt-oss-120b` डिफ़ॉल्ट है। Sidebar में दूसरा मॉडल भी चुन सकते हैं।

## 4. ऐप में क्या है
- News Research, Company Research, Historical Analysis, Research Insights (4 टैब)
- तारीख, भाषा, sort, वेबसाइट और source फ़िल्टर
- Sentiment analysis, saved queries, .md/.txt/.csv डाउनलोड
- Login (`.env` में `APP_USERS=नाम:पासवर्ड`), खाली रखने पर login बंद

## 5. टेस्ट queries
Artificial intelligence investments, Electric vehicle market, Semiconductor industry, Reliance Industries, Global supply chain disruptions, खाली query (warning), बेतुकी query (no-articles संदेश)।
Offline tests: `python -m unittest discover -s tests -t .`

## 6. सीमाएँ
- NewsAPI free प्लान: 24 घंटे की देरी, 100 requests/दिन, सिर्फ़ लगभग 1 महीना पुरानी खबरें, सिर्फ़ development के लिए (deploy के लिए paid प्लान चाहिए)।
- सिर्फ़ metadata मिलता है, पूरा लेख नहीं। AI की गलती हो सकती है, original लेख में जाँचें।
- यह निवेश सलाह नहीं है।

## 7. समस्या
- Key missing: `.env` में key डालें, ऐप restart करें।
- Model error: sidebar से दूसरा मॉडल चुनें।
- Port busy: `python -m streamlit run app.py --server.port 8502`
- `.env` किसी को न भेजें, GitHub पर न डालें।
