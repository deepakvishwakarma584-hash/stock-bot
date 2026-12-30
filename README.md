# Stock Signal Bot

A Streamlit app for Indian (NSE) stocks. It gives a rule-based lean, alerts, charts and practice trading. Signals can fail. This is not financial advice and has been tested only with stand-in data, not live prices.

## Upload to GitHub
Upload these files to the `main` branch of a private repo. Keep the folder name `.streamlit` with the leading dot.

Code (18 files):
`app.py`, `answer.py`, `brain.py`, `brain_view.py`, `company.py`, `extras.py`, `graphics.py`, `helpers.py`, `local.py`, `monitor.py`, `monitor_page.py`, `phone.py`, `signals.py`, `skills.py`, `symbols.py`, `trading_brain.py`, `voice_input.py`

Also: `requirements.txt`, and `.streamlit/config.toml` (dark theme).

Do not upload `helpers_1.py` (duplicate) or the `stock_bot_docs` folder.

## Deploy on Streamlit Community Cloud
1. Sign in at https://share.streamlit.io with GitHub.
2. Choose **Create app** (or open the app and choose **Manage app → Reboot** after updating files).
3. Repo: your repo. Branch: `main`. Main file: `app.py`.
4. Add secrets in Settings → Secrets (never in GitHub):
```toml
APP_PIN = "choose-a-pin"
GEMINI_API_KEY = "your-key"
# Optional: keeps watchlist and holdings after restarts
DATA_REPO = "username/private-data-repo"
DATA_TOKEN = "github-token-with-access-to-that-repo"
```

## Screens
- **Top panel:** live price, score (lean at +/-4 of 8), eight checks, candle chart with VWAP, entry, stop, target, support and resistance. Refreshes every minute for the last stock you typed or chose.
- **Next 15 min table:** lean for your watchlist.
- **Quick buttons:** open their own page with Back. Stock pages have a stock search box with suggestions. Scorecard, Practice P&L and Stop do not need one.
- **Monitor:** own page with target, stop-loss, Start, watched list, Stop and Stop all.

## Typed commands
`help`, `brain SBIN`, `outlook SBIN TCS`, `charts SBIN`, `scorecard`, `profit`, `practice buy SBIN 10`, `practice sell SBIN`, `monitor SBIN 850 780`, `stop monitoring all`, `news TCS`, `company TCS`.

## Built (tested with stand-in data)
Spelling suggestions, news and impact, AI answers (needs Gemini key), English and Hinglish, intraday indicators, yearly reports, buy/stop/target suggestion, company details and comparison, growth and NPA, every-minute monitoring, breakout and volume alerts, trailing stop, alert log, voice alerts and commands, teach your own words, past-data test and pattern study, AI brain, eight-check score, weak-trend filter, support and resistance, watchlist scan, past-data odds, score meter, RSI, MACD, Nifty comparison, yearly sales and profit, watchlist heatmap, range position, VWAP distance, volume by slot, 1 and 5-minute candles, signal scorecard, practice trading, position size calculator, dark theme.

## Partly built
Plain-language reasons (brain only), market mood (Nifty only), charges (estimate), practice mode (buy then sell, no short selling), data delay warning.

## Not built yet
Telegram alerts for the live monitor, circuit limit alert, event warnings, overtrading guard, trade journal, daily summary, YouTube call checker, four-page layout.

## Known limits
- Prices come from Yahoo Finance and may be late or missing. Check your broker app.
- No market holiday calendar. Trading hours are 9:30 AM to 3:00 PM IST.
- Scorecard and practice records are lost when the app restarts.
- The score rules are untested. Paper trade before using real money.
- Keep a real stop-loss order with your broker.
