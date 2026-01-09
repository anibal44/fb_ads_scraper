# Facebook Ads Library Instagram Scraper

A Streamlit web app that scrapes the Facebook Ads Library to find video ads with Instagram profile links.

## Features

- **Web UI** - Easy-to-use Streamlit interface
- **Keyword Search** - Search ads by keywords (supports .md, .txt, .csv file upload)
- **Instagram Extraction** - Finds Instagram profile URLs in ads
- **Page Name Detection** - Extracts the advertiser/page name running each ad
- **Live Progress** - Real-time logging and progress tracking
- **Export** - Download results as Markdown or CSV

## Installation

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/fb_ads_scraper.git
cd fb_ads_scraper

# Install dependencies
pip install -r requirements.txt

# Install Playwright browser
playwright install chromium
```

## Usage

```bash
# Start the app
streamlit run app.py
```

Then open http://localhost:8501 in your browser.

### Steps:
1. Enter keywords (one per line) or upload a file
2. Select country (default: BR)
3. Set max ads limit
4. Click **START SCRAPING**
5. Watch the live log as it finds Instagram profiles
6. Export results when done

## Output

Results include:
- Instagram handle
- Instagram URL
- Advertiser page name
- Keyword used

### Markdown Export
Creates Obsidian-compatible markdown files with tables.

### CSV Export
Standard CSV format for spreadsheets.

## Configuration

Settings available in the sidebar:
- **Country** - BR, US, GB, etc.
- **Max ads per keyword** - Limit results
- **Scroll delay** - Rate limiting (2-4 seconds recommended)
- **Headless mode** - Run browser invisibly

## Tech Stack

- **Streamlit** - Web UI
- **Playwright** - Browser automation
- **Python 3.9+**

## Files

```
fb_ads_scraper/
├── app.py           # Streamlit UI
├── scraper.py       # Browser automation & extraction
├── checkpoint.py    # Save/resume functionality
├── output.py        # Markdown/CSV generation
├── requirements.txt # Dependencies
└── data/
    ├── checkpoints/ # Progress saves
    └── exports/     # Generated reports
```

## License

MIT
