"""Monitor screen: opened from the Monitor button, with its own Back button."""
import streamlit as st
import monitor
import telegram


def render():
    if st.button("‹ Back", key="mon_back"):
        st.session_state.page = "home"
        st.rerun()
    st.header("Monitor")
    st.warning("Alerts only work while this page is open, the app is running and your phone screen is on. "
               "Not every stock gets an alert in time. Always check the price in your broker app. Telegram alerts are not built yet.")
    stock = st.text_input("Stock (for example SBIN)", key="mon_stock")
    left, right = st.columns(2)
    target = left.number_input("Target Rs", min_value=0.0, step=1.0, key="mon_target")
    stop = right.number_input("Stop-loss Rs", min_value=0.0, step=1.0, key="mon_stop")
    if st.button("Start monitoring", type="primary", width="stretch", key="mon_start"):
        if not stock.strip():
            st.warning("Enter a stock first.")
        else:
            st.info(monitor.command(f"monitor {stock.strip()} {target:g} {stop:g}") or "Could not start.")
    st.subheader("Watching now")
    watching = st.session_state.get("monitor", {})
    if not watching:
        st.caption("Nothing is being monitored.")
    for name, item in list(watching.items()):
        info, button = st.columns([3, 1])
        info.write(f"**{name}** · target {item.get('target')} · stop {item.get('stop')}")
        if button.button("Stop", key=f"mon_stop_{name}"):
            st.info(monitor.command(f"stop monitoring {name}") or "Stopped.")
    if watching and st.button("Stop all monitoring", type="secondary", width="stretch", key="mon_stop_all"):
        st.info(monitor.command("stop monitoring all") or "Stopped.")
    if st.button("Send test alert to Telegram", key="tg_test"):
        st.info("Sent to Telegram." if telegram.send("Test from Stock Signal Bot. Alerts are working.")
                else "Not sent. Check TELEGRAM_TOKEN and TELEGRAM_CHAT_ID in Secrets.")
    st.caption("Status refreshes when you act. Prices may be delayed. Not financial advice.")
