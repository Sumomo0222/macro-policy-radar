#!/usr/bin/env python3
"""Fallback fetcher (AutoGLM down, day 7). Sources:
  1. Sina 7x24 zhibo feed (20 pages x100, ~30h back) - per-item docurl permalinks
  2. Eastmoney fast news getFastNewsList (cursor pagination, multi-day back) - finance.eastmoney.com/a/<code>.html
Local keyword filter; cutoff: last 8 days; cross-source dedup.
"""
import json, ssl, sys, time, os, re, urllib.request, datetime

CA = os.environ.get("SSL_CERT_FILE")
CTX = ssl.create_default_context(cafile=CA) if CA else ssl.create_default_context()
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
NOW = datetime.datetime.now()
CUTOFF = NOW - datetime.timedelta(days=8)

def get(url, timeout=25, retries=2, headers=None):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers or UA)
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode("utf-8", "ignore")
        except Exception as e:
            last = e
            time.sleep(1.5)
    raise last

KW = ["央行","中国人民银行","美联储","证监会","金融监管","国务院","国常会","财政部","发改委","工信部","商务部","LPR","逆回购","MLF","CPI","PPI","社融","PMI","关税","专项债","国债","加息","降息","降准","非农","欧洲央行","日本央行","经贸","出口管制","外汇储备","货币政策","财政政策","产业政策","监管","汇率","通胀","通缩","GDP","进出口","政府债券","地方债","稳增长","扩内需","以旧换新","资本市场","融资融券","保证金","存量房贷","公开市场","条例","办法","意见稿","印发","部署","发布会","稳市","中长期资金","养老金","印花税","自贸","RCEP","WTO","芯片","半导体","新能源","人工智能","算力","稀土","原油","黄金储备","数据局","平台经济","楼市","房地产","就业报告","失业率","经济数据","前瞻","会议纪要","点阵图","量化紧缩","资产负债表","下调","上调","公布","谈判","协议","制裁","降准","流动性"]

def relevant(*texts):
    s = " ".join(t or "" for t in texts)
    return any(k in s for k in KW)

def fmt(dtstr, title, url, snip, src):
    snip = (snip or "").replace("\n", " ").strip()
    snip = re.sub(r"<[^>]+>", "", snip)[:400]
    title = re.sub(r"<[^>]+>", "", title or "").strip()
    print(f"- [{dtstr}] {title} | {src}")
    print(f"  URL: {url}")
    if snip and snip != title:
        print(f"  摘要: {snip}")

seen = set()
def dedup(key):
    if not key or key in seen:
        return False
    seen.add(key)
    return True

print("=== SINA_7X24 (zhibo feed, docurl permalinks) ===")
try:
    n = 0
    oldest = None
    for page in range(1, 21):
        try:
            u = f"https://zhibo.sina.com.cn/api/zhibo/feed?page={page}&page_size=100&zhibo_id=152&tag_id=0&dire=f&dpc=1&_={int(time.time()*1000)}"
            d = json.loads(get(u))
            lst = (((d.get("result") or {}).get("data") or {}).get("feed") or {}).get("list") or []
            if not lst:
                print(f"  [page {page}: empty]")
                break
            for it in lst:
                ctm = it.get("create_time") or ""
                try:
                    dt = datetime.datetime.strptime(ctm[:19], "%Y-%m-%d %H:%M:%S")
                except Exception:
                    continue
                if oldest is None or dt < oldest:
                    oldest = dt
                if dt < CUTOFF:
                    continue
                txt = it.get("rich_text") or ""
                if not relevant(txt):
                    continue
                url = it.get("docurl") or ("https://finance.sina.com.cn/7x24/?id=" + str(it.get("id")))
                if not dedup("sina:" + str(it.get("id"))):
                    continue
                fmt(dt.strftime("%Y-%m-%d %H:%M"), txt[:160], url, txt, "新浪7x24")
                n += 1
        except Exception as e:
            print(f"  [page {page} error] {e}")
            break
        time.sleep(0.3)
    print(f"[7x24 kept={n}; oldest seen={oldest}]")
except Exception as e:
    print(f"7X24_FAILED: {e}")

print()
print("=== EASTMONEY_FAST (getFastNewsList cursor pagination) ===")
try:
    n = 0
    oldest = None
    sort_end = ""
    ts = str(int(time.time() * 1000))
    for page in range(1, 61):
        try:
            u = f"https://np-listapi.eastmoney.com/comm/web/getFastNewsList?client=web&biz=web_724&fastColumn=102&sortEnd={sort_end}&pageSize=100&req_trace={ts}p{page}"
            d = json.loads(get(u))
            items = (d.get("data") or {}).get("fastNewsList") or []
            if not items:
                print(f"  [page {page}: empty]")
                break
            last_dt = None
            for it in items:
                stm = it.get("showTime") or ""
                try:
                    dt = datetime.datetime.strptime(stm[:19], "%Y-%m-%d %H:%M:%S")
                except Exception:
                    continue
                if oldest is None or dt < oldest:
                    oldest = dt
                if dt < CUTOFF:
                    continue
                title = it.get("title") or ""
                summ = it.get("summary") or ""
                if not relevant(title, summ):
                    continue
                code = it.get("code") or ""
                url = f"https://finance.eastmoney.com/a/{code}.html" if code else "https://kuaixun.eastmoney.com/"
                if not dedup("em:" + code):
                    continue
                fmt(dt.strftime("%Y-%m-%d %H:%M"), title or summ[:100], url, summ, "东财快讯")
                n += 1
                last_dt = dt
            if last_dt is None:
                last_dt = datetime.datetime.strptime(items[-1].get("showTime")[:19], "%Y-%m-%d %H:%M:%S")
            if last_dt < CUTOFF:
                print(f"  [page {page}: reached cutoff]")
                break
            sort_end = str(items[-1].get("realSort") or "")
            if not sort_end:
                break
        except Exception as e:
            print(f"  [page {page} error] {e}")
            break
        time.sleep(0.3)
    print(f"[EM kept={n}; oldest seen={oldest}]")
except Exception as e:
    print(f"EM_FAILED: {e}")
print()
print("DONE")
