import json, urllib.request
from datetime import datetime, timedelta, timezone
d=(datetime.now(timezone(timedelta(hours=8)))-timedelta(days=4)).strftime("%Y-%m-%d")
for cur in ["JPY","USD","KRW"]:
    u=f"https://api.finmindtrade.com/api/v4/data?dataset=TaiwanExchangeRate&data_id={cur}&start_date={d}"
    try:
        j=json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"TripLedger"}),timeout=30).read())
        print(cur, j.get("status"), j.get("msg"), j.get("data",[])[-2:])
    except Exception as e: print(cur,"ERR",e)
