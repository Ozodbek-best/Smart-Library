# Smart Library — avtomatlashtirilgan kutubxona
Python 3.10+ va SQLite, HTML/CSS/JavaScript. Tashqi paketlar talab qilinmaydi.

## Windows
ZIP faylni oching. Python o‘rnatilgan bo‘lsa START.bat faylini ikki marta bosing yoki terminalda `python app.py` buyrug‘ini ishlating. Brauzer: http://127.0.0.1:8000. Serverni Ctrl+C bilan to‘xtating. Linux/macOS: `python3 app.py`.

## Demo hisoblar
| Login | Parol | Rol |
|---|---|---|
| admin | Admin2026! | Administrator |
| operator | Operator2026! | Kutubxonachi |
| reader | Reader2026! | Kitobxon |

Ma’lumotlar `data/library.db` fayliga avtomatik yoziladi. Demo katalogda 12 nom, 24 nusxa. Dastlabki kitob ma’lumotlari o‘quv namunalari, bibliografik jihatdan tekshirilmagan. Muqovalar tipografik maket. Har bir nusxaning inventar raqami alohida. Bandlov FIFO navbat asosida ishlaydi. 14 kunlik berish va bir marta 14 kun uzaytirish qoidasi tanlangan.

## Test
`python -m unittest discover -s tests -v` — vaqtinchalik alohida SQLite bazasida testlarni ishga tushiradi. `docs/test-results.txt` — bajarilgan test natijasi.

## Git
`git log --oneline`, `git status`, `git branch`, `git diff`. `.gitignore` bazani va maxfiy konfiguratsiyani repozitoriyga kiritmaydi. PORT va LIBRARY_DATA muhit o‘zgaruvchilari orqali konfiguratsiya qilinadi.

## Cheklovlar
Lokal o‘quv prototipi, internetga joylashtirilmagan. Demo parollarni ishlab chiqarishda ishlatmang. HTTPS, login rate-limit, parol almashtirish, tashqi Telegram/SMS/email, ISBN API, haqiqiy PDF/EPUB fond, AI, QR/shtrix-kod grafik generatsiyasi va kamera skaneri hali ulanmagan. Skaner klaviatura sifatida inventar raqamini kiritishi mumkin. Xabarnoma kabinet ichida. Backup server ishlaganda har 24 soatda va ishga tushishda; bir kunlik nusxa qayta yoziladi. Tashqi backup va tiklash sinovi production uchun zarur. XSS himoyasi HTML escaping va CSP orqali, to‘liq xavfsizlik auditi o‘tkazilmagan. A’zo va katalog tahrirlash hozircha mavjud emas. Tashriflar statistikasi loginlar sonidir.
