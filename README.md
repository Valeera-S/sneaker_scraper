# StockX Product Scraper (Playwright)

This project uses **Playwright (Python)** to scrape product information from **StockX product pages**, including:

- Product name
- Style ID
- Colorway
- Retail price
- Release date
- Current Buy Now price
- **Number of sales (last 3 months)**
- **Average sale price (last 3 months)**

The scraper relies primarily on **DOM extraction** (what you see on the page), with a lightweight API fallback.

---

## 1. Requirements

- **Windows / macOS / Linux**
- **Python 3.9+** (tested on Python 3.12 / 3.13)
- **Google Chrome** installed

---

## 2. Recommended: Create a Virtual Environment

From the project directory:

```bash
python -m venv venv
```

Activate it:

**Windows (PowerShell)**

```bash
venv\Scripts\Activate
```

**macOS / Linux**

```bash
source venv/bin/activate
```

---

## 3. Install Dependencies

Install Playwright:
```bash
pip install playwright
```

Install Playwright browsers:
```bash
python -m playwright install
```

---

## 4. Configure the Script

Open the Python script and edit **only the following lines**:

```bash
URL = "https://stockx.com/air-jordan-luka-5-venom"

CHROME_EXE = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
# or (on some systems):
# CHROME_EXE = r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

PW_USER_DATA_DIR = r"./pw_profile"
```

## Configuration Notes

- **URL**  
  Replace with **any StockX product page** you want to scrape.

- **CHROME_EXE**  
  Path to your local Chrome installation.

- **PW_USER_DATA_DIR**  
  A dedicated Playwright browser profile directory.
  - Stores cookies, cache, and session data
  - Created automatically on first run
  - Safe to delete anytime

---

## 5. Run the Scraper

From the project directory:

```bash
python test.py
```
A Chrome window will open automatically and navigate to the product page.

## 6. Output

After the script finishes, a JSON file will be created:

```text
<urlKey>_simple.json
```

Example:
```json
{
  "url": "https://stockx.com/air-jordan-luka-5-venom",
  "urlKey": "air-jordan-luka-5-venom",
  "name": "Jordan Luka 5 Venom",
  "styleId": "HV8082-302 / HV8087-302",
  "colorway": "Illusion Green/Black/Illusion Green",
  "retail_price": 135,
  "release_date": "01/08/2026",
  "current_buy_now_price": 165,
  "number_of_sales_last_3_months": 11,
  "average_sale_price_last_3_months": 223,
  "source_api": null
}
```

## 7. How It Works (High Level)

1. Launches **real Google Chrome** via Playwright (persistent profile)
2. Loads the StockX product page
3. Extracts product metadata from the DOM
4. Scrolls to trigger dynamic “Historical Data” loading
5. Parses **Number of Sales** and **Average Sale Price** directly from visible page cards
6. Saves results to a clean JSON file

---

## 8. Disclaimer

This project is for **educational and research purposes only.**

Please respect StockX’s Terms of Service.

---

## 9. Liscense

MIT License

---
