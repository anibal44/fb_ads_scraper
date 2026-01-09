"""
Output Generation - Markdown and CSV export
Creates Obsidian-compatible markdown files
"""

import os
from datetime import datetime
from pathlib import Path
from typing import Optional
import csv


def generate_markdown(
    profiles: list,
    keywords: list[str],
    country: str = "US",
    total_ads: int = 0,
    output_dir: Optional[str] = None
) -> str:
    """
    Generate Obsidian-compatible markdown report

    Args:
        profiles: List of InstagramProfile objects or dicts
        keywords: List of keywords searched
        country: Country code
        total_ads: Total ads analyzed
        output_dir: Optional directory to save file

    Returns:
        Markdown content as string
    """
    date = datetime.now().strftime("%Y-%m-%d")
    keywords_str = ", ".join(f'"{k}"' for k in keywords[:5])
    if len(keywords) > 5:
        keywords_str += f" (+{len(keywords) - 5} more)"

    # Build markdown
    md = f"""# Facebook Ads Library - Instagram Profiles
## Search: {keywords_str}

**Date:** {date}
**Country:** {country}
**Ads Analyzed:** {total_ads:,}
**Unique Profiles:** {len(profiles):,}

---

## Results

| # | Instagram | Ad Count | Facebook Page(s) |
|---|-----------|----------|------------------|
"""

    for i, profile in enumerate(profiles, 1):
        # Handle both dict and object
        if isinstance(profile, dict):
            handle = profile.get("instagram_handle", "")
            url = profile.get("instagram_url", f"https://instagram.com/{handle}")
            ad_count = profile.get("ad_count", 0)
            pages = profile.get("page_names", [])
        else:
            handle = profile.instagram_handle
            url = profile.instagram_url
            ad_count = profile.ad_count
            pages = profile.page_names

        # Format page names (limit to 3)
        if isinstance(pages, list):
            pages_str = ", ".join(pages[:3])
            if len(pages) > 3:
                pages_str += f" (+{len(pages) - 3})"
        else:
            pages_str = str(pages)

        md += f"| {i} | [@{handle}]({url}) | {ad_count} | {pages_str} |\n"

    # Add tags
    keyword_tags = " ".join(f"#{k.replace(' ', '-')}" for k in keywords[:5])
    md += f"""
---

#facebook-ads #scraper {keyword_tags}
"""

    # Save to file if output_dir provided
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Create filename
        safe_keyword = "".join(c if c.isalnum() else "_" for c in keywords[0])[:20] if keywords else "export"
        filename = f"FB_Ads_{safe_keyword}_{date}.md"
        filepath = output_path / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(md)

        return str(filepath)

    return md


def generate_csv(
    profiles: list,
    output_dir: Optional[str] = None
) -> str:
    """
    Generate CSV export of profiles

    Args:
        profiles: List of InstagramProfile objects or dicts
        output_dir: Optional directory to save file

    Returns:
        CSV content as string or filepath if saved
    """
    import io

    output = io.StringIO()
    writer = csv.writer(output)

    # Header
    writer.writerow([
        "Instagram Handle",
        "Instagram URL",
        "Ad Count",
        "Facebook Pages",
        "Keywords Found"
    ])

    for profile in profiles:
        if isinstance(profile, dict):
            handle = profile.get("instagram_handle", "")
            url = profile.get("instagram_url", "")
            ad_count = profile.get("ad_count", 0)
            pages = profile.get("page_names", [])
            keywords = profile.get("keywords_found", [])
        else:
            handle = profile.instagram_handle
            url = profile.instagram_url
            ad_count = profile.ad_count
            pages = profile.page_names
            keywords = profile.keywords_found

        pages_str = "; ".join(pages) if isinstance(pages, list) else str(pages)
        keywords_str = "; ".join(keywords) if isinstance(keywords, list) else str(keywords)

        writer.writerow([
            handle,
            url,
            ad_count,
            pages_str,
            keywords_str
        ])

    csv_content = output.getvalue()

    # Save to file if output_dir provided
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        date = datetime.now().strftime("%Y-%m-%d")
        filename = f"FB_Ads_export_{date}.csv"
        filepath = output_path / filename

        with open(filepath, 'w', encoding='utf-8', newline='') as f:
            f.write(csv_content)

        return str(filepath)

    return csv_content


def generate_json_export(
    profiles: list,
    ads: list,
    keywords: list[str],
    country: str,
    output_dir: Optional[str] = None
) -> str:
    """
    Generate full JSON export with all data

    Args:
        profiles: List of profiles
        ads: List of ads
        keywords: Keywords searched
        country: Country code
        output_dir: Optional directory to save file

    Returns:
        JSON content or filepath
    """
    import json
    from dataclasses import asdict

    data = {
        "export_date": datetime.now().isoformat(),
        "keywords": keywords,
        "country": country,
        "total_ads": len(ads),
        "unique_profiles": len(profiles),
        "profiles": [],
        "sample_ads": []
    }

    # Convert profiles
    for profile in profiles:
        if isinstance(profile, dict):
            data["profiles"].append(profile)
        elif hasattr(profile, '__dataclass_fields__'):
            data["profiles"].append(asdict(profile))
        else:
            data["profiles"].append(profile.__dict__)

    # Add sample ads (first 100)
    for ad in ads[:100]:
        if isinstance(ad, dict):
            data["sample_ads"].append(ad)
        elif hasattr(ad, '__dataclass_fields__'):
            data["sample_ads"].append(asdict(ad))
        else:
            data["sample_ads"].append(ad.__dict__)

    json_content = json.dumps(data, indent=2, ensure_ascii=False)

    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        date = datetime.now().strftime("%Y-%m-%d_%H%M")
        filename = f"FB_Ads_full_export_{date}.json"
        filepath = output_path / filename

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(json_content)

        return str(filepath)

    return json_content
