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

*Windows