"""Streamlit interface for the Equity Research News Tool."""
import os
from collections import Counter
from datetime import date, timedelta

import streamlit as st

import langchain_config as lc
import utils

st.set_page_config(page_title="Equity Research News Tool", page_icon="📰", layout="wide")

# Streamlit Community Cloud secrets -> environment variables
try:
    for key in ("GROQ_API_KEY", "NEWS_API_KEY", "GROQ_MODEL", "APP_USERS"):
        if key in st.secrets:
            os.environ[key] = str(st.secrets[key])
except Exception:
    pass  # no secrets file: .env is used

state = st.session_state


# ------------------------------------------------------------ Authentication

def require_login():
    users = utils.parse_users(os.getenv("APP_USERS"))
    if not users:
        if os.getenv("APP_USERS", "").strip():
            st.error("APP_USERS is set but not valid. Use the format name:password.")
            st.stop()
        return "local"  # login is off until APP_USERS is set
    if state.get("user") in users:
        return state.user
    st.title("Equity Research News Tool")
    if state.get("failed_logins", 0) >= 5:
        st.error("Too many failed attempts. Restart the session to try again.")
        st.stop()
    with st.form("login"):
        name = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            if utils.check_login(users, name, password):
                state.user = name
                st.rerun()
            state.failed_logins = state.get("failed_logins", 0) + 1
            st.error("Wrong username or password.")
    st.stop()


user = require_login()


@st.cache_data(ttl=3600, show_spinner=False)
def available_models(key_present):
    return lc.list_models()


# ------------------------------------------------------------ Sidebar

def use_saved(text):
    state.query = text


with st.sidebar:
    st.header("Research settings")
    models = available_models(lc.has_key("GROQ_API_KEY"))
    preferred = lc.default_model()
    model = st.selectbox(
        "Groq model", models, index=models.index(preferred) if preferred in models else 0
    )
    st.caption(lc.MODEL_NOTES.get(model, "Check quality and price in the Groq console."))

    st.subheader("News filters")
    today = date.today()
    earliest = today - timedelta(days=lc.MAX_HISTORY_DAYS)
    date_from = st.date_input("From date", today - timedelta(days=7), min_value=earliest, max_value=today)
    date_to = st.date_input("To date", today, min_value=earliest, max_value=today)
    language = st.selectbox("Language", ["en", "all"])
    sort_by = st.selectbox(
        "Sort by", ["publishedAt", "relevancy", "popularity"],
        format_func={"publishedAt": "Newest", "relevancy": "Relevance", "popularity": "Popularity"}.get,
    )
    domains = st.text_input("Only these websites (optional)", placeholder="reuters.com, cnbc.com")
    max_articles = st.slider("Maximum articles", 3, 20, 10)

    st.subheader("Saved queries")
    saved = utils.load_queries(user)
    if not saved:
        st.caption("Your searches will appear here.")
    for i, item in enumerate(saved):
        use_col, delete_col = st.columns([5, 1])
        use_col.button(item, key=f"use{i}", on_click=use_saved, args=(item,), use_container_width=True)
        delete_col.button("✕", key=f"del{i}", on_click=utils.delete_query, args=(user, item))

    st.divider()
    st.write("Groq key:", "✅" if lc.has_key("GROQ_API_KEY") else "⚠️ Missing")
    st.write("NewsAPI key:", "✅" if lc.has_key("NEWS_API_KEY") else "⚠️ Missing")
    if user == "local":
        st.caption("Login is off. Set APP_USERS before sharing the app.")
    elif st.button("Log out"):
        state.clear()
        st.rerun()

if date_from > date_to:
    st.sidebar.error("'From date' is after 'To date'.")


def filters(**extra):
    options = dict(
        page_size=max_articles, from_date=date_from.isoformat(), to_date=date_to.isoformat(),
        language=language, sort_by=sort_by, domains=domains.strip() or None,
    )
    options.update(extra)
    return options


# ------------------------------------------------------------ Results

def research(slot, label, query, fetch_options, summarize):
    """Retrieve articles, summarize them and keep the result across reruns."""
    state.pop(slot, None)
    if date_from > date_to:
        st.warning("Fix the date range in the sidebar.")
        return
    try:
        with st.spinner("Retrieving news articles..."):
            articles = lc.get_news_articles(query, **fetch_options)
        if not articles:
            st.warning("No relevant news articles found. Try a broader query or a longer date range.")
            return
        # Keep the articles even if the summary step fails.
        state[slot] = {"label": label, "articles": articles, "summary": "", "sentiment": None}
        with st.spinner("Generating news summary..."):
            state[slot]["summary"] = utils.strip_images(summarize(lc.summarize_articles(articles)))
    except Exception as exc:
        st.error(lc.friendly_error(exc))


def show_results(slot):
    result = state.get(slot)
    if not result:
        return
    articles = result["articles"]
    st.success(f"Retrieved {len(articles)} article(s) for: {utils.escape_markdown(result['label'])}")

    if result["summary"]:
        st.write("### News Summary")
        st.markdown(result["summary"])
        st.info("AI-generated research support. Verify important claims in the original articles. "
                "This is not investment advice.")

    if st.button("Analyze sentiment", key=f"{slot}_sentiment_button"):
        try:
            with st.spinner("Analyzing sentiment..."):
                result["sentiment"] = lc.analyze_sentiment(result["label"], articles, model)
        except Exception as exc:
            st.error(lc.friendly_error(exc))
    sentiment = result["sentiment"]
    if sentiment:
        counts = Counter(row["sentiment"] for row in sentiment)
        for column, name in zip(st.columns(4), ("Positive", "Neutral", "Negative", "Unclear")):
            column.metric(name, counts.get(name, 0))
        st.caption("Tone is estimated by the model from headlines and descriptions only.")

    a, b, c = st.columns(3)
    title = f"Research: {result['label']}"
    if result["summary"]:
        report = utils.report_markdown(title, result["summary"], articles)
        a.download_button("Download summary (.md)", report, "research_summary.md", key=f"{slot}_md")
        b.download_button("Download summary (.txt)", report, "research_summary.txt", key=f"{slot}_txt")
    c.download_button("Download articles (.csv)", utils.articles_to_csv(articles, sentiment),
                      "articles.csv", "text/csv", key=f"{slot}_csv")

    st.write("### Articles")
    names = [(x.get("source") or {}).get("name") or "Unknown source" for x in articles]
    chosen = st.multiselect("Filter by source", sorted(set(names)), placeholder="All sources",
                            key=f"{slot}_sources")
    for i, article in enumerate(articles):
        if chosen and names[i] not in chosen:
            continue
        with st.container(border=True):
            image_col, text_col = st.columns([1, 4])
            image = utils.safe_url(article.get("urlToImage"))
            if image:
                image_col.markdown(f'![]({image.replace(" ", "%20").replace(")", "%29")})')
            text_col.markdown(f"**{utils.escape_markdown(article.get('title') or 'Title unavailable')}**")
            text_col.caption(
                f"{utils.escape_markdown(names[i])} | {article.get('publishedAt') or 'Date unavailable'}"
            )
            text_col.text(article.get("description") or "Description unavailable")
            if sentiment:
                text_col.caption(utils.escape_markdown(
                    f"Sentiment: {sentiment[i]['sentiment']}. {sentiment[i]['reason']}"
                ))
            url = utils.safe_url(article.get("url"))
            if url:
                text_col.link_button("Read original article", url)

    with st.expander("View Retrieved Articles"):
        st.text(lc.summarize_articles(articles))


# ------------------------------------------------------------ Page

st.title("Equity Research News Tool")
st.write("Retrieve and summarize recent news using Groq.")

news_tab, company_tab, history_tab, insight_tab = st.tabs(
    ["News Research", "Company Research", "Historical Analysis", "Research Insights"]
)

with news_tab:
    query = st.text_input("Research Query", key="query",
                          placeholder="Enter a company, industry, or market topic")
    if st.button("Get News", type="primary"):
        query = query.strip()
        if not query:
            st.warning("Please enter a research query.")
        else:
            utils.save_query(user, query)
            research("news", query, query, filters(),
                     lambda text: lc.llm_chain.invoke(
                         {"query": query, "summaries": text, "model": model}))
    show_results("news")

with company_tab:
    company = st.text_input("Company name", placeholder="Reliance Industries")
    ticker = st.text_input("Ticker (optional)", placeholder="RELIANCE")
    focus = st.multiselect(
        "Focus areas",
        ["Earnings", "Mergers and acquisitions", "Regulation", "Products", "Management", "Risks"],
        default=["Earnings", "Risks"],
    )
    headline_only = st.checkbox("Only headlines that name the company", value=False)
    if st.button("Research Company"):
        name = company.replace('"', "").strip()
        symbol = ticker.replace('"', "").strip()
        if not name:
            st.warning("Please enter a company name.")
        else:
            search = f'"{name}" OR "{symbol}"' if symbol else f'"{name}"'
            research("company", name, search, filters(title_only=headline_only),
                     lambda text: lc.build_company_brief(name, focus, text, model))
    show_results("company")

with history_tab:
    st.caption("Compares coverage across periods of your sidebar date range. "
               "NewsAPI's free plan reaches about one month back. Each period uses one request.")
    topic = st.text_input("Topic or company", placeholder="Semiconductor industry")
    parts = st.slider("Number of periods", 2, 6, 4)
    if st.button("Analyze History"):
        if not topic.strip():
            st.warning("Please enter a topic.")
        elif date_from > date_to:
            st.warning("Fix the date range in the sidebar.")
        else:
            state.pop("history", None)
            try:
                with st.spinner("Retrieving news for each period..."):
                    history = lc.get_history(topic.strip(), date_from, date_to, parts, language)
                if not any(p["articles"] for p in history):
                    st.warning("No relevant news articles found.")
                else:
                    state.history = {"topic": topic.strip(), "periods": history, "summary": ""}
                    with st.spinner("Comparing periods..."):
                        state.history["summary"] = utils.strip_images(
                            lc.build_history_analysis(topic.strip(), history, model))
            except Exception as exc:
                st.error(lc.friendly_error(exc))
    if "history" in state:
        periods = state.history["periods"]
        st.write("### Matching articles per period")
        st.bar_chart(
            {"Period": [f"{i + 1}. {p['label']}" for i, p in enumerate(periods)],
             "Articles": [p["total"] for p in periods]},
            x="Period", y="Articles",
        )
        if state.history["summary"]:
            st.markdown(state.history["summary"])
            all_articles = [a for p in periods for a in p["articles"]]
            st.download_button(
                "Download analysis (.md)",
                utils.report_markdown(f"History: {state.history['topic']}",
                                      state.history["summary"], all_articles),
                "history_analysis.md",
            )

with insight_tab:
    st.caption("Suggests what to research. This tab does not retrieve live news.")
    idea = st.text_input("Query", placeholder="Electric vehicle market")
    if st.button("Get Research Insights"):
        if not idea.strip():
            st.warning("Please enter a query.")
        else:
            state.pop("insights", None)
            try:
                with st.spinner("Generating insights..."):
                    state.insights = utils.strip_images(lc.get_research_insights(idea.strip(), model))
            except Exception as exc:
                st.error(lc.friendly_error(exc))
    if "insights" in state:
        st.write("### Research Insights:")
        st.markdown(state.insights)
