import json,time,urllib.request,csv
out={}; end=1798329600; start=end-60*86400; t=start   # 60 days to 27 Dec 2026 00:00 UTC
while t<end:
    e=min(t+1500*60,end); u=f"https://api.kucoin.com/api/v1/market/candles?type=1min&symbol=BTC-USDT&startAt={t}&endAt={e}"
    for k in range(5):
        try:
            r=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-script/1.0'}),timeout=20))
            if r['code']=='200000': break
        except Exception as x: pass
        time.sleep(2)
    for c in r['data']: out[int(c[0])]=c
    t=e; time.sleep(.15)
w=csv.writer(open('btc.csv','w')); w.writerow('timestamp open close high low volume quote'.split())
for k in sorted(out): w.writerow(out[k])
print(len(out),min(out),max(out))
