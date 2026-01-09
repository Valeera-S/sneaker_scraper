import asyncio, json, re
from urllib.parse import urlparse
from pathlib import Path
from playwright.async_api import async_playwright

# ================== 只需要更改这几行 ==================
URL = "https://stockx.com/air-jordan-luka-5-venom"

CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

PW_USER_DATA_DIR = r"./pw_profile"
# ======================================================


# -------------------- 工具函数 --------------------
def get_urlkey(url: str) -> str:
    return urlparse(url).path.strip("/").split("/")[0]

def norm_ws(s):
    if not s:
        return None
    return re.sub(r"\s+", " ", s).strip()

def extract_money(text):
    if not text:
        return None
    t = text.replace(",", "")
    m = re.search(r"\$\s*([0-9]{1,6})", t)
    return int(m.group(1)) if m else None

def extract_int(text):
    if not text:
        return None
    m = re.search(r"([0-9]{1,9})", text.replace(",", ""))
    return int(m.group(1)) if m else None

def parse_release_date(text):
    if not text:
        return None
    m = re.search(r"\b(\d{2}/\d{2}/\d{4})\b", text)
    return m.group(1) if m else None

def deep_find_all(obj, key):
    found = []
    def rec(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == key:
                    found.append(v)
                rec(v)
        elif isinstance(x, list):
            for v in x:
                rec(v)
    rec(obj)
    return found

def product_matches(p, urlkey, styleId):
    if not isinstance(p, dict):
        return False
    if p.get("urlKey") == urlkey:
        return True
    if styleId and p.get("styleId") == styleId:
        return True
    if styleId and (p.get("style_id") == styleId or p.get("style") == styleId):
        return True
    return False

def pick_best_last90_market_nodes(data):
    candidates = []
    for m in deep_find_all(data, "market"):
        if not isinstance(m, dict):
            continue
        stats = m.get("statistics") or {}
        last90 = stats.get("last90Days") or {}
        if not isinstance(last90, dict):
            continue

        avg = last90.get("averagePrice")
        sc = last90.get("salesCount")

        if (isinstance(sc, (int, float)) and sc > 0) or (isinstance(avg, (int, float)) and avg > 0):
            candidates.append((sc or 0, avg or 0, last90))

    candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [c[2] for c in candidates]

async def get_block_text(page, label):
    loc = page.locator(f"text={label}").first
    if not await loc.count():
        return None
    try:
        return await loc.evaluate("(el) => (el.closest('div') || el.parentElement).innerText")
    except:
        try:
            return await loc.text_content()
        except:
            return None
        
# -------------------- DOM: Product Details 解析 --------------------
DETAIL_LABELS = ["Style", "Colorway", "Retail Price", "Release Date", "Restock Date"]

def parse_product_details_block(block_text: str) -> dict:

    out = {}
    if not block_text:
        return out
    lines = [norm_ws(x) for x in block_text.splitlines()]
    lines = [x for x in lines if x]

    i = 0
    lower_map = {lbl.lower(): lbl for lbl in DETAIL_LABELS}
    while i < len(lines):
        line = lines[i]
        key = lower_map.get(line.lower())
        if key:
            val = None
            if i + 1 < len(lines):
                nxt = lines[i + 1]
                if nxt.lower() not in lower_map:
                    val = nxt
            out[key] = val
            i += 1
        else:
            for lbl in DETAIL_LABELS:
                if line.lower().startswith(lbl.lower() + " "):
                    out[lbl] = line[len(lbl):].strip()
                    break
        i += 1

    return out

async def get_product_details_kv(page) -> dict:

    details = page.locator(
        "xpath=//*[contains(., 'Product Details') and contains(., 'Retail Price') and contains(., 'Colorway')]"
    ).first
    if not await details.count():
        return {}
    try:
        txt = await details.inner_text()
    except:
        return {}
    return parse_product_details_block(txt)


# -------------------- DOM: Historical Data 抓取 --------------------
async def read_historical_dom(page, timeout_ms=45000):
    try:
        await page.locator("text=Historical Data").first.scroll_into_view_if_needed()
    except:
        pass
    await page.wait_for_timeout(800)

    sales_card = page.locator("text=Number of Sales").first.locator("xpath=ancestor::div[1]")
    avg_card   = page.locator("text=Average Sale Price").first.locator("xpath=ancestor::div[1]")

    start = asyncio.get_event_loop().time()
    avg = None
    sales = None
    printed = False

    while True:
        try:
            sales_text = await sales_card.inner_text()
        except:
            sales_text = None
        try:
            avg_text = await avg_card.inner_text()
        except:
            avg_text = None

        if sales is None and sales_text:
            lines = [x.strip() for x in sales_text.splitlines() if x.strip()]
            for line in reversed(lines):
                m = re.search(r"^\d{1,9}$", line.replace(",", ""))
                if m:
                    sales = int(line.replace(",", ""))
                    break

        if avg is None and avg_text:
            lines = [x.strip() for x in avg_text.splitlines() if x.strip()]

            for line in reversed(lines):
                m = re.search(r"^\$\s*([0-9]{1,6})$", line.replace(",", ""))
                if m:
                    avg = int(m.group(1))
                    break


        if not printed:
            print("SALES_CARD_TEXT:", sales_text)
            print("AVG_CARD_TEXT:", avg_text)
            printed = True

        if avg is not None and sales is not None:
            return avg, sales

        if (asyncio.get_event_loop().time() - start) * 1000 > timeout_ms:
            return avg, sales

        await page.wait_for_timeout(800)

# -------------------- 主逻辑 --------------------
async def main():
    urlkey = get_urlkey(URL)

    out = {
        "url": URL,
        "urlKey": urlkey,
        "name": None,
        "styleId": None,
        "colorway": None,
        "retail_price": None,
        "release_date": None,
        "current_buy_now_price": None,
        "number_of_sales_last_3_months": None,
        "average_sale_price_last_3_months": None,
        "source_api": None,
    }

    dom_historical_ok = False
    last90_candidates = []
    api_sources = set()

    Path(PW_USER_DATA_DIR).mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=PW_USER_DATA_DIR,
            executable_path=CHROME_EXE,
            headless=False,
            viewport={"width": 1280, "height": 800},
            locale="en-US",
            timeout=300000,
            args=["--disable-blink-features=AutomationControlled"],
        )

        page = context.pages[0] if context.pages else await context.new_page()

        async def on_response(resp):
            try:
                ct = (resp.headers.get("content-type") or "").lower()
                if "json" not in ct:
                    return
                data = await resp.json()

                matched = False
                for prod in deep_find_all(data, "product"):
                    if product_matches(prod, urlkey, out["styleId"]):
                        matched = True
                        break
                if not matched:
                    for k in deep_find_all(data, "urlKey"):
                        if k == urlkey:
                            matched = True
                            break
                if not matched:
                    return

                markets = pick_best_last90_market_nodes(data)
                if markets:
                    last90_candidates.extend(markets)
                    api_sources.add(resp.url)
            except:
                return

        page.on("response", on_response)

        await page.goto(URL, wait_until="domcontentloaded", timeout=120000)
        await page.wait_for_timeout(2000)

        title = await page.title()
        m_name = re.match(r"^(.*?)\s+Men'?s\s+-\s+", title)
        out["name"] = norm_ws(m_name.group(1)) if m_name else norm_ws(title.split("-")[0])

        m_style = re.search(r"-\s*([A-Z0-9]+-\d+\s*/\s*[A-Z0-9]+-\d+)\s*-\s*US", title)
        if m_style:
            out["styleId"] = m_style.group(1).strip()

        details_kv = await get_product_details_kv(page)

        # styleId fallback
        if out["styleId"] is None and details_kv.get("Style"):
            out["styleId"] = norm_ws(details_kv.get("Style"))

        if details_kv.get("Colorway"):
            out["colorway"] = norm_ws(details_kv.get("Colorway"))

        if details_kv.get("Retail Price"):
            out["retail_price"] = extract_money(details_kv.get("Retail Price"))

        if details_kv.get("Release Date"):
            out["release_date"] = parse_release_date(details_kv.get("Release Date")) or norm_ws(details_kv.get("Release Date"))

        buy_block = await get_block_text(page, "Buy Now for")
        out["current_buy_now_price"] = extract_money(buy_block)

        await page.mouse.wheel(0, 12000)
        await page.wait_for_timeout(4000)

        avg_dom, sales_dom = await read_historical_dom(page, timeout_ms=45000)
        
        if sales_dom is not None and avg_dom is not None:
            out["number_of_sales_last_3_months"] = sales_dom
            out["average_sale_price_last_3_months"] = avg_dom
            dom_historical_ok = True

        await page.wait_for_timeout(2000)
        await context.close()

    # API 兜底（DOM 拿到了就不需要它）
    if not dom_historical_ok:
        best = None
        best_sc = -1
        best_avg = -1
        for last90 in last90_candidates:
            sc = last90.get("salesCount") or 0
            avg = last90.get("averagePrice") or 0
            if (sc > best_sc) or (sc == best_sc and avg > best_avg):
                if sc > 0 or avg > 0:
                    best = last90
                    best_sc = sc
                    best_avg = avg
        if best:
            out["average_sale_price_last_3_months"] = out["average_sale_price_last_3_months"] or best.get("averagePrice")
            out["number_of_sales_last_3_months"] = out["number_of_sales_last_3_months"] or best.get("salesCount")
            out["source_api"] = sorted(api_sources)[0] if api_sources else None

    filename = f"{urlkey}_simple.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(">>>", filename)
    print(json.dumps(out, ensure_ascii=False, indent=2))


asyncio.run(main())
