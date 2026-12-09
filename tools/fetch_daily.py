#!/usr/bin/env python3
"""Daily fetcher (trimmed 2026-12-09): max 8 pages x100 TOTAL, 7-day cutoff, stop-when-enough."""
import json, ssl, sys, time, os, re, urllib.request, datetime

CA = os.environ.get("SSL_CERT_FILE")
CTX = ssl.create_default_context(cafile=CA) if CA else ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
NOW = datetime.datetime.now()
CUTOFF = NOW - datetime.timedelta(days=7)
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/radar_raw.txt"
MAX_SINA, MAX_EM, KEEP_LIMIT = 4, 4, 160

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

KW = ["央行","中国人民银行","美联储","证监会","金融监管","国务院","国常会","财政部","发改委","工信部","商务部","LPR","逆回购","MLF","CPI","PPI","社融","PMI","关税","专项债","国债","加息","降息","降准","非农","欧洲央行","日本央行","经贸","出口管制","外汇储备","货币政策","财政政策","产业政策","监管","汇率","通胀","通缩","GDP","进出口","政府债券","地方债","稳增长","扩内需","资本市场","条例","办法","意见稿","印发","部署","发布会","稳市","中长期资金","养老金","印花税","芯片","半导体","新能源","人工智能","算力","稀土","原油","黄金储备","平台经济","楼市","房地产","失业率","经济数据","会议纪要","点阵图","量化紧缩","资产负债表","谈判","协议","制裁","流动性","数据局","自贸","WTO","RCEP","以旧换新"]

def relevant(*texts):
    s = " ".join(t or "" for t in texts)
    return any(k in s for k in KW)

lines, seen = [], set()
kept = [0]

def fmt(dtstr, title, url, snip, src):
    snip = re.sub(r"<[^>]+>", "", (snip or "")).replace("\n", " ").strip()[:260]
    title = re.sub(r"<[^>]+>", "", title or "").strip()
    lines.append(f"[{dtstr}] {title[:150]} | {src}")
    lines.append(f"  URL: {url}")
    if snip and snip != title:
        lines.append(f"  摘要: {snip}")
    kept[0] += 1

print("=== SINA_7X24 (max %d pages) ===" % MAX_SINA)
sina_total = 0
try:
    for page in range(1, MAX_SINA + 1):
        u = f"https://zhibo.sina.com.cn/api/zhibo/feed?page={page}&page_size=100&zhibo_id=152&tag_id=0&dire=f&dpc=1&_={int(time.time()*1000)}"
        d = json.loads(get(u))
        lst = (((d.get("result") or {}).get("data") or {}).get("feed") or {}).get("list") or []
        if not lst:
            print(f"  [page {page}: empty]"); break
        sina_total += len(lst)
        reached = False
        for it in lst:
            ctm = it.get("create_time") or ""
            try:
                dt = datetime.datetime.strptime(ctm[:19], "%Y-%m-%d %H:%M:%S")
            except Exception:
                continue
            if dt < CUTOFF:
                reached = True; continue
            txt = it.get("rich_text") or ""
            if not relevant(txt):
                continue
            url = it.get("docurl") or ("https://finance.sina.com.cn/7x24/?id=" + str(it.get("id")))
            k = "sina:" + str(it.get("id"))
            if k in seen: continue
            seen.add(k)
            fmt(dt.strftime("%Y-%m-%d %H:%M"), txt[:160], url, txt, "新浪7x24")
        if reached:
            print(f"  [page {page}: reached 7d cutoff]"); break
        if kept[0] >= KEEP_LIMIT:
            print(f"  [enough items, stop at page {page}]"); break
        time.sleep(0.3)
    print(f"[SINA fetched={sina_total} kept={kept[0]}]")
except Exception as e:
    print(f"SINA_FAILED: {e}")

print()
print("=== EASTMONEY_FAST (max %d pages) ===" % MAX_EM)
em_total, em_kept0 = 0, kept[0]
try:
    sort_end = ""
    ts = str(int(time.time() * 1000))
    for page in range(1, MAX_EM + 1):
        u = f"https://np-listapi.eastmoney.com/comm/web/getFastNewsList?client=web&biz=web_724&fastColumn=102&sortEnd={sort_end}&pageSize=100&req_trace={ts}p{page}"
        d = json.loads(get(u))
        items = (d.get("data") or {}).get("fastNewsList") or []
        if not items:
            print(f"  [page {page}: empty]"); break
        em_total += len(items)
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
            fmt(dt.strftime("%Y-%m-%d %H:%M"), title or summ[:100], url, summ, "东财快讯")
        if reached or (last_dt and last_dt < CUTOFF):
            print(f"  [page {page}: reached 7d cutoff]"); break
        sort_end = str(items[-1].get("realSort") or "")
        if not sort_end:
            break
        if kept[0] >= KEEP_LIMIT:
            print(f"  [enough items, stop at page {page}]"); break
        time.sleep(0.3)
    print(f"[EM fetched={em_total} kept={kept[0]-em_kept0} totalKept={kept[0]}]")
except Exception as e:
    print(f"EM_FAILED: {e}")

open(OUT, "w", encoding="utf-8").write("\n".join(lines))
print()
print(f"DONE kept={kept[0]} -> {OUT}")
