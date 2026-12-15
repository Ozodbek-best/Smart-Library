import os, sqlite3, json, secrets, hashlib, hmac, re, unicodedata, difflib, threading, time, csv, io
from pathlib import Path
from contextlib import closing
from datetime import date,timedelta
from http.server import ThreadingHTTPServer as _ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs
from http.cookies import SimpleCookie
ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('LIBRARY_DATA',ROOT/'data')); DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'library.db'

# Wait for request workers to finish and release SQLite handles on Windows.
class ThreadingHTTPServer(_ThreadingHTTPServer):
 daemon_threads=False
 block_on_close=True

WINDOWS_CLEANUP_FIX=2
def db():
 c=sqlite3.connect(DB,timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c
def password(p,s=None):
 s=s or secrets.token_hex(16); return s+'$'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(s),240000).hex()
def verify(p,h): return hmac.compare_digest(password(p,h.split('$')[0]),h)
def today(): return date.today().isoformat()
def due(): return (date.today()+timedelta(days=14)).isoformat()
def init():
 with closing(db()) as c, c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,username TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT CHECK(role IN ('admin','operator','reader')) NOT NULL,email TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY,title TEXT NOT NULL,author TEXT NOT NULL,genre TEXT NOT NULL,year INTEGER,publisher TEXT,isbn TEXT,keywords TEXT,description TEXT,ebook TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS copies(id INTEGER PRIMARY KEY,book_id INTEGER REFERENCES books(id),inventory TEXT UNIQUE,status TEXT DEFAULT 'available' CHECK(status IN ('available','loaned','withdrawn')),note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS loans(id INTEGER PRIMARY KEY,copy_id INTEGER REFERENCES copies(id),user_id INTEGER REFERENCES users(id),issued TEXT,due TEXT,returned TEXT,renewals INTEGER DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS active_copy ON loans(copy_id) WHERE returned IS NULL;
CREATE TABLE IF NOT EXISTS reservations(id INTEGER PRIMARY KEY,book_id INTEGER REFERENCES books(id),user_id INTEGER REFERENCES users(id),created TEXT,status TEXT DEFAULT 'pending');
CREATE UNIQUE INDEX IF NOT EXISTS active_reservation ON reservations(book_id,user_id) WHERE status='pending';
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id),expires INTEGER,csrf TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,user_id INTEGER,action TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS visits(id INTEGER PRIMARY KEY,user_id INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP);''')
  if not c.execute('SELECT 1 FROM users').fetchone():
   for n,u,p,r in [('Administrator','admin','Admin2026!','admin'),('Kutubxonachi','operator','Operator2026!','operator'),('Demo kitobxon','reader','Reader2026!','reader')]: c.execute('INSERT INTO users(name,username,password,role) VALUES(?,?,?,?)',(n,u,password(p),r))
   for title,author,genre,y in [('O‘tkan kunlar','Abdulla Qodiriy','Badiiy',1926),('Mehrobdan chayon','Abdulla Qodiriy','Badiiy',1929),('Kecha va kunduz','Cho‘lpon','Badiiy',1936),('Shum bola','G‘afur G‘ulom','Badiiy',1936),('Sariq devni minib','Xudoyberdi To‘xtaboyev','Bolalar',1968),('Dunyoning ishlari','O‘tkir Hoshimov','Badiiy',1982),('Python asoslari','Demo katalog','Texnologiya',2024),('Chiziqli algebra','Demo katalog','Fan',2024),('Algoritmlar va ma’lumotlar tuzilmasi','Demo katalog','Texnologiya',2025),('O‘zbekiston tarixi','Demo katalog','Tarix',2024),('Matematik analiz','Demo katalog','Fan',2024),('Axborot xavfsizligi','Demo katalog','Texnologiya',2025)]:
    i=c.execute('INSERT INTO books(title,author,genre,year,publisher,description) VALUES(?,?,?,?,?,?)',(title,author,genre,y,'','O‘quv namunasidagi katalog yozuvi')).lastrowid
    for j in range(2): c.execute('INSERT INTO copies(book_id,inventory) VALUES(?,?)',(i,f'INV-{i:04}-{j+1:02}'))
def norm(s):
 s=s.lower(); mapping={'ў':'o','ғ':'g','қ':'q','ҳ':'h','ш':'sh','ч':'ch','ё':'yo','ю':'yu','я':'ya','ц':'ts'}; mapping.update(dict(zip('абвгдежзийклмнопрстуфхэы','abvgdejziyklmnoprstufxey'))); return ''.join(mapping.get(x,x) for x in s if x.isalnum() or x.isspace()).strip()
def catalog(c,q=''):
 rows=[dict(r) for r in c.execute('''SELECT b.*, (SELECT count(*) FROM copies WHERE book_id=b.id AND status!='withdrawn') total,(SELECT count(*) FROM copies WHERE book_id=b.id AND status='available') available,(SELECT count(*) FROM reservations WHERE book_id=b.id AND status='pending') reserved,(SELECT min(l.due) FROM loans l JOIN copies cp ON cp.id=l.copy_id WHERE cp.book_id=b.id AND l.returned IS NULL) next_due FROM books b ORDER BY b.id DESC''')]; q=norm(q)
 return [r for r in rows if not q or q in norm(' '.join(str(r[k] or '') for k in ('title','author','genre','year','isbn','keywords'))) or any(difflib.SequenceMatcher(None,q,norm(r[k])).ratio()>.76 for k in ('title','author'))]
def audit(c,u,a): c.execute('INSERT INTO audit(user_id,action) VALUES(?,?)',(u,a))
def backup():
 folder=DATA/'backups'; folder.mkdir(exist_ok=True); dest=folder/('library-'+today()+'.db')
 with closing(db()) as src, closing(sqlite3.connect(dest)) as dst:
  src.backup(dst)
 return dest
class APIError(Exception):
 def __init__(self,msg,status=400): self.msg=msg; self.status=status
class Handler(BaseHTTPRequestHandler):
 def reply(self,obj,status=200,extra=None):
  # Defer API responses until the database context has exited.
  self._pending_reply=(obj,status,extra)
 def send_reply(self,obj,status=200,extra=None):
  raw=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY');
  if extra:
   for k,v in extra.items(): self.send_header(k,v)
  self.end_headers(); self.wfile.write(raw)
 def do_GET(self): self.handle_request(False)
 def do_POST(self): self.handle_request(True)
 def handle_request(self,post):
  self._pending_reply=None
  self.process_request(post)
  if self._pending_reply is not None:
   self.send_reply(*self._pending_reply)
 def process_request(self,post):
  path=urlparse(self.path).path
  if not post and path in ('/','/style.css','/app.js'):
   f=ROOT/'static'/({'/':'index.html'}.get(path,path[1:])); raw=f.read_bytes(); self.send_response(200); self.send_header('Content-Type',{'/':'text/html; charset=utf-8','/style.css':'text/css','/app.js':'text/javascript'}[path]); self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self'; frame-ancestors 'none'; object-src 'none'"); self.send_header('Content-Length',str(len(raw))); self.end_headers(); self.wfile.write(raw); return
  try:
   length=int(self.headers.get('Content-Length',0));
   if length>100000: raise APIError('So‘rov juda katta',413)
   d=json.loads(self.rfile.read(length)) if post and length else {}; q=parse_qs(urlparse(self.path).query)
   with closing(db()) as c, c:
    if post: c.execute('BEGIN IMMEDIATE')
    cookie=SimpleCookie(self.headers.get('Cookie','')); token=cookie['session'].value if 'session' in cookie else ''; u=c.execute('SELECT u.id,u.name,u.username,u.role,u.email,s.csrf FROM sessions s JOIN users u ON u.id=s.user_id WHERE token=? AND expires>?',(token,int(time.time()))).fetchone()
    if path=='/api/login' and post:
     a=c.execute('SELECT * FROM users WHERE username=?',(str(d.get('username','')),)).fetchone()
     if not a or not verify(str(d.get('password','')),a['password']): raise APIError('Login yoki parol noto‘g‘ri',401)
     t=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24); c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(t,a['id'],int(time.time())+43200,csrf)); c.execute('INSERT INTO visits(user_id) VALUES(?)',(a['id'],)); audit(c,a['id'],'login'); c.commit(); return self.reply({'ok':True},extra={'Set-Cookie':f'session={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200'})
    if path=='/api/books' and not post: return self.reply(catalog(c,q.get('q',[''])[0]))
    if path=='/api/me' and not post: return self.reply(dict(u) if u else None)
    if not u: raise APIError('Tizimga kiring',401)
    uid=u['id']; staff=u['role'] in ('admin','operator')
    if post and not hmac.compare_digest(self.headers.get('X-CSRF-Token',''),u['csrf']): raise APIError('CSRF tekshiruvi bajarilmadi',403)
    def require(ok):
     if not ok: raise APIError('Ruxsat yo‘q',403)
    def field(k):
     v=str(d.get(k,'')).strip();
     if not v or len(v)>500: raise APIError(k+' maydoni noto‘g‘ri')
     return v
    def rows(sql,args=()): return [dict(r) for r in c.execute(sql,args)]
    if path=='/api/logout' and post: c.execute('DELETE FROM sessions WHERE token=?',(token,)); c.commit(); return self.reply({'ok':True},extra={'Set-Cookie':'session=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict'})
    if path=='/api/state' and not post:
     loans=rows('SELECT l.*, b.title,cp.inventory,u.name FROM loans l JOIN copies cp ON cp.id=l.copy_id JOIN books b ON b.id=cp.book_id JOIN users u ON u.id=l.user_id '+('' if staff else 'WHERE l.user_id=?')+' ORDER BY l.id DESC',() if staff else (uid,)); reservations=rows('SELECT r.*,b.title,u.name FROM reservations r JOIN books b ON b.id=r.book_id JOIN users u ON u.id=r.user_id '+('' if staff else 'WHERE r.user_id=?')+' ORDER BY r.id DESC',() if staff else (uid,)); result={'loans':loans,'reservations':reservations,'today':today()}
     if staff: result.update(users=rows('SELECT id,name,username,role,email FROM users'),copies=rows('SELECT cp.*,b.title FROM copies cp JOIN books b ON b.id=cp.book_id ORDER BY cp.id DESC'),visits=rows('SELECT substr(created,1,10) day,count(*) count FROM visits GROUP BY day ORDER BY day DESC LIMIT 30'),audit=rows('SELECT a.*,u.name FROM audit a LEFT JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 100') if u['role']=='admin' else [])
     return self.reply(result)
    if not post: raise APIError('Topilmadi',404)
    if path=='/api/book':
     require(staff); title=field('title'); author=field('author'); genre=field('genre'); year=int(d.get('year') or 0); count=int(d.get('count',1));
     if not 1<=count<=100 or not 0<=year<=2100: raise APIError('Yil yoki nusxa soni noto‘g‘ri')
     i=c.execute('INSERT INTO books(title,author,genre,year,publisher,isbn,keywords,description) VALUES(?,?,?,?,?,?,?,?)',(title,author,genre,year,*[str(d.get(k,''))[:500] for k in ('publisher','isbn','keywords','description')])).lastrowid
     for j in range(count): c.execute('INSERT INTO copies(book_id,inventory) VALUES(?,?)',(i,f'INV-{i:04}-{j+1:02}'))
    elif path=='/api/member':
     require(staff); role=d.get('role','reader'); require(role=='reader' or (u['role']=='admin' and role in ('admin','operator'))); p=field('password');
     if len(p)<10: raise APIError('Parol kamida 10 belgidan iborat bo‘lsin')
     c.execute('INSERT INTO users(name,username,password,role,email) VALUES(?,?,?,?,?)',(field('name'),field('username'),password(p),role,str(d.get('email',''))))
    elif path=='/api/reserve':
     require(u['role']=='reader'); bid=int(d['book_id']); c.execute('INSERT INTO reservations(book_id,user_id,created) VALUES(?,?,?)',(bid,uid,today()))
    elif path=='/api/cancel':
     r=c.execute('SELECT * FROM reservations WHERE id=? AND status="pending"',(int(d['id']),)).fetchone();
     if not r: raise APIError('Faol band topilmadi')
     require(staff or r['user_id']==uid); c.execute('UPDATE reservations SET status="cancelled" WHERE id=?',(r['id'],))
    elif path=='/api/issue':
     require(staff); cp=c.execute('SELECT * FROM copies WHERE inventory=? AND status="available"',(field('inventory'),)).fetchone(); reader=int(d['user_id']);
     if not cp or not c.execute('SELECT 1 FROM users WHERE id=? AND role="reader"',(reader,)).fetchone(): raise APIError('Nusxa mavjud emas yoki kitobxon noto‘g‘ri')
     first=c.execute('SELECT * FROM reservations WHERE book_id=? AND status="pending" ORDER BY id LIMIT 1',(cp['book_id'],)).fetchone()
     if first and first['user_id']!=reader: raise APIError('Birinchi navbatdagi kitobxon boshqa')
     c.execute('INSERT INTO loans(copy_id,user_id,issued,due) VALUES(?,?,?,?)',(cp['id'],reader,today(),due())); c.execute('UPDATE copies SET status="loaned" WHERE id=?',(cp['id'],));
     if first: c.execute('UPDATE reservations SET status="fulfilled" WHERE id=?',(first['id'],))
    elif path in ('/api/return','/api/renew'):
     l=c.execute('SELECT l.*,cp.book_id FROM loans l JOIN copies cp ON cp.id=l.copy_id WHERE l.id=? AND returned IS NULL',(int(d['id']),)).fetchone();
     if not l: raise APIError('Faol ijara topilmadi')
     if path.endswith('return'):
      require(staff); c.execute('UPDATE loans SET returned=? WHERE id=?',(today(),l['id'])); c.execute('UPDATE copies SET status="available" WHERE id=?',(l['copy_id'],))
     else:
      require(staff or l['user_id']==uid)
      if l['renewals']>=1 or l['due']<today() or c.execute('SELECT 1 FROM reservations WHERE book_id=? AND status="pending" AND user_id!=?',(l['book_id'],l['user_id'])).fetchone(): raise APIError('Muddatni uzaytirib bo‘lmaydi')
      c.execute('UPDATE loans SET due=?,renewals=renewals+1 WHERE id=?',((date.fromisoformat(l['due'])+timedelta(days=14)).isoformat(),l['id']))
    elif path=='/api/withdraw':
     require(staff); cur=c.execute('UPDATE copies SET status="withdrawn",note=? WHERE id=? AND status="available"',(field('note'),int(d['id'])));
     if not cur.rowcount: raise APIError('Faqat mavjud nusxa chiqariladi')
    elif path=='/api/backup':
     require(u['role']=='admin'); c.commit(); backup(); return self.reply({'ok':True,'message':'Zaxira data/backups papkasiga saqlandi'})
    else: raise APIError('Topilmadi',404)
    audit(c,uid,path); c.commit(); return self.reply({'ok':True})
  except APIError as e: self.reply({'error':e.msg},e.status)
  except (ValueError,KeyError,TypeError,sqlite3.IntegrityError) as e: self.reply({'error':'Ma’lumot noto‘g‘ri yoki takroriy yozuv'},400)
  except Exception as e: print(repr(e)); self.reply({'error':'Server xatosi'},500)
def run():
 init(); backup();
 def loop():
  while True: time.sleep(86400); backup()
 threading.Thread(target=loop,daemon=True).start(); server=ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('PORT','8000'))),Handler); print('Kutubxona: http://127.0.0.1:'+str(server.server_port),flush=True); server.serve_forever()
if __name__=='__main__': run()

