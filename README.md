# bms_watch
Pings you (Telegram / ntfy) when bookings open for a movie on a date at your cinema(s).

    pip install -r requirements.txt
    python bms_watch.py venues BANG pvr                      # find cinema codes
    export NTFY_TOPIC=some-random-topic                      # install the ntfy app, subscribe to it
    # or: export TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=...
    python bms_watch.py watch --movie "avatar" --date 20261219 --region BANG --cinema PVBL --cinema INBL

Polls every 30 min, alerts once per cinema, exits after first alert (--keep-going to stay alive).
Run on your own machine or a home server: BMS tends to block datacenter IPs.
Based on deCodeIt/book-my-show-notification (GPL-3.0).
