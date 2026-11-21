LTCMiner Telegram Bot - Render deployment

Render settings:
Build Command: pip install -r requirements.txt
Start Command: python ltcminer_bot.py
Environment Variables:
  BOT_TOKEN = your BotFather token
  DATABASE_URL = (opsiyonel ama ÖNERİLİR) Render PostgreSQL connection string

UptimeRobot URL: https://YOUR-RENDER-SERVICE.onrender.com/health
Monitor type: HTTP(s)

=== ÖNEMLİ: Kullanıcı verilerinin silinmemesi ===
Render free servislerde disk geçicidir. Her redeploy'da SQLite dosyası silinir.
Kalıcı kullanıcı listesi için:
1. Render Dashboard → New → PostgreSQL (free) oluştur
2. Oluşan DATABASE_URL değerini bot servisinin Environment değişkenlerine ekle
3. Redeploy et
Bundan sonra kullanıcılar silinmez.

=== Broadcast (fotoğraflı) ===
1) Sadece metin: /broadcast mesajınız
2) Fotoğraflı: Fotoğraf seç → Caption'a yaz: /broadcast mesajınız → Gönder
3) Yanıtla: Bir fotoğrafa yanıt ver → /broadcast mesajınız

Never upload your bot token or .env file to GitHub.
