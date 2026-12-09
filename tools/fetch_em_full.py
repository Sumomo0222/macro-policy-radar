#!/usr/bin/env python3
"""EM fast news pages 1-4 (full 4-page depth for this source)."""
import json, ssl, time, os, re, urllib.request, datetime
CA = os.environ.get("SSL_CERT_FILE")
CTX = ssl.create_default_context(cafile=CA) if CA else ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
NOW = datetime.datetime.now()
CUTOFF = NOW - datetime.timedelta(days=7)
KW = ["央行","中国人民银行","美联储","证监会","金融监管","国务院","国常会","财政部","发改委","工信部","商务部","LPR","逆回购","MLF","CPI","PPI","社融","PMI","关税","专项债","国债","加息","降息","降准","非农","欧洲央行","日本央行","经贸","出口管制","外汇储备","货币政策","财政政策","产业政策","监管","汇率","通胀","通缩","GDP","进出口","政府债券","地方债","稳增长","扩内需","资本市场","条例","办法","意见稿","印发","部署","发布会","稳市","中长期资金","养老金","印花税","芯片","半导体","新能源","人工智能","算力","稀土","原油","黄金储备","平台经济","楼市","房地产","失业率","经济数据","会议纪要","点阵图","量化紧缩","资产负债表","谈判","协议","制裁","流动性","数据局","自贸","WTO","RCEP","以旧换新"]
def relevant(*texts):
    s = " ".join(t or "" for t in texts)
    return any(k in s for k in KW)
def get(url, timeout=20, retries=1):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e; time.sleep(1.2)
    raise last
lines, seen, kept = [], set(), [0]
sort_end = ""
ts = str(int(time.time() * 1000))
fetched = 0
for page in range(1, 5):
    u = f"https://np-listapi.eastmoney.com/comm/web/getFastNewsList?client=web&biz=web_724&fastColumn=102&sortEnd={sort_end}&pageSize=100&req_trace={ts}q{page}"
    d = json.loads(get(u))
    items = (d.get("data") or {}).get("fastNewsList") or []
    if not items:
        print(f"[page {page}: empty]"); break
    fetched += len(items)
    last_dt, reached = None, False
    for it in items:
        stm = it.get("showTime") or ""
        try:
            dt = datetime.datetime.strptime(stm[:19], "%Y-%m-%d %H:%M:%S")
        except Exception:
            continue
        if last_dt is None or dt < last_dt: last_dt = dt
        if dt < CUTOFF:
            reached = True; continue
        title = it.get("title") or ""
        summ = it.get("summary") or ""
        if not relevant(title, summ):
            continue
        code = it.get("code") or ""
        url = f"https://finance.eastmoney.com/a/{code}.html" if code else "https://kuaixun.eastmoney.com/"
        k = "em:" + code
        if k in seen: continue
        seen.add(k)
        snip = re.sub(r"<[^>]+>", "", summ).replace("\n", " ").strip()[:260]
        title2 = re.sub(r"<[^>]+>", "", title).strip()
        lines.append(f"[{dt.strftime('%Y-%m-%d %H:%M')}] {title2[:150]} | 东财快讯")
        lines.append(f"  URL: {url}")
        if snip and snip != title2:
            lines.append(f"  摘要: {snip}")
        kept[0] += 1
    print(f"[page {page}: fetched={len(items)} keptSoFar={kept[0]} oldest={last_dt}]")
    if reached or (last_dt and last_dt < CUTOFF):
        break
    sort_end = str(items[-1].get("realSort") or "")
    if not sort_end: break
    time.sleep(0.3)
open("/tmp/radar_em_full.txt", "w", encoding="utf-8").write("\n".join(lines))
print(f"DONE fetched={fetched} kept={kept[0]}")
