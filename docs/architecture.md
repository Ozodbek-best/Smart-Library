# Arxitektura va amaliy topshiriqlar
Brauzer (HTML/CSS/JS) → HTTP JSON API (Python) → SQLite.
Users 1:N Loans; Books 1:N Copies; Copies 1:N Loans; Users 1:N Reservations; Books 1:N Reservations; Users 1:N Sessions, Audit, Visits.

4-amaliy: PBKDF2-SHA256, salt, HttpOnly/SameSite cookie, server-side RBAC, CSRF token, parametrli SQL, HTML escaping, CSP. Qoldiq risk: demo parol, HTTP, brute force, backup lokal diskda.
5-amaliy: tests/test_system.py — oq quti (password), qora quti (HTTP API); natija docs/test-results.txt. UI qo‘lda sinov: login, katalog, bandlash, operator berishi, qaytarishi, admin backup.
6-amaliy: Git tarixi, .gitignore, PORT/LIBRARY_DATA konfiguratsiyasi. Metrikalar uchun kod qatorlari, test pass rate, endpoint soni.
7-amaliy: taklif etilgan bosqichlar: talablar → model → MVP → test → pilot → takomillashtirish. Risklar: ruxsatsiz kirish (yuqori), ma’lumot yo‘qolishi (yuqori), integratsiya uzilishi (o‘rta), noto‘g‘ri katalog (o‘rta). Choralar: RBAC, backup, test, validatsiya, tashqi API uchun fallback.
