# ====================== naukri_scraper.py ======================

import time
import random
import logging
import requests
from typing import List, Dict
from datetime import datetime, timedelta
import re

# ---------- Logging ----------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("naukri_scraper")

# ---------- Scraper Class ----------
class NaukriScraper:
    def __init__(self):
        self.base_url = "https://www.naukri.com"
        self.api_url = f"{self.base_url}/jobapi/v2/search"
        self.session = self._create_session()

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({
            "User-Agent": random.choice([
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            ]),
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.naukri.com/",
            "Origin": "https://www.naukri.com",
        })
        return session

    def _location_to_id(self, location: str) -> str:
        mapping = {
            "bangalore": "4",
            "bengaluru": "4",
            "mumbai": "1",
            "delhi": "2",
            "pune": "3",
            "hyderabad": "5",
            "chennai": "6",
            "kolkata": "7",
            "gurugram": "2050",
            "gurgaon": "2050",
            "noida": "2051",
        }
        return mapping.get(location.lower(), location)
    
    def parse_naukri_date_string(self, date_text):
        """
        Parse Naukri date strings like:
        - "2d ago"
        - "2 days ago"
        - "Posted: 2 days ago"
        - "13 days ago"
        - "Today"
        - "1 hour ago"
        - "30 minutes ago"
        """
        if not date_text:
            return None
        
        date_text = date_text.lower().strip()
        
        # Remove "posted:" prefix if present
        date_text = re.sub(r'^posted:\s*', '', date_text)
        
        now = datetime.now()
        
        # Check for "Today"
        if 'today' in date_text:
            return now
        
        # Patterns for Naukri
        patterns = [
            (r'(\d+)\s*days?\s+ago', 'day'),
            (r'(\d+)d\s+ago', 'day'),
            (r'(\d+)\s+hours?\s+ago', 'hour'),
            (r'(\d+)h\s+ago', 'hour'),
            (r'(\d+)\s+minutes?\s+ago', 'minute'),
            (r'(\d+)m\s+ago', 'minute'),
        ]
        
        for pattern, unit in patterns:
            match = re.search(pattern, date_text)
            if match:
                value = int(match.group(1))
                if unit == 'day':
                    return now - timedelta(days=value)
                elif unit == 'hour':
                    return now - timedelta(hours=value)
                elif unit == 'minute':
                    return now - timedelta(minutes=value)
        
        return None

    def scrape(self, keyword: str, location: str, page: int, per_page: int = 20, hours_old: int = None) -> List[Dict]:
        jobs = []

        params = {
            "keyword": keyword,
            "pageNo": page,
            "noOfResults": per_page
        }

        # Setup time filter
        cutoff_time = None
        if hours_old and hours_old > 0:
            cutoff_time = datetime.now() - timedelta(hours=hours_old)
            print(f"Naukri: Filtering jobs within last {hours_old} hours (cutoff: {cutoff_time})")

        if location:
            params["location"] = self._location_to_id(location)

        try:
            res = self.session.get(self.api_url, params=params, timeout=20)
            if res.status_code != 200:
                print(f"Naukri API returned status {res.status_code}")
                return []

            data = res.json()
            listings = data.get("list", [])

            for item in listings:
                job_id = item.get("jobId")
                title = item.get("post", "").strip()
                company = item.get("companyName", "").strip()
                
                # Extract location from API response - try multiple fields
                city = item.get("city", "")
                area = item.get("area", "")
                location_display = item.get("location", "")
                
                # Build a proper location string
                if city and area:
                    final_location = f"{area}, {city}"
                elif city:
                    final_location = city
                elif area:
                    final_location = area
                elif location_display:
                    final_location = location_display
                else:
                    final_location = location  # Fallback to search location
                
                # Parse posted date
                posted_date = None
                date_text = None
                
                # Try to get date from API response
                if 'postedDate' in item:
                    try:
                        posted_date = datetime.strptime(item['postedDate'], "%Y-%m-%d")
                        date_text = item['postedDate']
                    except:
                        pass
                
                # Also check for 'date' field
                if not posted_date and 'date' in item:
                    try:
                        posted_date = datetime.strptime(item['date'], "%Y-%m-%d")
                        date_text = item['date']
                    except:
                        pass
                
                # If we have a date from API, use it for filtering
                if cutoff_time and posted_date:
                    # Compare dates (ignore time for date-only fields)
                    if posted_date.date() < cutoff_time.date():
                        continue
                
                # For filtering, if we don't have a proper date, assume it's recent enough
                # This prevents filtering out jobs without dates

                jobs.append({
                    "title": title,
                    "company": company,
                    "location": final_location,  # Use the properly formatted location
                    "job_url": f"https://www.naukri.com/job-listings-{job_id}" if job_id else "",
                    "date_posted": date_text
                })

        except Exception as e:
            logger.error(f"Scrape error: {e}")
            import traceback
            traceback.print_exc()

        print(f"Naukri: Found {len(jobs)} jobs (page {page})")
        return jobs



# ---------- PUBLIC FUNCTION ----------
def scrape_naukri_jobs(job_title, location, page, per_page=20, hours_old=None):
    scraper = NaukriScraper()
    return scraper.scrape(job_title, location, page, per_page, hours_old=hours_old)