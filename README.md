# Stock Signal Bot

A Streamlit app for Indian (NSE) stocks. Signals can fail and are not financial advice. Tested with stand-in data only, not live market prices.

## Deploy
1. Unzip the deploy zip. Upload every file to the `main` branch of a GitHub repo (private recommended). Do not upload `helpers_1.py`.
2. At https://share.streamlit.io choose **Create app** (or **Manage app > Reboot** if it exists). Repo `main`, main file `app.py`.
3. Add secrets in Streamlit settings only, never in GitHub:
```toml
APP_PIN = "choose-a-pin"
GEMINI_API_KEY = "your-key"
# Optional, keeps watchlist and alert log after restarts
DATA_REPO = "username/private-data-repo"
DATA_TOKEN = "github-token-with-access-to-that-repo"
```

## Screens
- **Live (top of app):** live price, score (lean at +/-4 of 8), eight checks, candle chart with VWAP, entry, stop, target, support and resistance. Refreshes every minute.
- **Next stock:** moves the quick buttons to the next watchlist stock (or SBIN, TCS, RELIANCE, INFY, HDFCBANK).
- **Quick buttons:** each opens its own page with a Back button. Monitor opens the Monitor page (start, watch list, stop, stop all).
- **Typed commands:** `help`, `brain SBIN`, `outlook SBIN TCS`, `charts SBIN`, `scorecard`, `profit`, `practice buy SBIN 10`, `practice sell SBIN`, `monitor SBIN 850 780`, `stop monitoring all`.

## Built (not tested on live data)
Spelling suggestions, news and impact, AI answers (needs Gemini key), English and Hinglish, intraday indicators, yearly reports, buy/stop/target suggestion, company details and comparison, growth and NPA, every-minute monitoring, breakout and volume alerts, trailing stop, alert log, voice alerts and commands, teach your own words, past-data test and pattern study, AI brain, score meter, RSI and MACD, Nifty comparison, yearly sales and profit, watchlist heatmap, 1 and 5-minute candles, signal scorecard (needs saved calls), practice trading (buy then sell, estimated charges), position size calculator, Next stock button, Stop all button.

Word matching: common words that are also tickers (idea, good, next, hero, well, sail, one, mood, gold, power) no longer count as stocks by themselves. Type the company name instead.

## Partly built
Plain-language reasons (brain only), market mood (no sector check), data delay warning, charges (estimate), practice mode (no short selling).

## Not built yet
Telegram alerts for the live monitor, circuit limit alert, event warnings, overtrading guard, trade journal, daily summary, YouTube call checker, four-page layout.

## Known limits
- Prices come from Yahoo Finance and may be late or missing. Check your broker app.
- Scorecard and practice records are stored in local files and are lost when the app restarts.
- No market holiday calendar. Trading hours are 9:30 AM to 3:00 PM IST.
- The score is an untested rule set, not a prediction. Paper trade first.

Keep a real stop-loss order with your broker.
