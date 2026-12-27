#!/usr/bin/env python3
"""每日抓取、分類、整合。輸出 data/*.json 供網頁讀取。單一來源失敗不影響其他來源。"""
import csv, hashlib, io, json, re, sys, time, unicodedata, urllib.robotparser, zipfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import feedparser
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = "radar-bot/1.0 (+https://github.com/cxrfile39-cell/radar)"
KEEP_DAYS, MAX_ITEMS, PER_SOURCE = 14, 1500, 150
TPE = timezone(timedelta(hours=8))
NOW = datetime.now(timezone.utc)
CJK = {"zh", "ja"}


def load(p, default=None):
    try:
        return json.loads(Path(p).read_text("utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


CFG = load(ROOT / "config/sources.json")
TOP = load(ROOT / "config/topics.json")
CTY = load(ROOT / "config/countries.json")

STATE = {d: c for c, ds in load(ROOT / "config/state_media.json")["domains"].items() for d in ds}


def state_of(url):
    """國營媒體回傳國家代碼，其他回傳 None。"""
    host = (urlsplit(url).hostname or "").lower()
    parts = host.split(".")
    for i in range(len(parts) - 1):
        c = STATE.get(".".join(parts[i:])) or STATE.get(parts[i] + "*")
        if c:
            return c
    # sputniknews.jp、sputnikglobe.com 這類衍生網域
    return next((c for d, c in STATE.items() if d.endswith("*") and any(p.startswith(d[:-1]) for p in parts[:-1])), None)


def mark_state(i):
    c = state_of(i["url"]) if i["kind"] in ("search", "media", "state") else None
    if c:
        i["kind"], i["state"] = "state", c
    return i


# ---------- 多語言關鍵字比對 ----------


def norm(s):
    return unicodedata.normalize("NFKC", s or "").replace("’", "'").replace("ʼ", "'")


# 拉丁字母的詞界：中日文緊貼英文縮寫（新疆MERS疫情）也要認得
LB, LE = r"(?<![A-Za-z0-9\u00c0-\u024f])", r"(?![A-Za-z0-9\u00c0-\u024f])"


def pattern(term, lang):
    t = norm(term)
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", t):
        return re.escape(t)
    if re.search(r"[\uac00-\ud7af]", t):
        return r"(?<!\w)" + re.escape(t)
    if re.search(r"[\u0600-\u06ff]", t):
        return r"(?<!\w)[وف]?(?:ال|بال|كال|لل|[بلك])?" + re.escape(t) + r"(?:ي|ية|ين|ون|ات)?(?!\w)"
    if re.search(r"[\u0400-\u04ff]", t):
        if t.isupper() or len(t) < 5:
            return r"(?<!\w)" + re.escape(t) + r"(?!\w)"
        stem = re.sub(r"[аяоеиіїыйьую]$", "", t)
        return r"(?<!\w)" + re.escape(stem).replace(r"\ ", r"\w{0,3}\s+") + r"\w{0,6}(?!\w)"
    # 短的全大寫縮寫要分大小寫（US、PLA、UK）
    if t.replace(".", "").isupper() and len(t) <= 4:
        return LB + r"(?-i:" + re.escape(t) + ")" + LE
    return LB + re.escape(t) + r"(?:'s|s)?" + LE


class Tagger:
    """最長詞優先、互不重疊，所以「日本腦炎」不會被標成日本。"""

    def __init__(self, table):
        self.rx, self.map = {}, {}
        for lang in ("en", "zh", "ja", "ko", "ru", "uk", "ar", "fr", "es", "de", "pt"):
            terms = defaultdict(set)
            for m in TOP["mask"].get(lang, []):
                terms[norm(m)].add(None)
            for code, v in table.items():
                for l in {lang, "en"}:
                    # 其他語言的標題只借用英文的專有縮寫
                    for k in v["kw"].get(l, []):
                        if l == lang or (norm(k).upper() == norm(k) and len(k) > 2):
                            terms[norm(k)].add(code)
            order = sorted(terms, key=len, reverse=True)
            self.map[lang] = [terms[t] for t in order]
            self.rx[lang] = re.compile("|".join(f"({pattern(t, lang)})" for t in order), re.I)

    def __call__(self, text, lang):
        rx = self.rx.get(lang) or self.rx["en"]
        mp = self.map.get(lang) or self.map["en"]
        out = []
        for m in rx.finditer(norm(text)):
            for c in mp[m.lastindex - 1]:
                if c and c not in out:
                    out.append(c)
        return out


tag_country, tag_disease, tag_war = Tagger(CTY), Tagger(TOP["diseases"]), Tagger(TOP["war"])
COMBAT = {"strike", "missile", "talks", "drill", "nuclear"}
IMPACT = {"energy", "shipping", "food", "medicine", "sanction"}
HOT = {"IR", "IQ", "RU", "UA", "YE", "SA", "IL", "QA", "AE", "KW", "VE", "SY", "LB", "LY", "SD"}
INDOPAC = {"TW", "CN", "JP", "KP", "KR", "PH", "VN", "TH", "KH", "MM", "AU", "ID", "MY", "SG"}


def classify(item, src, radar):
    """回傳補上標籤的項目；與主題無關則回傳 None。"""
    t, l = item["title"], item["lang"]
    c = tag_country(t, l)
    if radar == "epidemic":
        d = tag_disease(t, l)
        if len(d) > 1 and "outbreak" in d:
            d.remove("outbreak")
        if "covid" in d and "mers" in d:
            d.remove("covid")
        if len(d) > 1 and "avian" in d and "flu" in d:
            d.remove("flu")
        if src.get("filter") and not d:
            return None
        if not c and src.get("default_country"):
            c = [src["default_country"]]
        return {**item, "countries": c[:4], "tags": d[:4]}
    w = set(tag_war(t, l))
    if src.get("filter") and not w:
        return None
    sec = []
    if w & COMBAT and (c or src.get("default_country")):
        if not c:
            c = [src["default_country"]]
        # 純粹的「軍事」字眼要牽涉印太或同時有其他衝突字眼才收
        if set(c) & INDOPAC:
            sec.append("indopac")
        if w & (COMBAT - {"drill"}) and not set(c) <= INDOPAC or (w & {"drill"} and set(c) - INDOPAC and len(w & COMBAT) > 1):
            sec.append("conflict")
        if not sec:
            sec.append("conflict")
    if w & IMPACT and (w & COMBAT or src.get("impact") and set(c) & HOT or "sanction" in w or "shipping" in w):
        sec.append("impact")
    if not sec:
        return None
    return {**item, "countries": c[:4], "tags": [k for k in TOP["war"] if k in w][:4], "sections": sec}


# ---------- 抓取 ----------

S = requests.Session()
S.headers["User-Agent"] = UA
_robots = {}


def allowed(url):
    p = urlsplit(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = S.get(host + "/robots.txt", timeout=(8, 10))
            rp.parse(r.text.splitlines() if r.ok and "<html" not in r.text[:500].lower() else [])
        except requests.RequestException:
            rp.parse([])
        _robots[host] = rp
    return _robots[host].can_fetch(UA, url)


def get(url, tries=2, limit=60, **kw):
    for i in range(tries):
        try:
            r = S.get(url, timeout=(20, 45), stream=True, **kw)
            r.raise_for_status()
            end, buf = time.monotonic() + limit, []
            for c in r.iter_content(1 << 16):  # 限制總下載時間，避免極慢的網站卡住整次更新
                buf.append(c)
                if time.monotonic() > end:
                    r.close()
                    raise ValueError(f"下載太慢（{limit} 秒只收到 {sum(map(len, buf)) >> 10} KB）")
            r._content = b"".join(buf)
            return r
        except requests.RequestException as e:
            code = getattr(e.response, "status_code", 0) or 0
            if i == tries - 1 or 400 <= code < 500 and code != 429:
                raise
            time.sleep(4)


def clean(s):
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]*>|\]\]>", "", unescape(s or "")))).strip()


def canon(url):
    p = urlsplit(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query) if not re.match(r"utm_|at_|fbclid|gclid|ref$|maca$", k)]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ") if dt else None


def mkdate(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d", "%Y-%m-%d"):
        try:
            d = datetime.strptime(s.replace("Z", "+0000"), f)
            return d if d.tzinfo else d.replace(tzinfo=TPE)
        except ValueError:
            pass
    return None


def item(src, title, link, dt):
    link = canon(urljoin(src.get("home", ""), link))
    if not title or urlsplit(link).scheme not in ("http", "https"):
        return None
    if dt and dt > NOW + timedelta(hours=14):
        dt = NOW
    return {"id": hashlib.sha1(link.encode()).hexdigest()[:12], "title": clean(title)[:300], "url": link,
            "source": src["id"], "name": src["name"], "kind": src["kind"], "lang": src["lang"],
            "date": iso(dt)}


def rows(text):
    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))


def col(row, *names):
    for n in names:
        for k in row:
            if k and k.strip().strip('"') == n:
                return (row[k] or "").strip()
    return ""


def read_source(src):
    if not src.get("opendata") and not allowed(src["url"]):
        raise PermissionError("網站的 robots.txt 不允許自動抓取")
    r = get(src["url"], limit=240 if src.get("opendata") else 60)
    kind = src.get("type", "rss")
    if kind == "who_don":
        return [item(src, v.get("OverrideTitle") if v.get("UseOverrideTitle") else v["Title"],
                     "https://www.who.int/emergencies/disease-outbreak-news/item/" + v["UrlName"],
                     mkdate(v["PublicationDateAndTime"])) for v in r.json()["value"]]
    if kind == "tcdc_epi":
        out = []
        for x in rows(r.content.decode("utf-8-sig", "replace")):
            dt = mkdate(col(x, "effective") or col(x, "sent"))
            if not dt or dt < NOW - timedelta(days=30):
                continue
            it = item(src, col(x, "headline"), col(x, "web") or src["home"], dt)
            if it:
                it["id"] = hashlib.sha1((it["title"] + it["date"]).encode()).hexdigest()[:12]
                it["hint"] = f'{col(x, "areaDesc")} {col(x, "alert_disease")}'
                out.append(it)
        return out
    f = feedparser.parse(r.content)
    if not f.entries:
        raise ValueError("收到的內容不是有效的 RSS")
    out = []
    for e in f.entries:
        tm = e.get("published_parsed") or e.get("updated_parsed")
        dt = datetime(*tm[:6], tzinfo=timezone.utc) if tm else None
        out.append(item(src, e.get("title"), e.get("link") or "", dt))
    return out


def fetch_source(src):
    st = {"id": src["id"], "name": src["name"], "lang": src["lang"], "kind": src["kind"], "radar": src["radar"],
          "home": src.get("home"), "ok": False, "read": 0, "kept": 0}
    res = {k: [] for k in ("epidemic", "war")}
    try:
        its = [i for i in read_source(src) if i][:PER_SOURCE]
        if not its:
            raise ValueError("來源沒有任何項目")
        st.update(ok=True, read=len(its), latest=max((i["date"] or "" for i in its), default="") or None)
        for i in its:
            hint = i.pop("hint", "")
            for radar in src["radar"]:
                probe = {**i, "title": f'{i["title"]} {hint}'} if hint else i
                c = classify(probe, src, radar)
                if c:
                    c["title"] = i["title"]
                    if src.get("keep_days"):
                        c["keep"] = src["keep_days"]
                    res[radar].append(c)
        st["kept"] = len({i["id"] for v in res.values() for i in v})
    except Exception as e:  # 每個來源獨立失敗
        st["error"] = reason(e)
    return st, res


def reason(e):
    r = getattr(e, "response", None)
    if r is not None:
        return f"網站回應錯誤 {r.status_code}"
    if isinstance(e, requests.Timeout):
        return "連線逾時" if isinstance(e, requests.ConnectTimeout) else "網站太久沒有回應"
    if isinstance(e, requests.ConnectionError):
        return "無法連線"
    return str(e)[:120] or type(e).__name__


def gkg(stamp, translated):
    """讀一個 15 分鐘索引檔，產生（日期, 網域, 網址, 主題, 語言, 標題）。"""
    r = get(f'{CFG["gdelt"]["base"]}{stamp}{".translation" if translated else ""}.gkg.csv.zip', tries=1)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z, z.open(z.namelist()[0]) as f:
        for ln in io.TextIOWrapper(f, "utf-8", "replace", newline="\n"):
            c = ln.rstrip("\n").split("\t")
            if len(c) < 27:
                continue
            m = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", c[26])
            if m:
                g = re.search(r"srclc:(\w+)", c[25])
                yield c[1], c[3], c[4], c[7], g[1] if g else "eng", m[1]


def search_gdelt():
    """每日主動搜尋：掃描 GDELT 過去 24 小時的多語新聞索引（每小時取一份）。"""
    g, res = CFG["gdelt"], {"epidemic": [], "war": []}
    st = {l: {"id": "gdelt_" + l, "name": "全球新聞搜尋（GDELT）", "lang": l, "kind": "search", "radar": ["epidemic", "war"],
              "home": "https://www.gdeltproject.org", "ok": False, "read": 0, "kept": 0} for l in g["langs"].values()}
    n, dom, seen, err = Counter(), Counter(), set(), ""
    end = time.monotonic() + 720
    base = (NOW - timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    for h in range(g["hours"]):
        for tr in (True, False):
            if time.monotonic() > end:
                err = err or "本次搜尋時間用完"
                break
            stamp = (base - timedelta(hours=h)).strftime("%Y%m%d%H%M%S")
            try:
                for d, domain, url, themes, lc, title in gkg(stamp, tr):
                    lang = g["langs"].get(lc)
                    if not lang:
                        continue
                    st[lang]["ok"] = True
                    st[lang]["read"] += 1
                    for radar, codes in g["themes"].items():
                        if n[radar, lang] >= g["per_lang"] or dom[radar, domain] >= g["per_domain"] or (radar, title) in seen:
                            continue
                        if not any(t in themes for t in codes):
                            continue
                        seen.add((radar, title))
                        src = {"id": "gdelt", "name": domain, "kind": "search", "lang": lang, "filter": True}
                        it = item(src, title, url, datetime.strptime(d, "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc))
                        c = it and classify(it, src, radar)
                        if c and c["countries"]:
                            res[radar].append(c)
                            n[radar, lang] += 1
                            dom[radar, domain] += 1
                            st[lang]["kept"] += 1
            except Exception as e:  # 個別時段缺檔很常見，跳過
                err = reason(e)
    for x in st.values():
        if not x["ok"]:
            x["error"] = err or "沒有這個語言的新聞"
    return list(st.values()), res


# ---------- 整合 ----------


def merge(old, new):
    prev = {i["id"]: mark_state(i) for i in old}
    for i in map(mark_state, new):
        o = prev.get(i["id"])
        i["seen"] = o["seen"] if o else iso(NOW)
        if o and not i["date"]:
            i["date"] = o["date"]
        i["date"] = i["date"] or i["seen"]
        prev[i["id"]] = i
    out, titles = [], {}
    rank = {"official": 0, "intl": 0, "public": 1, "state": 1, "media": 1, "search": 2}
    for i in sorted(prev.values(), key=lambda x: (rank[x["kind"]], x["date"])):
        if i["date"] < iso(NOW - timedelta(days=i.get("keep", KEEP_DAYS))):
            continue
        k = re.sub(r"\W+", "", i["title"]).lower()[:80]
        if k in titles and len(k) > 8:  # 同標題的轉載併入第一則
            t = titles[k]
            if i["name"] != t["name"] and i["name"] not in t.setdefault("also", []):
                t["also"] = (t["also"] + [i["name"]])[:8]
            continue
        titles[k] = i
        out.append(i)
    out.sort(key=lambda x: x["date"], reverse=True)
    # 超過上限時先捨棄最舊的搜尋結果，固定來源（官方與媒體）仍留滿 14 天
    over = len(out) - MAX_ITEMS
    if over > 0:
        drop = {i["id"] for i in [i for i in reversed(out) if i["kind"] == "search"][:over]}
        out = [i for i in out if i["id"] not in drop][:MAX_ITEMS]
    return out


def focus(items, days=3, top=80):
    """同一國家＋同一主題的報導合併成一個焦點，依不同來源數排序。"""
    since, g = iso(NOW - timedelta(days=days)), defaultdict(list)
    for i in items:
        if i["date"] < since:
            continue
        for c in i["countries"][:2]:
            for t in i["tags"][:2]:
                if t not in ("outbreak",):
                    g[c, t].append(i)
    out = []
    for (c, t), v in g.items():
        srcs = {x for i in v for x in [i["name"], *i.get("also", [])]}
        if len(srcs) < 2 and not any(i["kind"] in ("official", "intl") for i in v):
            continue
        off = sum(i["kind"] in ("official", "intl") for i in v)
        out.append({"country": c, "tag": t, "count": len(v), "sources": len(srcs), "langs": sorted({i["lang"] for i in v}),
                    "official": off, "state": sum(i["kind"] == "state" for i in v), "ids": [i["id"] for i in sorted(v, key=lambda i: (i["kind"] not in ("official", "intl"), i["kind"] == "search"))][:12],
                    "sections": sorted({s for i in v for s in i.get("sections", [])})})
    out.sort(key=lambda f: (f["sources"] + 3 * min(f["official"], 2), f["count"]), reverse=True)
    # 每個國家最多 3 個焦點，避免版面被單一戰區佔滿
    n, res, sets = Counter(), [], []
    for f in out:
        ids = {i["id"] for i in g[f["country"], f["tag"]]}
        # 同一批報導同時提到兩國（烏俄停火）就併成一個焦點
        twin = next((r for r, s in sets if r["tag"] == f["tag"] and len(ids & s) >= 0.6 * len(ids)), None)
        if twin:
            twin.setdefault("with", [])
            if len(twin["with"]) < 2 and len(ids) >= 0.3 * twin["count"]:
                twin["with"].append(f["country"])
            continue
        sets.append((f, ids))
        if n[f["country"]] < 3:
            n[f["country"]] += 1
            res.append(f)
    return res[:top]


# ---------- 疾管署結構化資料 ----------

BY3 = {v["a3"]: k for k, v in CTY.items()}
BYN = {v["n"]: k for k, v in CTY.items() if v["n"]}


def to_a2(codes, *names):
    out = []
    for c in re.split(r"[,;、\s]+", codes or ""):
        c = c.strip().upper()
        a = c if c in CTY else BY3.get(c) or BYN.get(c.zfill(3) if c.isdigit() else "")
        if a and a not in out:
            out.append(a)
    if not out:
        for n in names:
            out += [c for c in tag_country(n, "zh") + tag_country(n, "en") if c not in out]
    return out


def level_of(s):
    m = re.search(r"第?\s*([一二三123])\s*級|Level\s*([123])", s, re.I)
    if m:
        return {"一": 1, "二": 2, "三": 3}.get(m[1]) or int(m[1] or m[2])
    for k, v in (("警告", 3), ("Warning", 3), ("警示", 2), ("Alert", 2), ("注意", 1), ("Watch", 1)):
        if k in s:
            return v
    return 0


# 2020 年的新冠警示已由 2023 年的「新冠併發重症」取代，但開放資料仍保留舊列
SUPERSEDED = {"嚴重特殊傳染性肺炎"}


def advisories():
    r = get("https://www.cdc.gov.tw/CountryEpidLevel/ExportCSV?type=0&fileName=TCDCTravelAlertAll.csv", limit=240)
    latest = {}
    rs = rows(r.content.decode("utf-8-sig", "replace"))
    for x in rs:
        dt = mkdate(col(x, "effective"))
        area, dis, sev = col(x, "areaDesc"), col(x, "alert_disease"), col(x, "severity_level")
        if not dt or not area or dis in SUPERSEDED:
            continue
        for a in to_a2(col(x, "ISO3166"), area, col(x, "areaDesc_EN")):
            k = (a, dis, col(x, "areaDetail"))
            if k not in latest or dt >= latest[k][0]:
                latest[k] = (dt, {"country": a, "area": area, "detail": col(x, "areaDetail")[:120], "disease": dis,
                             "level": 0 if "解除" in sev + col(x, "alert_title") else level_of(sev), "date": iso(dt),
                             "url": col(x, "web")})
    out = [v for _, v in latest.values() if v["level"]]
    if not out:
        raise ValueError(f"欄位格式可能改變（讀到 {len(rs)} 列）")
    wide = {d for d, k in Counter(d for d, _ in {(v["disease"], v["country"]) for v in out}).items() if k >= 150}
    for v in out:
        if v["disease"] in wide:
            v["global"] = True  # 全球一體適用，不用來替地圖上色
    return sorted(out, key=lambda v: (-v["level"], v["date"]), reverse=False)


def dengue():
    r = get("https://od.cdc.gov.tw/eic/Dengue_Daily_last12m.csv", limit=240)
    wk, src, area, last = defaultdict(lambda: [0, 0]), Counter(), Counter(), None
    month = (NOW - timedelta(days=30)).astimezone(TPE).date()
    for x in rows(r.content.decode("utf-8-sig", "replace")):
        dt = mkdate(col(x, "發病日"))
        if not dt:
            continue
        n = int(float(col(x, "確定病例數") or 1))
        imp = col(x, "是否境外移入") == "是"
        d = dt.date()
        wk[(d - timedelta(days=d.weekday())).isoformat()][imp] += n
        last = max(last or d, d)
        if d >= month:
            (src if imp else area)[col(x, "感染國家") if imp else col(x, "居住縣市")] += n
    if not last:
        raise ValueError("欄位格式可能改變")
    start = NOW.astimezone(TPE).date()
    start -= timedelta(days=start.weekday())
    weeks = [(start - timedelta(weeks=k)).isoformat() for k in range(51, -1, -1)]
    return {"weeks": weeks, "local": [wk[w][0] if w in wk else 0 for w in weeks], "imported": [wk[w][1] if w in wk else 0 for w in weeks],
            "from": src.most_common(6), "areas": area.most_common(6), "latest": last.isoformat()}


def weekly(url, num, den=None):
    r = get(url, limit=240)
    a, b = Counter(), Counter()
    for x in rows(r.content.decode("utf-8-sig", "replace")):
        try:
            k = (int(col(x, "年")), int(col(x, "週")))
            a[k] += int(float(col(x, num) or 0))
            if den:
                b[k] += int(float(col(x, den) or 0))
        except ValueError:
            continue
    if not a:
        raise ValueError("欄位格式可能改變")
    y, w, _ = NOW.astimezone(TPE).isocalendar()
    ks = [k for k in sorted(a) if k < (y, w)][-104:]  # 本週還沒結束，不列入
    return {"weeks": [f"{y}-{w:02d}" for y, w in ks],
            "values": [round(100 * a[k] / b[k], 2) if den and b[k] else a[k] for k in ks]}


def structured():
    old = load(DATA / "taiwan.json", {}) or {}
    out, stats = {}, []
    jobs = {
        "advisories": ("疾管署 國際旅遊疫情建議等級", "https://data.gov.tw/dataset/10567", advisories),
        "dengue": ("疾管署 登革熱每日病例", "https://data.gov.tw/dataset/179288", dengue),
        "ili": ("疾管署 類流感健保就診", "https://data.gov.tw/dataset/14593",
                lambda: weekly("https://od.cdc.gov.tw/eic/NHI_Influenza_like_illness.csv", "類流感健保就診人次", "健保就診總人次")),
        "ev": ("疾管署 腸病毒急診就診", "https://data.gov.tw/dataset/14587",
               lambda: weekly("https://od.cdc.gov.tw/eic/RODS_EnteroviralInfection.csv", "腸病毒急診就診人次")),
    }
    for k, (name, home, fn) in jobs.items():
        st = {"id": k, "name": name, "lang": "zh", "kind": "official", "radar": ["epidemic"], "home": home, "ok": False, "read": 0, "kept": 0}
        try:
            v = fn()
            out[k] = {"data": v, "updated": iso(NOW)}
            n = len(v) if isinstance(v, list) else len(v["weeks"])
            st.update(ok=True, read=n, kept=n)
        except Exception as e:
            st["error"] = reason(e)
            if k in old:
                out[k] = old[k]  # 保留上次成功的資料，頁面會標示日期
        stats.append(st)
    return stats, out


def dump(name, obj):
    DATA.mkdir(exist_ok=True)
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), "utf-8")


def main():
    with ThreadPoolExecutor(10) as ex:
        gd, tw = ex.submit(search_gdelt), ex.submit(structured)
        got = list(ex.map(fetch_source, CFG["sources"]))
        gstats, gres = gd.result()
        tstats, taiwan = tw.result()
    stats = tstats + [s for s, _ in got] + gstats
    before = {s["id"]: s for s in (load(DATA / "status.json", {}) or {}).get("sources", [])}
    for s in stats:
        s["last_ok"] = iso(NOW) if s["ok"] else before.get(s["id"], {}).get("last_ok")
    for radar in ("epidemic", "war"):
        old = (load(DATA / f"{radar}.json", {}) or {}).get("items", [])
        items = merge(old, [i for _, r in got for i in r[radar]] + gres[radar])
        dump(f"{radar}.json", {"updated": iso(NOW), "items": items, "focus": focus(items)})
        print(f"{radar}: {len(items)} 則")
    dump("taiwan.json", taiwan)
    dump("status.json", {"updated": iso(NOW), "sources": stats})
    dump("labels.json", {"countries": {k: v["zh"] for k, v in CTY.items()},
                         "diseases": {k: v["zh"] for k, v in TOP["diseases"].items()},
                         "war": {k: v["zh"] for k, v in TOP["war"].items()}})
    for s in stats:
        print("OK  " if s["ok"] else "FAIL", s["id"], s["read"], s["kept"], s.get("latest") or "", s.get("error", ""))
    ok = sum(s["ok"] for s in stats)
    print(f"{ok}/{len(stats)} 個來源成功")
    if ok < len(stats) * 0.3:
        sys.exit("超過七成來源失敗，請檢查網路或程式")


if __name__ == "__main__":
    main()
