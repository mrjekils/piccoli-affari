"""Legge date esplicite del volantino, senza assegnare l'anno corrente a caso."""
import datetime
import html
import json
import re
MONTHS={name:i+1 for i,name in enumerate(['gennaio','febbraio','marzo','aprile','maggio','giugno','luglio','agosto','settembre','ottobre','novembre','dicembre'])}
def validity(raw):
 ends=set();anchors=[]
 def walk(value):
  if isinstance(value,dict):
   if value.get('priceValidUntil'):ends.add(datetime.date.fromisoformat(value['priceValidUntil'][:10]))
   if value.get('@type')=='WebPage' and value.get('dateModified'):anchors.append(datetime.date.fromisoformat(value['dateModified'][:10]))
   for child in value.values():walk(child)
  elif isinstance(value,list):
   for child in value:walk(child)
 for script in re.findall(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',raw,re.S):
  try:walk(json.loads(script))
  except (ValueError,TypeError):continue
 if len(ends)>1:raise ValueError('Il volantino riporta scadenze diverse; validità da verificare.')
 text=re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',raw)))
 match=re.search(r'valide dal\s+(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?\s+(?:al|all[\'’]?)\s*(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?',text,re.I)
 if not match:raise ValueError('Date del nuovo volantino non leggibili; mantenuti i dati precedenti.')
 sd,sm,sy,ed,em,ey=match.groups();sm=MONTHS.get(sm.lower());em=MONTHS.get(em.lower())
 if not sm or not em:raise ValueError('Mese del volantino non riconosciuto.')
 anchor=next(iter(ends),max(anchors) if anchors else None)
 if not anchor and not ey:raise ValueError('Anno del volantino non verificabile.')
 years=[int(ey)] if ey else [anchor.year-1,anchor.year,anchor.year+1]
 candidates=[]
 for year in years:
  try:
   end=datetime.date(year,em,int(ed));start=datetime.date(int(sy) if sy else year-(sm>em),sm,int(sd))
  except ValueError:continue
  if not 0<=(end-start).days<=45:continue
  if ends and end not in ends:continue
  if not ends and anchor and not start-datetime.timedelta(days=31)<=anchor<=end+datetime.timedelta(days=31):continue
  candidates.append((abs((end-anchor).days) if anchor else 0,start,end))
 if not candidates:raise ValueError('Date incoerenti nel volantino; validità da verificare.')
 _,start,end=min(candidates)
 return start.isoformat(),end.isoformat()
