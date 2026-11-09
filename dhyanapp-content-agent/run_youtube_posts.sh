#!/bin/bash
# YouTube-sourced Post Generator - Runs daily.
# Picks one eligible bot (3-day cooldown per bot), fetches a short from its
# assigned YouTube channels, generates a post from the transcript via gemma4:cloud,
# and writes it to MongoDB. Engagement is handled automatically by dhyan-triggers.
#
# Multi-host: same copy runs on the MacBook (canonical) and Bangalore. Paths are
# auto-detected instead of hardcoding /Users/epilepto (2026-11-09 daily-from-HQ).
#
# Optional config (env vars, or same-named keys in Mongo config/secrets):
#   YT_DLP_PATH                 override the yt-dlp binary location (auto-detected otherwise)
#   YT_DLP_PROXY                route yt-dlp through a proxy if YouTube blocks the server IP
#                               e.g. http://user:pass@host:port or socks5://host:port
#   YT_DLP_COOKIES              path to a cookies.txt exported for youtube.com
#   YT_DLP_COOKIES_FROM_BROWSER browser name for yt-dlp --cookies-from-browser (e.g. chrome)
#   ALERT_WEBHOOK_URL           Slack-compatible webhook; fires on blocked/exhausted runs
#   DHYANAPP_SERVICES_URL       override the transcript API origin (Bangalore pins 127.0.0.1:8081
#                               so the local Whisper fallback is guaranteed on this host)
# Health heartbeat is written to Mongo bot_config/_id=youtube_post_health (last_success_at).

if [ -d /Users/epilepto/bot_agents/dhyanapp-content-agent ]; then
    AGENT=/Users/epilepto/bot_agents/dhyanapp-content-agent           # MacBook
elif [ -d /home/epilepto-dev/dhyanapp_bot_agents/dhyanapp-content-agent ]; then
    AGENT=/home/epilepto-dev/dhyanapp_bot_agents/dhyanapp-content-agent   # Bangalore
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] no content-agent checkout on this host"; exit 1
fi

# Prefer a pinned transcript origin per host (env wins over the default)
if [ "$SVC_ORIGIN" != "" ]; then export DHYANAPP_SERVICES_URL="$SVC_ORIGIN"; fi
if [ "$(hostname)" = "epilepto-linux-1" ] && [ -z "${DHYANAPP_SERVICES_URL:-}" ]; then
    export DHYANAPP_SERVICES_URL="http://127.0.0.1:8081"
fi

# Agent enablement check
"$AGENT/.venv/bin/python" "$AGENT/check_agent.py" youtube-post-bot || {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] YouTube Post Bot is disabled, skipping."
    exit 0
}

cd "$AGENT"
"$AGENT/.venv/bin/python" youtube_post_generator.py "$@"
