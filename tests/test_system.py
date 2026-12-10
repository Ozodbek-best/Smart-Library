import unittest, tempfile, os, sys, threading, json, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
TMP=tempfile.TemporaryDirectory(); os.environ['LIBRARY_DATA']=TMP.name
import app
class TestSystem(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  app.init(); cls.server=app.ThreadingHTTPServer(('127.0.0.1',0),app.Handler); threading.Thread(target=cls.server.serve_forever,daemon=True).start(); cls.url='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls): cls.server.shutdown(); cls.server.server_close(); TMP.cleanup()
 def client(self,user=None,pw=None):
  opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); csrf=''
  def call(path,data=None,token=True):
   nonlocal csrf
   req=urllib.request.Request(self.url+'/api/'+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json','X-CSRF-Token':csrf if token else ''})
   try:
    with opener.open(req) as r: result=json.load(r); code=r.status
   except urllib.error.HTTPError as r: result=json.load(r); code=r.code
   if path=='me' and result: csrf=result['csrf']
   return code,result
  if user: self.assertEqual(call('login',{'username':user,'password':pw})[0],200); call('me')
  return call
 def test_01_password(self):
  h=app.password('Test123!'); self.assertTrue(app.verify('Test123!',h)); self.assertFalse(app.verify('wrong',h)); self.assertNotEqual(h,app.password('Test123!'))
 def test_02_search(self):
  c=self.client(); self.assertTrue(c('books?q=Otkan%20kunlar')[1]); self.assertTrue(c('books?q='+urllib.parse.quote('Ўткан кунлар'))[1]); self.assertEqual(c('state')[0],401)
 def test_03_injection(self): self.assertEqual(self.client()('login',{'username':"' OR 1=1 --",'password':'x'})[0],401)
 def test_04_role_csrf(self):
  r=self.client('reader','Reader2026!'); self.assertEqual(r('book',{'title':'X'})[0],403); self.assertEqual(r('reserve',{'book_id':1},False)[0],403); self.assertEqual(r('backup',{})[0],403)
 def test_05_circulation(self):
  r=self.client('reader','Reader2026!'); o=self.client('operator','Operator2026!'); self.assertEqual(r('reserve',{'book_id':1})[0],200); self.assertEqual(r('reserve',{'book_id':1})[0],400); self.assertEqual(o('issue',{'inventory':'INV-0001-01','user_id':3})[0],200); self.assertEqual(o('issue',{'inventory':'INV-0001-01','user_id':3})[0],400); l=r('state')[1]['loans'][0]; self.assertEqual(r('renew',{'id':l['id']})[0],200); self.assertEqual(r('renew',{'id':l['id']})[0],400); self.assertEqual(r('return',{'id':l['id']})[0],403); self.assertEqual(o('return',{'id':l['id']})[0],200)
 def test_06_backup(self):
  a=self.client('admin','Admin2026!'); self.assertEqual(a('backup',{})[0],200); self.assertTrue(list((Path(TMP.name)/'backups').glob('*.db')))
if __name__=='__main__': unittest.main(verbosity=2)
