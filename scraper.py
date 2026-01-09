"""
Facebook Ads Library Scraper - Core scraping logic
Handles browser automation, stealth, and data extraction
"""

import re
import random
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Callable
from playwright.sync_api import sync_playwright, Page, Browser, BrowserContext

# Mobile user agents for stealth
MOBILE_USER_AGENTS = [
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/23.0 Chrome/115.0.0.0 Mobile Safari/537.36",
]

# Instagram URL patterns
INSTAGRAM_PATTERNS = [
    r'https?://(?:www\.)?instagram\.com/([a-zA-Z0-9_.]+)/?',
    r'https?://(?:www\.)?instagr\.am/([a-zA-Z0-9_.]+)/?',
    r'instagram\.com/([a-zA-Z0-9_.]+)',
    # URL-encoded patterns (Facebook wraps links)
    r'instagram\.com%2F([a-zA-Z0-9_.]+)',
    r'instagram\.com%2F_u%2F([a-zA-Z0-9_.]+)',
]

# Handles to exclude (not real profiles)
EXCLUDED_HANDLES = {
    'p', 'reel', 'reels', 'stories', 'tv', 'explore',
    'accounts', 'about', 'legal', 'help', 'api', 'developer',
    'direct', 'nametag', 'session', 'emails', 'settings',
    '_u'  # Facebook's redirect marker
}


@dataclass
class AdData:
    """Single ad extracted from Facebook Ads Library"""
    ad_id: str
    page_name: str
    page_id: Optional[str] = None
    instagram_url: Optional[str] = None
    instagram_handle: Optional[str] = None
    ad_text: Optional[str] = None
    landing_url: Optional[str] = None
    keyword: str = ""
    scraped_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class InstagramProfile:
    """Aggregated data per Instagram profile"""
    instagram_handle: str
    instagram_url: str
    page_names: list = field(default_factory=list)
    ad_count: int = 0
    keywords_found: list = field(default_factory=list)


class FacebookAdsScraper:
    """Main scraper class for Facebook Ads Library"""

    def __init__(
        self,
        headless: bool = False,
        scroll_delay: tuple = (2, 5),
        on_progress: Optional[Callable] = None,
        on_checkpoint: Optional[Callable] = None
    ):
        self.headless = headless
        self.scroll_delay = scroll_delay
        self.on_progress = on_progress
        self.on_checkpoint = on_checkpoint

        self.playwright = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None

        self.is_running = False
        self.is_paused = False
        self.should_stop = False

        self.ads_scraped = 0
        self.instagram_profiles: dict[str, InstagramProfile] = {}

    def start_browser(self):
        """Initialize browser with stealth settings"""
        self.playwright = sync_playwright().start()

        self.browser = self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ]
        )

        user_agent = random.choice(MOBILE_USER_AGENTS)

        self.context = self.browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=3,
            user_agent=user_agent,
            locale="en-US",
            timezone_id="America/New_York",
        )

        # Inject stealth scripts
        self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {
                get: () => undefined
            });
            Object.defineProperty(navigator, 'plugins', {
                get: () => [1, 2, 3, 4, 5]
            });
            Object.defineProperty(navigator, 'languages', {
                get: () => ['en-US', 'en']
            });
        """)

        self.page = self.context.new_page()

    def stop_browser(self):
        """Clean up browser resources"""
        if self.page:
            self.page.close()
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    def random_delay(self, delay_range: tuple = None):
        """Add random delay for stealth"""
        if delay_range is None:
            delay_range = self.scroll_delay
        delay = random.uniform(delay_range[0], delay_range[1])
        time.sleep(delay)

    def build_search_url(self, keyword: str, country: str = "US") -> str:
        """Build Facebook Ads Library search URL"""
        from urllib.parse import quote
        base_url = "https://www.facebook.com/ads/library/"
        params = f"?active_status=active&ad_type=all&country={country}&media_type=video&q={quote(keyword)}"
        return base_url + params

    def handle_consent_popup(self):
        """Handle cookie consent popup if present"""
        try:
            # Look for common consent button patterns
            consent_selectors = [
                'button[data-cookiebanner="accept_button"]',
                'button[title="Accept All"]',
                'button:has-text("Accept All")',
                'button:has-text("Allow All")',
                'button:has-text("Accept")',
                '[aria-label="Accept All"]',
                '[aria-label="Allow all cookies"]',
            ]

            for selector in consent_selectors:
                try:
                    btn = self.page.locator(selector).first
                    if btn.is_visible(timeout=1000):
                        btn.click()
                        self.random_delay((1, 2))
                        return True
                except:
                    continue
        except:
            pass
        return False

    def extract_instagram_urls(self, text: str) -> list[str]:
        """Extract Instagram URLs from text, including URL-encoded Facebook redirects"""
        from urllib.parse import unquote

        urls = set()

        # First, URL-decode the text to handle Facebook's encoded links
        decoded_text = unquote(text)

        # Also check original text
        texts_to_check = [text, decoded_text]

        for check_text in texts_to_check:
            for pattern in INSTAGRAM_PATTERNS:
                matches = re.findall(pattern, check_text, re.IGNORECASE)
                for handle in matches:
                    # Clean up handle
                    handle = handle.strip('/')
                    if handle.lower() not in EXCLUDED_HANDLES and len(handle) > 1:
                        urls.add(f"https://instagram.com/{handle}")

        return list(urls)

    def extract_handle_from_url(self, url: str) -> Optional[str]:
        """Extract Instagram handle from URL"""
        match = re.search(r'instagram\.com/([a-zA-Z0-9_.]+)', url, re.IGNORECASE)
        if match:
            handle = match.group(1)
            if handle.lower() not in EXCLUDED_HANDLES:
                return handle
        return None

    def scrape_ads(
        self,
        keyword: str,
        country: str = "US",
        limit: int = 100000,
        checkpoint_every: int = 100
    ) -> list[AdData]:
        """
        Scrape ads for a single keyword

        Args:
            keyword: Search keyword
            country: Country code
            limit: Max ads to scrape
            checkpoint_every: Save checkpoint every N ads

        Returns:
            List of AdData objects
        """
        ads = []
        url = self.build_search_url(keyword, country)

        self.page.goto(url, wait_until="networkidle", timeout=30000)
        self.random_delay((2, 4))

        # Handle consent popup
        self.handle_consent_popup()

        # Wait for ads to load
        try:
            self.page.wait_for_selector('[class*="ad"]', timeout=10000)
        except:
            pass

        self.random_delay()

        no_new_ads_count = 0
        last_ad_count = 0
        scroll_count = 0
        max_scrolls = limit // 5 + 100  # Estimate scrolls needed

        while len(ads) < limit and not self.should_stop:
            # Check for pause
            while self.is_paused and not self.should_stop:
                time.sleep(0.5)

            if self.should_stop:
                break

            # Get all ad containers on page
            ad_elements = self.page.query_selector_all('[class*="xh8yej3"]')

            for ad_el in ad_elements[last_ad_count:]:
                if len(ads) >= limit or self.should_stop:
                    break

                try:
                    # Extract ad data
                    ad_data = self._extract_ad_data(ad_el, keyword)
                    if ad_data and ad_data.instagram_url:
                        ads.append(ad_data)
                        self._update_profiles(ad_data)

                        self.ads_scraped += 1

                        # Progress callback
                        if self.on_progress:
                            self.on_progress(
                                ads_scraped=self.ads_scraped,
                                profiles_found=len(self.instagram_profiles),
                                current_keyword=keyword
                            )

                        # Checkpoint callback
                        if self.on_checkpoint and self.ads_scraped % checkpoint_every == 0:
                            self.on_checkpoint(
                                ads=ads,
                                profiles=self.instagram_profiles,
                                keyword=keyword
                            )

                except Exception as e:
                    continue

            # Check if we got new ads
            current_count = len(ads)
            if current_count == last_ad_count:
                no_new_ads_count += 1
                if no_new_ads_count >= 5:
                    break  # No more ads loading
            else:
                no_new_ads_count = 0

            last_ad_count = current_count

            # Scroll down
            self.page.evaluate("window.scrollBy(0, window.innerHeight * 2)")
            self.random_delay()

            scroll_count += 1
            if scroll_count >= max_scrolls:
                break

            # Batch pause every 1000 ads
            if len(ads) > 0 and len(ads) % 1000 == 0:
                self.random_delay((30, 60))

        return ads

    def _extract_ad_data(self, ad_element, keyword: str) -> Optional[AdData]:
        """Extract data from a single ad element"""
        try:
            # Get all text content
            text_content = ad_element.inner_text()

            # Find Instagram URLs in text
            instagram_urls = self.extract_instagram_urls(text_content)

            if not instagram_urls:
                # Try to find in links
                links = ad_element.query_selector_all('a[href]')
                for link in links:
                    href = link.get_attribute('href') or ''
                    instagram_urls.extend(self.extract_instagram_urls(href))

            if not instagram_urls:
                return None

            # Get page name (usually first bold/header text)
            page_name = "Unknown"
            try:
                # Try different selectors for page name
                name_selectors = [
                    'span[class*="x1lliihq"]',
                    'strong',
                    'h4',
                    '[role="heading"]'
                ]
                for sel in name_selectors:
                    name_el = ad_element.query_selector(sel)
                    if name_el:
                        page_name = name_el.inner_text().strip()
                        if page_name:
                            break
            except:
                pass

            # Get first line of text as page name fallback
            if page_name == "Unknown":
                lines = text_content.strip().split('\n')
                if lines:
                    page_name = lines[0].strip()[:100]

            # Create ad data
            instagram_url = instagram_urls[0]
            instagram_handle = self.extract_handle_from_url(instagram_url)

            return AdData(
                ad_id=f"ad_{hash(text_content[:200])}",
                page_name=page_name,
                instagram_url=instagram_url,
                instagram_handle=instagram_handle,
                ad_text=text_content[:500] if text_content else None,
                keyword=keyword
            )

        except Exception as e:
            return None

    def _update_profiles(self, ad: AdData):
        """Update Instagram profiles aggregation"""
        if not ad.instagram_handle:
            return

        handle = ad.instagram_handle.lower()

        if handle not in self.instagram_profiles:
            self.instagram_profiles[handle] = InstagramProfile(
                instagram_handle=ad.instagram_handle,
                instagram_url=ad.instagram_url,
                page_names=[],
                ad_count=0,
                keywords_found=[]
            )

        profile = self.instagram_profiles[handle]
        profile.ad_count += 1

        if ad.page_name and ad.page_name not in profile.page_names:
            profile.page_names.append(ad.page_name)

        if ad.keyword and ad.keyword not in profile.keywords_found:
            profile.keywords_found.append(ad.keyword)

    def _update_profiles_from_dict(self, ad_dict: dict):
        """Update Instagram profiles from a dictionary (for app.py compatibility)"""
        handle = ad_dict.get('instagram_handle', '')
        if not handle:
            return

        handle_lower = handle.lower()

        if handle_lower not in self.instagram_profiles:
            self.instagram_profiles[handle_lower] = InstagramProfile(
                instagram_handle=handle,
                instagram_url=ad_dict.get('instagram_url', ''),
                page_names=[],
                ad_count=0,
                keywords_found=[]
            )

        profile = self.instagram_profiles[handle_lower]
        profile.ad_count += 1

        page_name = ad_dict.get('page_name', '')
        if page_name and page_name != 'Unknown' and page_name not in profile.page_names:
            profile.page_names.append(page_name)

        keyword = ad_dict.get('keyword', '')
        if keyword and keyword not in profile.keywords_found:
            profile.keywords_found.append(keyword)

    def run(
        self,
        keywords: list[str],
        country: str = "US",
        limit_per_keyword: int = 100000,
        checkpoint_every: int = 100
    ) -> dict:
        """
        Run scraper for multiple keywords

        Args:
            keywords: List of search keywords
            country: Country code
            limit_per_keyword: Max ads per keyword
            checkpoint_every: Save checkpoint every N ads

        Returns:
            Dict with results
        """
        self.is_running = True
        self.should_stop = False
        all_ads = []

        try:
            self.start_browser()

            for i, keyword in enumerate(keywords):
                if self.should_stop:
                    break

                # Progress update
                if self.on_progress:
                    self.on_progress(
                        ads_scraped=self.ads_scraped,
                        profiles_found=len(self.instagram_profiles),
                        current_keyword=keyword,
                        keyword_index=i,
                        total_keywords=len(keywords)
                    )

                # Scrape this keyword
                ads = self.scrape_ads(
                    keyword=keyword,
                    country=country,
                    limit=limit_per_keyword,
                    checkpoint_every=checkpoint_every
                )

                all_ads.extend(ads)

                # Delay between keywords
                if i < len(keywords) - 1 and not self.should_stop:
                    self.random_delay((10, 30))

        finally:
            self.stop_browser()
            self.is_running = False

        # Sort profiles by ad count
        sorted_profiles = sorted(
            self.instagram_profiles.values(),
            key=lambda p: p.ad_count,
            reverse=True
        )

        return {
            "ads": all_ads,
            "profiles": sorted_profiles,
            "total_ads": len(all_ads),
            "unique_profiles": len(sorted_profiles)
        }

    def pause(self):
        """Pause scraping"""
        self.is_paused = True

    def resume(self):
        """Resume scraping"""
        self.is_paused = False

    def stop(self):
        """Stop scraping"""
        self.should_stop = True
        self.is_paused = False
