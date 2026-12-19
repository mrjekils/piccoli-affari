"""Richieste standard, timeout limitati e cache della singola raccolta."""
import gzip
import hashlib
import json
import os
import tempfile
from pathlib import Path
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request

HEADERS = {
 'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
 'Accept':'text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8',
 'Accept-Language':'it-IT,it;q=0.9,en;q=0.5',
 'Accept-Encoding':'gzip',
}
_cache = {}
_lock = threading.Lock()
_url_locks = {}
def cache_path(url):
 directory=os.environ.get('PICCOLI_HTTP_CACHE')
 return Path(directory)/(hashlib.sha256(url.encode()).hexdigest()+'.json') if directory else None

def read_cache(path,url):
 try:
  data=json.loads(path.read_text(encoding='utf-8')) if path else {}
  return data if data.get('url')==url and isinstance(data.get('body'),str) else {}
 except (OSError,ValueError):return {}

def write_cache(path,url,body,headers):
 if not path or len(body)>2_000_000:return
 etag=headers.get('ETag') if headers else None
 modified=headers.get('Last-Modified') if headers else None
 if not etag and not modified:return
 temporary=None
 try:
  path.parent.mkdir(parents=True,exist_ok=True)
  fd,name=tempfile.mkstemp(prefix='http-',suffix='.tmp',dir=path.parent);temporary=Path(name)
  with os.fdopen(fd,'w',encoding='utf-8') as output:json.dump({'url':url,'body':body,'etag':etag,'modified':modified},output,ensure_ascii=False)
  os.replace(temporary,path)
  files=list(path.parent.glob('*.json'))
  if len(files)>500:
   for old in sorted(files,key=lambda p:p.stat().st_mtime)[:len(files)-500]:old.unlink(missing_ok=True)
 except OSError:pass
 finally:
  if temporary:temporary.unlink(missing_ok=True)

def get(url):
 with _lock:request_lock=_url_locks.setdefault(url,threading.Lock())
 with request_lock:
  if url in _cache:return _cache[url]
  path=cache_path(url);saved=read_cache(path,url);headers=dict(HEADERS)
  if saved.get('etag'):headers['If-None-Match']=saved['etag']
  elif saved.get('modified'):headers['If-Modified-Since']=saved['modified']
  for attempt in range(2):
   try:
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=15) as response:
     raw=response.read();response_headers=getattr(response,'headers',None)
     if response_headers and response_headers.get('Content-Encoding','').lower()=='gzip':raw=gzip.decompress(raw)
     text=raw.decode('utf-8','replace')
    write_cache(path,url,text,response_headers)
    _cache[url]=text
    return text
   except urllib.error.HTTPError as error:
    if error.code==304 and saved:
     _cache[url]=saved['body'];return saved['body']
    if error.code not in [408,429,500,502,503,504] or attempt:raise
   except (urllib.error.URLError,TimeoutError,socket.timeout) as error:
    reason=getattr(error,'reason',error)
    if isinstance(reason,(ssl.SSLError,ssl.CertificateError)) or attempt:raise
   time.sleep(.5)
def explain(error):
 if isinstance(error,urllib.error.HTTPError):
  if error.code==403:return 'Accesso automatico bloccato dal sito (403); conservati i dati precedenti.'
  return 'Il sito ha risposto con errore HTTP '+str(error.code)+'.'
 if isinstance(error,urllib.error.URLError):
  reason=error.reason
  if isinstance(reason,(ssl.SSLError,ssl.CertificateError)):return 'Certificato HTTPS non verificabile. Controlla data del computer e certificati di Python; connessione sicura mantenuta.'
  return 'Connessione alla fonte non riuscita; controlla Internet e riprova.'
 if isinstance(error,(TimeoutError,socket.timeout)):return 'La fonte non ha risposto entro il tempo disponibile.'
 return str(error) or type(error).__name__
