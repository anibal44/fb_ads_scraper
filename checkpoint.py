"""
Checkpoint System - Save/Resume scraping progress
Saves every N ads to prevent data loss on crashes or stops
"""

import json
import os
from datetime import datetime
from dataclasses import asdict
from typing import Optional
from pathlib import Path


class CheckpointManager:
    """Manages checkpoint files for save/resume functionality"""

    def __init__(self, checkpoint_dir: str = "./data/checkpoints"):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.current_checkpoint_file: Optional[Path] = None

    def _get_checkpoint_filename(self, keyword: str) -> str:
        """Generate checkpoint filename"""
        safe_keyword = "".join(c if c.isalnum() else "_" for c in keyword)[:30]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"checkpoint_{safe_keyword}_{timestamp}.json"

    def start_new_checkpoint(self, keyword: str, country: str, target_limit: int) -> Path:
        """Create a new checkpoint file"""
        filename = self._get_checkpoint_filename(keyword)
        self.current_checkpoint_file = self.checkpoint_dir / filename

        checkpoint_data = {
            "keyword": keyword,
            "country": country,
            "started_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            "ads_scraped": 0,
            "target_limit": target_limit,
            "status": "in_progress",
            "instagram_profiles": [],
            "ads": []
        }

        self._write_checkpoint(checkpoint_data)
        return self.current_checkpoint_file

    def update_checkpoint(
        self,
        ads: list,
        profiles: dict,
        keyword: str
    ):
        """Update checkpoint with current progress"""
        if not self.current_checkpoint_file:
            return

        # Convert profiles dict to list
        profiles_list = []
        for handle, profile in profiles.items():
            profiles_list.append({
                "instagram_handle": profile.instagram_handle,
                "instagram_url": profile.instagram_url,
                "page_names": profile.page_names,
                "ad_count": profile.ad_count,
                "keywords_found": profile.keywords_found
            })

        # Convert ads to dicts (only last 1000 to save space)
        ads_list = []
        for ad in ads[-1000:]:
            if hasattr(ad, '__dict__'):
                ads_list.append(asdict(ad) if hasattr(ad, '__dataclass_fields__') else ad.__dict__)
            else:
                ads_list.append(ad)

        checkpoint_data = {
            "keyword": keyword,
            "last_updated": datetime.now().isoformat(),
            "ads_scraped": len(ads),
            "status": "in_progress",
            "instagram_profiles": profiles_list,
            "ads": ads_list
        }

        # Read existing and merge
        existing = self._read_checkpoint()
        if existing:
            existing.update(checkpoint_data)
            checkpoint_data = existing

        self._write_checkpoint(checkpoint_data)

    def complete_checkpoint(self):
        """Mark checkpoint as completed"""
        if not self.current_checkpoint_file:
            return

        existing = self._read_checkpoint()
        if existing:
            existing["status"] = "completed"
            existing["completed_at"] = datetime.now().isoformat()
            self._write_checkpoint(existing)

        # Move to completed folder
        completed_dir = self.checkpoint_dir / "completed"
        completed_dir.mkdir(exist_ok=True)

        new_path = completed_dir / self.current_checkpoint_file.name
        self.current_checkpoint_file.rename(new_path)
        self.current_checkpoint_file = None

    def _write_checkpoint(self, data: dict):
        """Write checkpoint data to file"""
        if self.current_checkpoint_file:
            with open(self.current_checkpoint_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

    def _read_checkpoint(self) -> Optional[dict]:
        """Read current checkpoint file"""
        if self.current_checkpoint_file and self.current_checkpoint_file.exists():
            with open(self.current_checkpoint_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

    def find_resumable_checkpoints(self) -> list[dict]:
        """Find all in-progress checkpoints that can be resumed"""
        resumable = []

        for file in self.checkpoint_dir.glob("checkpoint_*.json"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if data.get("status") == "in_progress":
                        data["checkpoint_file"] = str(file)
                        resumable.append(data)
            except:
                continue

        # Sort by last_updated (most recent first)
        resumable.sort(key=lambda x: x.get("last_updated", ""), reverse=True)
        return resumable

    def load_checkpoint(self, checkpoint_file: str) -> Optional[dict]:
        """Load a specific checkpoint file"""
        path = Path(checkpoint_file)
        if path.exists():
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.current_checkpoint_file = path
                return data
        return None

    def delete_checkpoint(self, checkpoint_file: str):
        """Delete a checkpoint file"""
        path = Path(checkpoint_file)
        if path.exists():
            path.unlink()


def create_checkpoint_callback(manager: CheckpointManager):
    """Create a callback function for the scraper"""
    def callback(ads: list, profiles: dict, keyword: str):
        manager.update_checkpoint(ads, profiles, keyword)
    return callback
