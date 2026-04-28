# whitehacker_bot

`whitehacker_bot` — bu `aiogram` va `SQLite` asosida yozilgan Robotnic ro'yxatdan o'tkazish va CRM boshqaruv boti.

## Imkoniyatlar

- Uzbek tilidagi foydalanuvchi ro'yxatdan o'tish oqimi
- Majburiy kanallarga a'zolikni tekshirish
- Admin panel, lead pipeline va status boshqaruvi
- Izohlar, broadcast va Excel eksport
- `sqlite3` orqali yengil local database
- Rate limiting va xatolarni superadminlarga yuborish

## O'rnatish

### 1. `@BotFather` orqali bot yaratish

1. Telegram'da `@BotFather` ga kiring.
2. `/newbot` buyrug'ini yuboring.
3. Bot nomi va username kiriting.
4. Berilgan token'ni saqlab oling.

### 2. SQLite database

Bu loyiha endi `sqlite3` ishlatadi. Alohida database server o'rnatish shart emas.
Database fayl avtomatik yaratiladi.

### 3. `.env` faylni sozlash

`.env.example` dan nusxa olib `.env` yarating:

```bash
cp .env.example .env
```

Keyin quyidagi qiymatlarni to'ldiring:

- `BOT_TOKEN` — `@BotFather` bergan bot token
- `DATABASE_PATH` — SQLite database fayli yo'li
- `SUPERADMIN_IDS` — superadmin Telegram ID lar ro'yxati, vergul bilan ajratiladi

Namuna:

```env
BOT_TOKEN=your_bot_token_here
DATABASE_PATH=data/whitehacker_bot.db
SUPERADMIN_IDS=123456789,987654321
```

### 4. Kutubxonalarni o'rnatish

```bash
pip install -r requirements.txt
```

### 5. Botni ishga tushirish

```bash
python -m bot.main
```

Webhook bilan ishlatish uchun `.env` ga quyidagilarni qo'shing:

```env
WEBHOOK_BASE_URL=https://your-domain.com
WEBHOOK_PATH=/telegram/webhook
WEBHOOK_HOST=127.0.0.1
WEBHOOK_PORT=8080
WEBHOOK_SECRET=strong_random_secret
WEBHOOK_IP_ADDRESS=13.53.194.153
```

`WEBHOOK_BASE_URL` berilsa bot webhook rejimida ishga tushadi. Bo'sh qoldirilsa polling ishlaydi.
`WEBHOOK_IP_ADDRESS` ixtiyoriy, lekin DNS yangi yangilanganda Telegram webhook'ni tezroq qabul qilishi uchun foydali.

## Muhim eslatmalar

- Bot majburiy kanallarni tekshira olishi uchun u kanalga admin qilib qo'shilgan bo'lishi kerak.
- Bot birinchi ishga tushganda kerakli jadvallarni avtomatik yaratadi.
- `.env` dagi `SUPERADMIN_IDS` qiymatlari startup vaqtida `admins` jadvaliga kiritiladi.
- Yangi admin qo'shish uchun:
  - `/addadmin {telegram_id}`
  - `/removeadmin {telegram_id}`
  - `/admins`

## Loyihani ishga tushirish tekshiruvi

- `.env` ichidagi `DATABASE_PATH` to'g'ri ekanini tekshiring
- `.env` to'g'ri to'ldirilganini tekshiring
- `pip install -r requirements.txt` bajarilgan bo'lsin
- Bot token faol bo'lsin
- `python -m bot.main` orqali ishga tushiring
