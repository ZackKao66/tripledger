"""每日抓取臺灣銀行牌告匯率，寫入 rates.json 與 rates-history.json（由 GitHub Actions 執行）"""
import csv, io, json, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://rate.bot.com.tw/xrt/flcsv/0/day"
WANT = ["USD","HKD","GBP","AUD","CAD","SGD","CHF","JPY","ZAR","SEK","NZD","THB","PHP","IDR","EUR","KRW","VND","MYR","CNY"]
TPE = timezone(timedelta(hours=8))

def num(x):
    try:
        v = float(str(x).strip())
        return v if v > 0 else None
    except ValueError:
        return None

# 臺銀網站會擋 GitHub 的機器，所以先向旅帳 Worker 拿它抓好的牌告；拿不到才直接連臺銀
try:
    w = json.loads(urllib.request.urlopen(urllib.request.Request("https://tripledger-push.kao820606.workers.dev/rates", headers={"User-Agent": "TripLedger"}), timeout=60).read())
    if w.get("rates") and sum(1 for v in w["rates"].values() if any(v)) >= 15:
        try:
            old = json.load(open("rates.json", encoding="utf-8"))
        except Exception:
            old = {}
        if old.get("updatedAt") == w["updatedAt"]:
            print("牌告未變動"); sys.exit(0)
        json.dump({"updatedAt": w["updatedAt"], "source": w.get("source", ""), "rates": w["rates"]}, open("rates.json", "w", encoding="utf-8"), ensure_ascii=False)
        try:
            hist = json.load(open("rates-history.json", encoding="utf-8"))
        except Exception:
            hist = {}
        day = w["updatedAt"][:10].replace("/", "-")
        hist[day] = {"updatedAt": w["updatedAt"], "rates": w["rates"]}
        hist = dict(sorted(hist.items())[-400:])
        json.dump(hist, open("rates-history.json", "w", encoding="utf-8"), ensure_ascii=False)
        print("已從 Worker 更新 " + w["updatedAt"]); sys.exit(0)
except SystemExit:
    raise
except Exception as e:
    print("Worker 讀取失敗：", e)
    try:
        print("Worker 診斷：", urllib.request.urlopen(urllib.request.Request("https://tripledger-push.kao820606.workers.dev/rates-test", headers={"User-Agent": "TripLedger"}), timeout=90).read().decode()[:600])
    except Exception as e2:
        print("診斷失敗：", e2)

req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (TripLedger rate updater)"})
with urllib.request.urlopen(req, timeout=30) as r:
    raw = r.read()
    cd = r.headers.get("Content-Disposition", "")

text = raw.decode("utf-8-sig", errors="replace")
rates = {}
for row in csv.reader(io.StringIO(text)):
    if not row or row[0].strip() not in WANT:
        continue
    cur = row[0].strip()
    cells = [c.strip() for c in row]
    try:
        b = cells.index("本行買入"); s = cells.index("本行賣出")
    except ValueError:
        b, s = 1, 11
    rates[cur] = [num(cells[b+1]), num(cells[s+1]), num(cells[b+2]), num(cells[s+2])]

ok = sum(1 for v in rates.values() if any(v))
updated = None
if ok < 15:
    # 臺銀擋 GitHub 機器時，改用 FinMind 公開資料（來源同為臺灣銀行牌告）
    rates = {}; best = ""
    start = (datetime.now(TPE) - timedelta(days=7)).strftime("%Y-%m-%d")
    for cur in WANT:
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(f"https://api.finmindtrade.com/api/v4/data?dataset=TaiwanExchangeRate&data_id={cur}&start_date={start}", headers={"User-Agent": "TripLedger"}), timeout=30).read())
            rows = [x for x in j.get("data", []) if (x.get("cash_sell") or 0) > 0 or (x.get("spot_sell") or 0) > 0]
            if rows:
                x = rows[-1]; rates[cur] = [num(x["cash_buy"]), num(x["cash_sell"]), num(x["spot_buy"]), num(x["spot_sell"])]; best = max(best, x["date"])
        except Exception as e:
            print(cur, e)
    ok = sum(1 for v in rates.values() if any(v))
    if ok < 15:
        print(f"資料不完整（{ok} 個幣別），不更新"); sys.exit(0)
    updated = best.replace("-", "/"); day = best

if not updated:
    m = re.search(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})", cd)
    t = datetime(*map(int, m.groups()), tzinfo=TPE) if m else datetime.now(TPE)
    updated = t.strftime("%Y/%m/%d %H:%M")
    day = t.strftime("%Y-%m-%d")

data = {"updatedAt": updated, "source": "https://rate.bot.com.tw/xrt?Lang=zh-TW", "rates": rates}
try:
    old = json.load(open("rates.json", encoding="utf-8"))
except Exception:
    old = {}
if old.get("updatedAt") == updated:
    print("牌告未變動"); sys.exit(0)

json.dump(data, open("rates.json", "w", encoding="utf-8"), ensure_ascii=False)
try:
    hist = json.load(open("rates-history.json", encoding="utf-8"))
except Exception:
    hist = {}
hist[day] = {"updatedAt": updated, "rates": rates}
hist = dict(sorted(hist.items())[-400:])
json.dump(hist, open("rates-history.json", "w", encoding="utf-8"), ensure_ascii=False)
print(f"已更新 {updated}（{ok} 個幣別）")
