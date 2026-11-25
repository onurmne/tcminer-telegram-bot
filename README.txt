LTCMiner Telegram Bot - Render deployment

Render settings:
Build Command: pip install -r requirements.txt
Start Command: python ltcminer_bot.py

Environment Variables (Render → Environment):
  BOT_TOKEN      = BotFather token (zorunlu)
  DATABASE_URL   = PostgreSQL connection string (kalıcı kullanıcı için ÖNERİLİR)
  REFERRAL_URL   = Referral / kayıt linkin (opsiyonel, yoksa kod içindeki varsayılan kullanılır)

UptimeRobot URL: https://YOUR-RENDER-SERVICE.onrender.com/health

=== Kullanıcılar silinmesin diye (ÖNEMLİ) ===
1. Render Dashboard → New → PostgreSQL (Free) oluştur
2. Veritabanı → Connections → Internal Database URL kopyala
3. Bot servisi → Environment → DATABASE_URL ekle
4. Save + Manual Deploy
5. Bota /stats yaz → "PostgreSQL (kalıcı ✅)" görmelisin

=== Link değiştirme (kullanıcı kaybetmeden) ===
1. Render → bot servisi → Environment
2. REFERRAL_URL = yeni linkin
3. Save Changes (servis yeniden başlar, Postgres varsa kullanıcılar kalır)
Kod değiştirmene gerek yok.

=== Broadcast ===
- Metin: /broadcast mesaj
- Fotoğraf: Caption'a /broadcast mesaj yazıp gönder
- Yanıt: Fotoğrafa yanıt + /broadcast mesaj

Never upload bot token to GitHub.
