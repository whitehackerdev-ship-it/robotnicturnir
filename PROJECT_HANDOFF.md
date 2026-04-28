# whitehacker_bot — Handoff va Davom Ettirish Fayli

## 1. Loyihani ishga tushirish

Loyiha root papkasi:

```bash
cd "/Users/whitehacker/Desktop/Real Work/Turnirbot/whitehacker_bot"
```

`.env` hozircha mavjud emas. Avval uni yarating:

```bash
cp .env.example .env
```

Keyin `.env` ichini to'ldiring:

```env
BOT_TOKEN=your_real_bot_token
DATABASE_PATH=data/whitehacker_bot.db
SUPERADMIN_IDS=123456789,987654321
```

Kutubxonalarni o'rnating:

```bash
pip install -r requirements.txt
```

Botni ishga tushirish:

```bash
python -m bot.main
```

Agar `python` ishlamasa:

```bash
python3 -m bot.main
```

## 2. Admin login / parol haqida muhim izoh

Bu loyihada **admin login-parol tizimi yo'q**.

Admin access quyidagicha ishlaydi:

- `SUPERADMIN_IDS` — `.env` ichida beriladi
- startup paytida bu ID lar `admins` jadvaliga yoziladi
- oddiy adminlar `/addadmin {telegram_id}` orqali qo'shiladi
- oddiy adminlarni `/removeadmin {telegram_id}` orqali o'chirish mumkin
- adminlar ro'yxati `/admins` bilan ko'riladi

Demak:

- `login` yo'q
- `parol` yo'q
- access faqat Telegram `user_id` orqali boshqariladi

## 3. Hozir loyiha qaysi holatda

Loyiha katta qismi tayyor va strukturasi ishlashga yaqin.

Tayyor qilingan asosiy bloklar:

- Uzbek tilidagi foydalanuvchi ro'yxatdan o'tish oqimi
- kanalga a'zolikni tekshirish
- `participants`, `channels`, `admins`, `broadcast_log` va boshqa jadvallar
- admin panel
- ishtirokchilar ro'yxati
- participant search
- participant profile
- lead CRM pipeline:
  - `new`
  - `contacted`
  - `confirmed`
  - `rejected`
- lead note yozish
- lead status o'zgartirish
- broadcast yuborish
- Excel eksport
- batafsil statistika
- rate limiting middleware
- global error handling middleware
- adminlarni boshqarish komandalar

## 4. Asosiy fayllar va ularning vazifasi

### Core

- `bot/main.py`
  - startup
  - DB ulanish
  - middleware ulash
  - routerlarni ro'yxatdan o'tkazish

- `bot/config.py`
  - `.env` dan config o'qish

- `bot/filters.py`
  - `IsAdmin`
  - `IsSuperAdmin`
  - `PrivateChatFilter`

### User flow

- `bot/handlers/user/start.py`
  - `/start`

- `bot/handlers/user/registration.py`
  - registration FSM
  - channel check
  - confirm flow

- `bot/keyboards/user_kb.py`
  - foydalanuvchi knopkalari

### Admin flow

- `bot/handlers/admin/panel.py`
  - `/admin`
  - `/addadmin`
  - `/removeadmin`
  - `/admins`
  - admin panel stats

- `bot/handlers/admin/channels.py`
  - kanal qo'shish/o'chirish

- `bot/handlers/admin/participants.py`
  - participant list
  - search
  - export

- `bot/handlers/admin/leads.py`
  - lead dashboard
  - lead filter
  - lead detail
  - lead status update
  - lead note
  - `/leads`
  - `/cancel`

- `bot/handlers/admin/broadcast.py`
  - hammaga xabar yuborish

### Utils

- `bot/utils/db.py`
  - barcha asosiy SQL va DB helperlar

- `bot/utils/export.py`
  - Excel report yaratish

- `bot/utils/channel_check.py`
  - kanallarni tekshirish

- `bot/utils/rate_limit.py`
  - in-memory rate limiter

- `bot/utils/sanitize.py`
  - input sanitization

- `bot/middlewares.py`
  - rate limiting middleware
  - error handling middleware

## 5. Hozirgi texnik qarorlar

- framework: `aiogram`
- database: `SQLite`
- driver: `sqlite3`
- excel export: `openpyxl`
- FSM storage: `MemoryStorage`
- rate limit: 5 message / 10 sekund / user
- admin access: Telegram ID asosida

## 6. Qilingan xavfsizlik ishlari

- foydalanuvchi inputlari sanitize qilinadi
- HTML teglar kesib tashlanadi
- uzunlik limitlari bor:
  - ism: 64
  - familiya: 64
  - telefon: 20
  - admin note: 500
  - broadcast: 4096
- global error middleware superadminlarga xato yuboradi
- user routerlarda rate limiting bor

## 7. Potensial muhim eslatmalar

- `.env` yo'q, demak hozir botni real ishga tushirish uchun avval `.env` yaratish kerak
- SQLite fayli avtomatik yaratiladi
- Telegram token haqiqiy bo'lishi kerak
- bot kanallarda member/admin bo'lishi kerak
- `MemoryStorage` ishlatilgan, restart bo'lsa FSM state yo'qoladi

## 8. Yangi conversation’da davom ettirish uchun prompt

Quyidagi matnni yangi conversation’da yuborish mumkin:

```text
Iltimos, PROJECT_HANDOFF.md faylini asosiy kontekst sifatida o‘qib chiqing va whitehacker_bot loyihasini shu holatdan davom ettiring. Avval mavjud kodni tekshirib, keyin qolgan integration yoki runtime kamchiliklarni yakunlang.
```

## 9. Keyingi tavsiya etiladigan ishlar

Eng foydali keyingi qadamlar:

1. Real `.env` yaratish
2. `pip install -r requirements.txt`
3. `python -m bot.main` bilan ishga tushirish
4. Runtime xatolarni tekshirish
5. Real Telegram botda:
   - `/start`
   - registration
   - `/admin`
   - `/leads`
   - `/addadmin`
   - export
   - broadcast
   ni test qilish

## 10. Hozirgi holat bo'yicha qisqa xulosa

Loyiha skeleton emas, ancha to'liq holatga kelgan.
Asosiy business logic yozilgan.
Eng muhim keyingi qadam — real environment bilan ishga tushirib end-to-end test qilish.
