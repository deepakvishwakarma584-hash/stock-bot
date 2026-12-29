# Stock Signal Bot

A Streamlit chat app for Indian (NSE) stocks. Signals can fail and are not financial advice. It has not been tested with live market data.

## Features in the app
1. Spelling suggestions
2. Stock news and impact
3. AI answers (needs a Gemini key)
4. English and Hinglish
5. Intraday trend, candles, volume, indicators
6. Yearly reports
7. Buy price, stop-loss, target
8. Company details, comparison, export
9. Growth and NPA
10. Every-minute monitoring
11. News, breakout and volume alerts
12. Trailing stop, loss limit, 3 PM reminder, short selling, alert log
13. Voice alerts and commands
14. Teach your own words
15. Live monitor, up to 3 stocks
16. Past-data test and pattern study
17. Reminder buttons
18. Watchlist scan
19. Support and resistance
20. Past-data odds
21. Position size calculator
22. AI brain
23. Brain chart

## Partly built
24. Data delay warning
25. Permanent alert log
26. Signal scorecard
27. Charges calculation
28. Plain-language reasons
29. Market mood check
30. Next 15-minute outlook

## Planned (not in the code)
31. Telegram alerts for the live monitor
32. Circuit limit alert
33. Event warnings
34. Overtrading guard
35. Practice mode
36. Trade journal
37. Daily summary
38. YouTube call checker

## Known bugs
- Monitoring can start by mistake ("add SBIN to watch").
- Unrealistic targets are accepted ("monitor SBIN for 2 days" sets Rs 2).
- Stop-loss is logged every minute while price stays below it.

## Files
`app.py`, `answer.py`, `brain.py`, `brain_view.py`, `company.py`, `extras.py`, `helpers.py`, `local.py`, `monitor.py`, `phone.py`, `signals.py`, `skills.py`, `symbols.py`, `trading_brain.py`, `voice_input.py`, `requirements.txt`

## Deploy
1. Create a GitHub repository (private is safer).
2. Unzip the deploy zip, then use **Add file > Upload files** and commit to `main`.
3. Sign in at https://share.streamlit.io with GitHub and choose **Create app**.
4. Select the repository, branch `main` and main file `app.py`.
5. Add the secrets below, then deploy.

## Secrets (Streamlit settings only, never in GitHub)
```toml
APP_PIN = "choose-a-pin"
GEMINI_API_KEY = "your-key"
# Optional: keeps watchlist and holdings after restarts
DATA_REPO = "username/private-data-repo"
DATA_TOKEN = "github-token-with-access-to-that-repo"
```

## First use
- `help` shows the commands.
- `brain SBIN` shows the AI brain and chart.
- `monitor SBIN 850 780` watches a target and stop-loss (use levels that suit the current price).

Keep a real stop-loss order with your broker and paper trade before using real money.
