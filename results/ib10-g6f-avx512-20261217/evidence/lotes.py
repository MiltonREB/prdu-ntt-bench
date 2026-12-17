import json,zipfile,statistics as st,collections,glob
m=st.median
for f in sorted(glob.glob('hist/*.zip'),reverse=True):
 d=collections.defaultdict(dict)
 for l in zipfile.ZipFile(f).open('raw.jsonl'):
  a=json.loads(l)
  d[a['n'],a['key'],a['tag']][a['block']]=12*a['reps']*1e9/a['verified_wall_ns']
 tags=sorted({t for n,k,t in d})
 for n in (4096,16384):
  w=[0,0,0,0]
  for t in tags:
   x,y=[list(d[n,k,t].values()) for k in ('13-tune','13-base')]
   w[0]+=m([a/b for a,b in zip(x,y)])>1
   w[1]+=st.harmonic_mean(x)>st.harmonic_mean(y)
   w[2]+=sum(a>b for a,b in zip(x,y))
   w[3]+=m(x)>m(y)
  print(f,n,w)
  for k in ('13-tune','15-tune'):
   gaps=[100*(1-st.harmonic_mean(d[n,k,t].values())/max(st.harmonic_mean(d[n,j,t].values()) for j in ['hexl','hexl_shared'])) for t in tags]
   print(k,round(st.mean(gaps),4),round(m(gaps),4))
