LTCMiner Telegram Bot - Render deployment

Render settings:
Build Command: pip install -r requirements.txt
Start Command: python ltcminer_bot.py
Environment Variable: BOT_TOKEN = your NEW BotFather token

UptimeRobot URL: https://YOUR-RENDER-SERVICE.onrender.com/health
Monitor type: HTTP(s)

Never upload your bot token or .env file to GitHub.
Free Render services may sleep; UptimeRobot checks do not guarantee uninterrupted uptime.
SQLite data may be lost on redeploy/restart on a free service because its filesystem is ephemeral.
