# 📍 Tamil Nadu Google Maps Business Scraper

A **production-ready** Python scraper that collects business data from Google Maps for **Tamil Nadu, India**, using the **Google Places API**.

It automatically identifies businesses **without a website** and exports results to **CSV**, **JSON**, and **Excel** — plus a beautiful dark-mode **web dashboard**.

---

## ✨ Features

| Feature | Details |
|---|---|
| 🗺️ **Multi-city** | 24 Tamil Nadu cities (Chennai, Coimbatore, Madurai, Trichy, Salem…) |
| 🏪 **Multi-category** | Restaurants, gyms, salons, dentists, clinics, bakeries, coaching centres, real estate |
| 🔍 **Website detection** | Tags every business as `Has Website` or `No Website` |
| 📄 **CSV + JSON + Excel** | UTF-8 CSV, styled XLSX, and JSON for the dashboard |
| 📧 **Email harvesting** | Optionally scrapes contact emails from business websites |
| 🏙️ **City auto-expansion** | Discovers more Tamil Nadu towns via OpenStreetMap (no key needed) |
| 🛡️ **Rate limiting** | Random delays + exponential-backoff retries |
| 🔁 **Deduplication** | Never adds the same business twice across city/category combos |
| 📊 **Dashboard** | Drag-and-drop web UI with live filtering, sorting, and CSV export |
| 🖥️ **Rich CLI** | Coloured progress bars, spinners, and a summary table |

---

## 📁 Project Structure

```
web-scraper/
├── scraper/
│   ├── __init__.py
│   ├── scraper.py          # Core — Google Places API + pagination
│   ├── exporter.py         # CSV / JSON / Excel export
│   ├── email_scraper.py    # Optional — harvest emails from websites
│   ├── city_expander.py    # Curated city list + Nominatim auto-expand
│   └── utils.py            # Rate limiting, retries, deduplication
├── dashboard/
│   ├── index.html          # Web UI dashboard
│   ├── style.css
│   └── app.js
├── results/                # ← Scraped output files saved here
├── main.py                 # CLI entry point
├── requirements.txt
└── README.md
```

---

## 🚀 Setup & Installation

### Step 1 — Prerequisites
- **Python 3.9+** (check: `python --version`)
- A **Google Cloud project** with the **Places API** enabled
- A **Google Maps API key** (see below)

### Step 2 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 3 — Get a Google Maps API Key

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → **APIs & Services → Enable APIs**
3. Search for and enable **"Places API"**
4. Go to **APIs & Services → Credentials → Create API key**
5. (Optional) Restrict the key to the Places API for security

> **Pricing note:** The Places API has a free tier ($200/month credit). Text Search is ~$0.017/request and Place Details is ~$0.017/request. For 60 results per city/category pair across 24 cities × 8 categories, estimate ~1,000–5,000 API calls per full run.

---

## ▶️ Running the Scraper

### Basic run (default: 24 cities × 8 categories × 60 results/pair):
```bash
python main.py --api-key YOUR_API_KEY_HERE
```

### Only businesses WITHOUT a website:
```bash
python main.py --api-key YOUR_API_KEY_HERE --no-website-only
```

### Limit to specific cities and categories:
```bash
python main.py --api-key YOUR_API_KEY_HERE \
  --cities Chennai Madurai Coimbatore \
  --categories restaurants dentists
```

### Also export to Excel (.xlsx):
```bash
python main.py --api-key YOUR_API_KEY_HERE --export-excel
```

### Scrape email addresses from websites too:
```bash
python main.py --api-key YOUR_API_KEY_HERE --scrape-emails --email-workers 8
```

### Auto-discover more Tamil Nadu cities:
```bash
python main.py --api-key YOUR_API_KEY_HERE --auto-expand-cities
```

### All options combined:
```bash
python main.py \
  --api-key YOUR_API_KEY_HERE \
  --max-results 100 \
  --no-website-only \
  --export-excel \
  --scrape-emails \
  --auto-expand-cities \
  --output-csv my_leads.csv
```

---

## 📊 Output Files

All files are saved to the `results/` folder:

| File | Description |
|---|---|
| `tamilnadu_business_leads.csv` | Main CSV — open in Excel, Google Sheets |
| `tamilnadu_business_leads.json` | JSON — for the web dashboard |
| `tamilnadu_business_leads.xlsx` | Styled Excel (if `--export-excel` used) |

### CSV Columns

| Column | Example |
|---|---|
| `Business_Name` | `Sri Saravana Bhavan` |
| `Category` | `Restaurants` |
| `Address` | `21, Anna Salai, Chennai, TN 600002` |
| `City` | `Chennai` |
| `Phone_Number` | `+91 44 2345 6789` |
| `Rating` | `4.3` |
| `Number_of_Reviews` | `1842` |
| `Website` | `No Website` |
| `Website_Status` | `No Website` or `Has Website` |
| `Google_Maps_Link` | `https://www.google.com/maps/…` |

---

## 🌐 Web Dashboard

1. After scraping, open `dashboard/index.html` in any browser
2. Drag-and-drop the `results/tamilnadu_business_leads.json` file onto the page
3. Use the filters to narrow down **No Website** businesses
4. Click **Export CSV** to download a filtered subset

---

## ⚙️ All CLI Options

```
--api-key          YOUR_API_KEY          Google Maps API key (required)
--cities           Chennai Madurai ...    Override city list
--categories       restaurants gyms ...  Override category list
--auto-expand-cities                      Auto-discover more TN cities
--max-results      60                    Max results per city/category pair
--no-website-only                        Only export businesses without a website
--output-csv       leads.csv             Output CSV filename (default: tamilnadu_business_leads.csv)
--export-excel                           Also save as .xlsx
--scrape-emails                          Harvest emails from business websites
--email-workers    5                     Parallel threads for email scraping
```

---

## 🔧 Optional Improvements

### Add more cities manually
Edit `scraper/city_expander.py` → add cities to the `BASE_CITIES` list.

### Add more business categories
Edit `scraper/scraper.py` → extend the `DEFAULT_CATEGORIES` list.

### Schedule automated runs (Windows Task Scheduler)
```
Action: python C:\path\to\web-scraper\main.py --api-key YOUR_KEY
Trigger: Daily at 6:00 AM
```

### Run on a VPS (Linux cron)
```cron
0 6 * * * cd /opt/web-scraper && python main.py --api-key YOUR_KEY >> logs/cron.log 2>&1
```

---

## ⚠️ Legal & Ethical Use

- Use this tool responsibly and in accordance with [Google's Terms of Service](https://cloud.google.com/maps-platform/terms).
- Do not use scraped data to spam businesses.
- This tool is intended for **legitimate business prospecting** (e.g., web design agencies looking for clients without websites).
