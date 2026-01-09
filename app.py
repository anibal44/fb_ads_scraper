"""
Facebook Ads Library Instagram Scraper - Web UI
With live logging and synchronous execution
"""

import streamlit as st
import pandas as pd
import re
import time
from datetime import datetime
from pathlib import Path

from scraper import FacebookAdsScraper
from checkpoint import CheckpointManager
from output import generate_markdown, generate_csv

# Page config
st.set_page_config(
    page_title="FB Ads Library Scraper",
    page_icon="📊",
    layout="wide"
)

# Initialize session state
if "results" not in st.session_state:
    st.session_state.results = {"profiles": [], "ads": [], "total_ads": 0}
if "logs" not in st.session_state:
    st.session_state.logs = []


def add_log(message: str, level: str = "info"):
    """Add log message with timestamp"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    st.session_state.logs.append({"time": timestamp, "level": level, "msg": message})
    # Keep only last 100 logs
    if len(st.session_state.logs) > 100:
        st.session_state.logs = st.session_state.logs[-100:]


def parse_markdown_keywords(content: str) -> list[str]:
    """Extract keywords from markdown file content."""
    keywords = []
    lines = content.strip().split('\n')
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#') or line.startswith('>') or line.startswith('`'):
            continue
        if line.startswith('---') or line.startswith('***'):
            continue
        if line.startswith(('-', '*', '+')):
            line = line[1:].strip()
            if line.startswith('[ ]') or line.startswith('[x]'):
                line = line[3:].strip()
        numbered_match = re.match(r'^\d+[\.\)]\s*', line)
        if numbered_match:
            line = line[numbered_match.end():].strip()
        if line:
            keywords.append(line)
    return keywords


def parse_txt_keywords(content: str) -> list[str]:
    return [line.strip() for line in content.strip().split('\n') if line.strip()]


def parse_csv_keywords(content: str) -> list[str]:
    keywords = []
    for line in content.strip().split('\n'):
        if line.strip():
            keyword = line.split(',')[0].strip().strip('"').strip("'")
            if keyword and keyword.lower() != 'keyword':
                keywords.append(keyword)
    return keywords


def parse_uploaded_file(uploaded_file) -> list[str]:
    content = uploaded_file.getvalue().decode('utf-8')
    filename = uploaded_file.name.lower()
    if filename.endswith('.md'):
        return parse_markdown_keywords(content)
    elif filename.endswith('.csv'):
        return parse_csv_keywords(content)
    return parse_txt_keywords(content)


# =============================================================================
# MAIN UI
# =============================================================================

st.title("Facebook Ads Library Scraper")
st.caption("Extract Instagram profiles from video ads")

# Sidebar
with st.sidebar:
    st.header("Settings")

    country = st.selectbox("Country", ["BR", "US", "GB", "CA", "AU", "DE", "FR", "ES", "IT", "MX"], index=0)
    max_ads = st.number_input("Max ads per keyword", min_value=10, max_value=100000, value=100, step=10)
    scroll_delay = st.slider("Scroll delay (sec)", 1, 10, (2, 4))
    headless = st.checkbox("Run headless (no browser window)", value=False)

    st.divider()
    st.subheader("Output")
    output_path = st.text_input("Output folder", value="./data/exports/")

# Main area
col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("Keywords")
    keyword_text = st.text_area(
        "Enter keywords (one per line)",
        height=120,
        placeholder="telehealth\nweight loss\nsemaglutide"
    )

    uploaded_file = st.file_uploader("Or upload file (.md, .txt, .csv)", type=["md", "txt", "csv"])

    keywords = []
    if uploaded_file:
        keywords = parse_uploaded_file(uploaded_file)
        st.success(f"Loaded {len(keywords)} keywords from {uploaded_file.name}")
    elif keyword_text.strip():
        keywords = parse_txt_keywords(keyword_text)

    if keywords:
        st.info(f"Keywords: {', '.join(keywords[:5])}{'...' if len(keywords) > 5 else ''}")

with col2:
    st.subheader("Controls")
    start_btn = st.button("START SCRAPING", type="primary", use_container_width=True)

st.divider()

# Progress and Log area
progress_container = st.container()
log_container = st.container()

# Results area
results_container = st.container()

# Run scraper when START is clicked
if start_btn:
    if not keywords:
        st.error("Please enter keywords first")
    else:
        with progress_container:
            st.subheader("Progress")
            progress_bar = st.progress(0, text="Starting...")
            status_text = st.empty()
            metrics_cols = st.columns(4)
            ads_metric = metrics_cols[0].empty()
            profiles_metric = metrics_cols[1].empty()
            keyword_metric = metrics_cols[2].empty()
            time_metric = metrics_cols[3].empty()

        with log_container:
            st.subheader("Live Log")
            log_area = st.empty()

        # Clear previous results
        st.session_state.results = {"profiles": [], "ads": [], "total_ads": 0}
        st.session_state.logs = []

        add_log("Starting scraper...", "info")
        add_log(f"Keywords: {keywords}", "info")
        add_log(f"Country: {country}, Max ads: {max_ads}", "info")

        start_time = datetime.now()

        try:
            # Create scraper
            add_log("Launching browser...", "info")

            scraper = FacebookAdsScraper(
                headless=headless,
                scroll_delay=scroll_delay
            )

            scraper.start_browser()
            add_log("Browser started successfully", "success")

            all_ads = []
            total_keywords = len(keywords)

            for kw_idx, keyword in enumerate(keywords):
                add_log(f"--- Searching: '{keyword}' ({kw_idx+1}/{total_keywords}) ---", "info")

                # Update UI
                progress_pct = kw_idx / total_keywords
                progress_bar.progress(progress_pct, text=f"Keyword {kw_idx+1}/{total_keywords}")
                keyword_metric.metric("Current Keyword", keyword)

                # Build URL
                url = scraper.build_search_url(keyword, country)
                add_log(f"URL: {url}", "debug")

                # Navigate
                add_log("Loading page...", "info")
                scraper.page.goto(url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(3)

                # Handle consent
                if scraper.handle_consent_popup():
                    add_log("Dismissed consent popup", "info")

                # Wait for content
                add_log("Waiting for ads to load...", "info")
                time.sleep(2)

                # Get page content for debugging
                page_title = scraper.page.title()
                add_log(f"Page title: {page_title}", "debug")

                # Scroll and collect
                scroll_count = 0
                max_scrolls = max_ads + 50  # Be generous with scrolling
                no_new_content_count = 0
                prev_page_height = 0
                seen_handles = set()  # Track handles we've already found
                total_ig_links_found = 0  # Total IG links found (including dupes)

                while scroll_count < max_scrolls:
                    # Get current page height to detect if new content loaded
                    try:
                        current_height = scraper.page.evaluate("document.body.scrollHeight")
                    except:
                        current_height = 0

                    # Get all text on page
                    try:
                        page_text = scraper.page.inner_text('body')
                    except:
                        page_text = ""

                    # Find Instagram URLs in page text
                    instagram_urls = scraper.extract_instagram_urls(page_text)

                    # Check ALL links on page (Facebook wraps Instagram in l.facebook.com redirects)
                    all_links = scraper.page.query_selector_all('a[href]')
                    for link in all_links:
                        try:
                            href = link.get_attribute('href') or ''
                            if 'instagram' in href.lower():
                                instagram_urls.extend(scraper.extract_instagram_urls(href))
                        except:
                            pass

                    # Also get full page HTML and search there
                    try:
                        page_html = scraper.page.content()
                        instagram_urls.extend(scraper.extract_instagram_urls(page_html))
                    except:
                        pass

                    # Dedupe current batch
                    instagram_urls = list(set(instagram_urls))
                    total_ig_links_found = len(instagram_urls)

                    # Extract page names from Facebook page links
                    page_names_map = {}  # Map Instagram handles to page names
                    try:
                        # Get all Facebook page links (they contain the page name)
                        fb_page_links = scraper.page.query_selector_all('a[href*="facebook.com/"]')
                        current_page_name = None

                        for fb_link in fb_page_links:
                            try:
                                href = fb_link.get_attribute('href') or ''
                                text = fb_link.inner_text().strip()

                                # Skip navigation links
                                if '/ads/library' in href:
                                    continue

                                # Clean page name - take first line only
                                if text and '\n' in text:
                                    text = text.split('\n')[0].strip()

                                # Skip common non-page texts
                                skip_texts = ['Learn more', 'Download', 'Watch more', 'Play game',
                                             'Visit Instagram profile', 'See more', 'Learn More']
                                if text and text not in skip_texts and len(text) > 1 and not text.startswith('http'):
                                    current_page_name = text

                                # Check if this link goes to Instagram
                                if 'instagram.com' in href.lower():
                                    from urllib.parse import unquote
                                    decoded_href = unquote(href)
                                    ig_handles = scraper.extract_instagram_urls(decoded_href)
                                    for ig_url in ig_handles:
                                        handle = scraper.extract_handle_from_url(ig_url)
                                        if handle and current_page_name:
                                            page_names_map[handle.lower()] = current_page_name

                            except:
                                pass
                    except:
                        pass

                    # Add new profiles we haven't seen before
                    new_profiles_this_scroll = 0
                    for ig_url in instagram_urls:
                        handle = scraper.extract_handle_from_url(ig_url)
                        if handle and handle.lower() not in seen_handles:
                            seen_handles.add(handle.lower())
                            new_profiles_this_scroll += 1

                            # Get page name from map, or use handle as fallback
                            page_name = page_names_map.get(handle.lower(), "Unknown")

                            ad_data = {
                                'ad_id': f"ad_{len(all_ads)}",
                                'page_name': page_name,
                                'instagram_url': ig_url,
                                'instagram_handle': handle,
                                'keyword': keyword
                            }

                            all_ads.append(ad_data)
                            if page_name != "Unknown":
                                add_log(f"  + @{handle} (Page: {page_name})", "success")
                            else:
                                add_log(f"  + @{handle}", "success")
                            scraper._update_profiles_from_dict(ad_data)

                    # Update metrics
                    elapsed = datetime.now() - start_time
                    elapsed_str = f"{int(elapsed.total_seconds() // 60)}m {int(elapsed.total_seconds() % 60)}s"

                    ads_metric.metric("Profiles Found", len(all_ads))
                    profiles_metric.metric("Total IG Links", total_ig_links_found)
                    time_metric.metric("Time", elapsed_str)

                    # Update log display
                    log_text = "\n".join([f"[{l['time']}] {l['msg']}" for l in st.session_state.logs[-20:]])
                    log_area.code(log_text, language=None)

                    # Scroll down
                    scraper.page.evaluate("window.scrollBy(0, window.innerHeight * 2)")
                    scroll_count += 1
                    scraper.random_delay()

                    # Check if page height changed (new content loaded)
                    try:
                        new_height = scraper.page.evaluate("document.body.scrollHeight")
                    except:
                        new_height = current_height

                    if new_height == prev_page_height and new_profiles_this_scroll == 0:
                        no_new_content_count += 1
                        add_log(f"Scroll {scroll_count} - no new content (attempt {no_new_content_count}/15)", "debug")
                    else:
                        no_new_content_count = 0
                        add_log(f"Scroll {scroll_count} - height: {new_height}, new profiles: {new_profiles_this_scroll}", "debug")

                    prev_page_height = new_height

                    # Stop if page truly has no more content after 15 attempts
                    if no_new_content_count >= 15:
                        add_log(f"Page exhausted after {scroll_count} scrolls", "warning")
                        break

                    # Also check if we've reached a reasonable limit
                    if len(all_ads) >= max_ads:
                        add_log(f"Reached max_ads limit ({max_ads})", "info")
                        break

                add_log(f"Finished '{keyword}': {len(seen_handles)} unique profiles found in {scroll_count} scrolls", "info")

                # Delay between keywords
                if kw_idx < total_keywords - 1:
                    add_log("Waiting before next keyword...", "info")
                    time.sleep(5)

            # Done
            scraper.stop_browser()
            add_log("Browser closed", "info")

            # Build final results
            sorted_profiles = sorted(
                scraper.instagram_profiles.values(),
                key=lambda p: p.ad_count,
                reverse=True
            )

            st.session_state.results = {
                "profiles": sorted_profiles,
                "ads": all_ads,
                "total_ads": len(all_ads)
            }

            progress_bar.progress(1.0, text="Complete!")
            status_text.success(f"Done! Found {len(all_ads)} ads with Instagram links")
            add_log(f"=== COMPLETE: {len(all_ads)} ads, {len(sorted_profiles)} unique profiles ===", "success")

        except Exception as e:
            add_log(f"ERROR: {str(e)}", "error")
            st.error(f"Error: {str(e)}")
            import traceback
            add_log(traceback.format_exc(), "error")

        # Final log update
        log_text = "\n".join([f"[{l['time']}] {l['msg']}" for l in st.session_state.logs[-30:]])
        log_area.code(log_text, language=None)

# Show results
with results_container:
    st.divider()
    st.subheader("Results")

    profiles = st.session_state.results.get("profiles", [])

    if profiles:
        df_data = []
        for p in profiles:
            if hasattr(p, 'instagram_handle'):
                df_data.append({
                    "Instagram": f"@{p.instagram_handle}",
                    "URL": p.instagram_url,
                    "Ad Count": p.ad_count,
                    "Facebook Pages": ", ".join(p.page_names[:3]) if p.page_names else "Unknown"
                })
            else:
                df_data.append({
                    "Instagram": f"@{p.get('instagram_handle', '')}",
                    "URL": p.get('instagram_url', ''),
                    "Ad Count": p.get('ad_count', 0),
                    "Facebook Pages": ", ".join(p.get('page_names', [])[:3])
                })

        df = pd.DataFrame(df_data)
        st.dataframe(df, use_container_width=True, hide_index=True)

        # Export
        col1, col2, col3 = st.columns(3)

        with col1:
            md_content = generate_markdown(
                profiles=profiles,
                keywords=keywords if 'keywords' in dir() else [],
                country=country,
                total_ads=st.session_state.results.get("total_ads", 0)
            )
            st.download_button("Download Markdown", data=md_content,
                             file_name=f"FB_Ads_{datetime.now().strftime('%Y-%m-%d')}.md")

        with col2:
            csv_content = generate_csv(profiles=profiles)
            st.download_button("Download CSV", data=csv_content,
                             file_name=f"FB_Ads_{datetime.now().strftime('%Y-%m-%d')}.csv")

        with col3:
            if st.button("Save to Output Folder"):
                try:
                    filepath = generate_markdown(profiles=profiles, keywords=keywords,
                                                country=country,
                                                total_ads=st.session_state.results.get("total_ads", 0),
                                                output_dir=output_path)
                    st.success(f"Saved to {filepath}")
                except Exception as e:
                    st.error(f"Error: {e}")
    else:
        st.info("Results will appear here after scraping")

# Show previous logs
if st.session_state.logs and not start_btn:
    with st.expander("Previous Session Logs", expanded=False):
        log_text = "\n".join([f"[{l['time']}] {l['msg']}" for l in st.session_state.logs])
        st.code(log_text, language=None)
