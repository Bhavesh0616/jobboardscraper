import requests
import json
import pandas as pd
import time
import random
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse, urlunparse, unquote
from bs4 import BeautifulSoup
from bs4.element import Tag
import re
import math
from enum import Enum

# ===== ENUMS and MODELS =====

class JobType(Enum):
    FULL_TIME = "fulltime"
    PART_TIME = "parttime"
    CONTRACT = "contract"
    TEMPORARY = "temporary"
    INTERNSHIP = "internship"

class Country(Enum):
    WORLDWIDE = ("worldwide", "www")
    USA = ("usa,us,united states", "www:us")
    UK = ("uk,united kingdom", "uk:gb")
    CANADA = ("canada", "ca")
    AUSTRALIA = ("australia", "au")
    INDIA = ("india", "in")
    
    @classmethod
    def from_string(cls, country_str: str):
        country_str = country_str.strip().lower()
        for country in cls:
            country_names = country.value[0].split(",")
            if country_str in country_names:
                return country
        return cls.WORLDWIDE

class Location:
    def __init__(self, city=None, state=None, country=None):
        self.city = city
        self.state = state
        self.country = country
    
    def display_location(self) -> str:
        location_parts = []
        if self.city:
            location_parts.append(self.city)
        if self.state:
            location_parts.append(self.state)
        if self.country:
            location_parts.append(str(self.country))
        return ", ".join(location_parts)
    
    def __str__(self):
        return self.display_location()

class JobPost:
    def __init__(self, id=None, title=None, company_name=None, job_url=None, location=None, 
                 job_url_direct=None, description=None, company_url=None, job_type=None, 
                 date_posted=None, is_remote=None, company_logo=None, apply_type="unknown"):
        self.id = id
        self.title = title
        self.company_name = company_name
        self.job_url = job_url
        self.location = location
        self.job_url_direct = job_url_direct
        self.description = description
        self.company_url = company_url
        self.job_type = job_type
        self.date_posted = date_posted
        self.is_remote = is_remote
        self.company_logo = company_logo
        self.apply_type = apply_type

# ===== UTILITY FUNCTIONS =====

def extract_emails_from_text(text):
    if not text:
        return []
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    return re.findall(email_pattern, text, re.IGNORECASE)

def currency_parser(value):
    if not value:
        return 0
    # Remove currency symbols and commas
    clean_value = re.sub(r'[^\d.]', '', str(value))
    try:
        return float(clean_value)
    except:
        return 0

def get_enum_from_job_type(job_type_str):
    if not job_type_str:
        return None
    
    job_type_str = job_type_str.lower()
    for job_type in JobType:
        if job_type_str in job_type.value:
            return job_type
    return None
def parse_linkedin_date_string(date_text):
    """
    Parse LinkedIn date strings like:
    - "6 months ago"
    - "2 days ago"
    - "1 week ago"
    - "3 hours ago"
    - "2026-04-17"
    """
    if not date_text:
        return None
    
    date_text = date_text.lower().strip()
    
    # Check if it's an absolute date (YYYY-MM-DD)
    absolute_date_match = re.match(r'(\d{4})-(\d{2})-(\d{2})', date_text)
    if absolute_date_match:
        try:
            return datetime.strptime(date_text, "%Y-%m-%d")
        except:
            pass
    
    # Parse relative dates
    patterns = [
        (r'(\d+)\s+year[s]?\s+ago', 'year'),
        (r'(\d+)\s+month[s]?\s+ago', 'month'),
        (r'(\d+)\s+week[s]?\s+ago', 'week'),
        (r'(\d+)\s+day[s]?\s+ago', 'day'),
        (r'(\d+)\s+hour[s]?\s+ago', 'hour'),
        (r'(\d+)\s+minute[s]?\s+ago', 'minute'),
    ]
    
    for pattern, unit in patterns:
        match = re.search(pattern, date_text)
        if match:
            value = int(match.group(1))
            now = datetime.now()
            if unit == 'year':
                return now - timedelta(days=value * 365)
            elif unit == 'month':
                return now - timedelta(days=value * 30)
            elif unit == 'week':
                return now - timedelta(days=value * 7)
            elif unit == 'day':
                return now - timedelta(days=value)
            elif unit == 'hour':
                return now - timedelta(hours=value)
            elif unit == 'minute':
                return now - timedelta(minutes=value)
    
    return None

def is_job_remote(title, description, location):
    remote_keywords = ["remote", "work from home", "wfh", "hybrid", "virtual"]
    full_string = f'{title} {description} {location}'.lower()
    return any(keyword in full_string for keyword in remote_keywords)

def parse_job_type(soup):
    h3_tag = soup.find("h3", string=lambda text: text and "Employment type" in text)
    employment_type = None
    if h3_tag:
        employment_type_span = h3_tag.find_next_sibling("span")
        if employment_type_span:
            employment_type = employment_type_span.get_text(strip=True).lower()
            employment_type = employment_type.replace("-", "")
    return [get_enum_from_job_type(employment_type)] if employment_type else []

def parse_job_level(soup):
    h3_tag = soup.find("h3", string=lambda text: text and "Seniority level" in text)
    job_level = None
    if h3_tag:
        job_level_span = h3_tag.find_next_sibling("span")
        if job_level_span:
            job_level = job_level_span.get_text(strip=True)
    return job_level

def parse_company_industry(soup):
    h3_tag = soup.find("h3", string=lambda text: text and "Industries" in text)
    industry = None
    if h3_tag:
        industry_span = h3_tag.find_next_sibling("span")
        if industry_span:
            industry = industry_span.get_text(strip=True)
    return industry

def job_type_code(job_type_enum):
    if not job_type_enum:
        return ""
    return {
        JobType.FULL_TIME: "F",
        JobType.PART_TIME: "P",
        JobType.INTERNSHIP: "I",
        JobType.CONTRACT: "C",
        JobType.TEMPORARY: "T",
    }.get(job_type_enum, "")

# ===== LINKEDIN SCRAPER =====

class LinkedInScraper:
    def __init__(self, proxies=None, user_agent=None):
        self.base_url = "https://www.linkedin.com"
        self.delay = 3
        self.band_delay = 4
        self.jobs_per_page = 25
        
        # Setup session
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Cache-Control": "max-age=0",
        })
        
        self.job_url_direct_regex = re.compile(r'(?<=\?url=)[^"]+')
        self.country = "worldwide"
    
    def scrape_jobs(self, keywords, location, results_wanted=100, is_remote=False, job_type=None, hours_old=None, apply_filter="all"):
        """Main method to scrape jobs from LinkedIn"""
        job_list = []
        seen_ids = set()
        start = 0
        request_count = 0
        
        # Convert hours to seconds if provided
        seconds_old = hours_old * 3600 if hours_old else None

        # Calculate cutoff time for filtering
        cutoff_time = None
        if hours_old and hours_old > 0:
            cutoff_time = datetime.now() - timedelta(hours=hours_old)
            print(f"Filtering jobs posted within last {hours_old} hours (since {cutoff_time.strftime('%Y-%m-%d %H:%M')})")
        
        max_pages = 5
        pages_checked = 0

        while len(job_list) < results_wanted and start < 1000:
            pages_checked += 1

            if pages_checked > max_pages:
                print("Reached max page limit.")
                break
            request_count += 1
            print(f"Searching page: {request_count}")
            
            # Build parameters
            params = {
                "keywords": keywords,
                "location": location,
                "distance": None,  # You can adjust this
                "f_WT": 2 if is_remote else None,
                "f_JT": job_type_code(job_type) if job_type else None,
                "pageNum": 0,
                "start": start,
            }
            
            if seconds_old is not None:
                params["f_TPR"] = f"r{seconds_old}"
            
            # Remove None values
            params = {k: v for k, v in params.items() if v is not None}
            
            try:
                response = self.session.get(
                    f"{self.base_url}/jobs-guest/jobs/api/seeMoreJobPostings/search?",
                    params=params,
                    timeout=10,
                )
                
                if response.status_code != 200:
                    print(f"Error: Received status code {response.status_code}")
                    break
                    
            except Exception as e:
                print(f"Request error: {e}")
                break
            
            # Parse the response
            soup = BeautifulSoup(response.text, "html.parser")
            # Try both old and new LinkedIn selectors
            job_cards = soup.find_all("div", class_="job-card-container")
            if not job_cards:
                # Try both LinkedIn card selectors
                job_cards = soup.find_all("div", class_="job-card-container")
                if not job_cards:
                    job_cards = soup.find_all("div", class_="base-search-card")
            if not job_cards:
                print("No jobs found.")
                break

            matched_this_page = 0
                        
            if len(job_cards) == 0:
                print("No more job cards found")
                break
            
            # Process each job card
            for job_card in job_cards:
                href_tag = job_card.find("a", class_="base-card__full-link")
                if href_tag and "href" in href_tag.attrs:
                    href = href_tag.attrs["href"].split("?")[0]
                    job_id = href.split("-")[-1] if "-" in href else href.split("/")[-1]
                    
                    if job_id in seen_ids:
                        continue
                    seen_ids.add(job_id)
                    
                    try:
                        job_post = self._process_job(job_card, job_id, fetch_description=False)

                        if job_post:

                            # strict time filter
                            if cutoff_time:
                                if not job_post.date_posted:
                                    pass
                                elif job_post.date_posted < cutoff_time:
                                    continue

                            # apply type filter
                           
                            if apply_filter == "easy_apply" and job_post.apply_type not in ["easy_apply", "unknown"]:
                                continue

                            if apply_filter == "direct_apply" and job_post.apply_type not in ["direct_apply", "unknown"]:
                                continue

                            job_list.append(job_post)
                            matched_this_page += 1
                            print(f"Found job: {job_post.title} at {job_post.company_name}")
                        
                        if len(job_list) >= results_wanted:
                            break
                            
                    except Exception as e:
                        print(f"Error processing job: {e}")
                        continue
            
            # stop if no matching jobs found in 3 pages
            if matched_this_page == 0:
                print("No matches on this page, trying next page...")

            time.sleep(random.uniform(self.delay, self.delay + self.band_delay))
            start += len(job_cards)
        
        return job_list[:results_wanted]
    
    def _process_job(self, job_card: Tag, job_id: str, fetch_description: bool = True):
        """Process a single LinkedIn job card - UPDATED for current LinkedIn HTML structure"""
        
        # ---------------- TITLE (Updated selector) ----------------
        # Try multiple selectors for title
        title_tag = job_card.find("span", class_="sr-only")
        if not title_tag:
            title_tag = job_card.find("a", class_="job-card-container__link")
        if not title_tag:
            title_tag = job_card.find("h3")
        if not title_tag:
            # Try alternative selector
            title_tag = job_card.find("a", class_="job-card-container__link")
        title = title_tag.get_text(strip=True) if title_tag else "N/A"
        
        # ---------------- COMPANY (Updated selector) ----------------
        company_tag = job_card.find("h4", class_="base-search-card__subtitle")
        if not company_tag:
            company_tag = job_card.find("a", class_="job-card-container__company-name")
        company_a_tag = company_tag.find("a") if company_tag else None
        company = company_a_tag.get_text(strip=True) if company_a_tag else "N/A"
        
        # ---------------- COMPANY URL ----------------
        company_url = ""
        if company_a_tag and company_a_tag.has_attr("href"):
            company_url = urlunparse(
                urlparse(company_a_tag.get("href"))._replace(query="")
            )
        
        # ---------------- LOCATION ----------------
        metadata_card = job_card.find("div", class_="base-search-card__metadata")
        if not metadata_card:
            metadata_card = job_card.find("div", class_="job-card-container__metadata")
        location = self._get_location(metadata_card)
        
        # ---------------- DATE POSTED (Using your console method) ----------------
        date_posted = None
        
        # Method 1: Search entire card for time pattern (like your console command)
        card_full_text = job_card.get_text(" ", strip=True)
        
        # Look for patterns like "15 hours ago", "2 days ago", etc.
        time_patterns = [
            (r'(\d+)\s+minute[s]?\s+ago', 'minute'),
            (r'(\d+)\s+hour[s]?\s+ago', 'hour'),
            (r'(\d+)\s+day[s]?\s+ago', 'day'),
            (r'(\d+)\s+week[s]?\s+ago', 'week'),
            (r'(\d+)\s+month[s]?\s+ago', 'month'),
        ]
        
        for pattern, unit in time_patterns:
            match = re.search(pattern, card_full_text, re.IGNORECASE)
            if match:
                value = int(match.group(1))
                now = datetime.now()
                if unit == 'minute':
                    date_posted = now - timedelta(minutes=value)
                elif unit == 'hour':
                    date_posted = now - timedelta(hours=value)
                elif unit == 'day':
                    date_posted = now - timedelta(days=value)
                elif unit == 'week':
                    date_posted = now - timedelta(weeks=value)
                elif unit == 'month':
                    date_posted = now - timedelta(days=value * 30)
                break
        
        # Method 2: Try metadata time tag if pattern didn't work
        if not date_posted and metadata_card:
            datetime_tag = metadata_card.find("time")
            if datetime_tag:
                if datetime_tag.has_attr("datetime"):
                    try:
                        date_posted = datetime.strptime(
                            datetime_tag["datetime"], "%Y-%m-%d"
                        )
                    except:
                        pass
        
        # ---------------- APPLY TYPE (Using your console method) ----------------
        apply_type = "unknown"
        card_text_lower = card_full_text.lower()
        
        # Check for Easy Apply in card text
        apply_label = job_card.select_one(".job-search-card__easy-apply-label")
        if apply_label:
            apply_type = "easy_apply"
        
        # ---------------- FETCH DETAILS ----------------
        job_details = {}
        description = None
        
        if fetch_description:
            job_details = self._get_job_details(job_id)
            description = job_details.get("description")
            
            # Check detail page for direct apply signals (your console method #5)
            if description:
                detail_text_lower = description.lower()
                
                # Direct apply signals from your console command
                if ("responses managed off linkedin" in detail_text_lower or
                    "apply on company website" in detail_text_lower or
                    job_details.get("job_url_direct")):
                    apply_type = "direct_apply"
                
                # If detail page says Easy Apply, override
                if "easy apply" in detail_text_lower:
                    apply_type = "easy_apply"
        
        # ---------------- REMOTE ----------------
        is_remote = is_job_remote(title, description or "", str(location))
        
        # ---------------- RETURN OBJECT ----------------
        return JobPost(
            id=f"li-{job_id}",
            title=title,
            company_name=company,
            company_url=company_url,
            location=location,
            is_remote=is_remote,
            date_posted=date_posted,
            job_url=f"{self.base_url}/jobs/view/{job_id}",
            job_url_direct=job_details.get("job_url_direct"),
            description=description,
            company_logo=job_details.get("company_logo"),
            apply_type=apply_type,
        )
    
    def _get_job_details(self, job_id: str) -> dict:
        """Get detailed job information from the job page"""
        try:
            response = self.session.get(f"{self.base_url}/jobs/view/{job_id}", timeout=5)
            if response.status_code != 200:
                return {}
                
            if "linkedin.com/signup" in response.url:
                return {}
                
        except Exception as e:
            print(f"Error fetching job details: {e}")
            return {}
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Extract description
        description = None
        div_content = soup.find("div", class_=lambda x: x and "show-more-less-html__markup" in x)
        if div_content is not None:
            description = div_content.get_text(strip=True)
        
        # Extract company logo
        company_logo = None
        logo_image = soup.find("img", {"class": "artdeco-entity-image"})
        if logo_image:
            company_logo = logo_image.get("data-delayed-url") or logo_image.get("src")
        
        # Extract direct apply URL
        job_url_direct = None
        job_url_direct_content = soup.find("code", id="applyUrl")
        if job_url_direct_content:
            job_url_direct_match = self.job_url_direct_regex.search(
                job_url_direct_content.decode_contents().strip()
            )
            if job_url_direct_match:
                job_url_direct = unquote(job_url_direct_match.group())
        
        return {
            "description": description,
            "company_logo": company_logo,
            "job_url_direct": job_url_direct,
            "job_level": parse_job_level(soup),
            "company_industry": parse_company_industry(soup),
            "job_type": parse_job_type(soup),
        }
    
    def _get_location(self, metadata_card: Optional[Tag]) -> Location:
        """Extract location from metadata card"""
        location = Location(country=Country.from_string(self.country))
        
        if metadata_card is not None:
            location_tag = metadata_card.find("span", class_="job-search-card__location")
            location_string = location_tag.text.strip() if location_tag else "N/A"
            parts = location_string.split(", ")
            
            if len(parts) == 2:
                city, state = parts
                location = Location(city=city, state=state, country=self.country)
            elif len(parts) == 3:
                city, state, country = parts
                location = Location(city=city, state=state, country=country)
            elif len(parts) == 1:
                location = Location(city=location_string, country=self.country)
        
        return location

# ===== MAIN EXECUTION =====

def save_to_csv(jobs, filename="linkedin_jobs.csv"):
    """Save jobs to CSV file"""
    data = []
    for job in jobs:
        data.append({
            "Title": job.title,
            "Company": job.company_name,
            "Location": str(job.location),
            "URL": job.job_url,
            "Direct URL": job.job_url_direct or "",
            "Remote": "Yes" if job.is_remote else "No",
            "Date Posted": job.date_posted.strftime("%Y-%m-%d") if job.date_posted else "",
            "Company URL": job.company_url or ""
        })
    
    df = pd.DataFrame(data)
    df.to_csv(filename, index=False, encoding='utf-8')
    print(f"\n✅ Saved {len(jobs)} jobs to {filename}")
    return df

def create_json_config(keywords, location, max_jobs, filename="search_config.json"):
    """Create JSON configuration file"""
    config = {
        "keywords": keywords,
        "location": location,
        "max_jobs": max_jobs,
        "is_remote": False,
        "hours_old": None,
        "job_type": None
    }
    
    with open(filename, 'w') as f:
        json.dump(config, f, indent=2)
    
    print(f"✅ Created configuration file: {filename}")
    return config

def main():
    # Configuration
    KEYWORDS = "python developer"
    LOCATION = "united states"
    MAX_JOBS = 100
    
    # Create JSON configuration file
    create_json_config(KEYWORDS, LOCATION, MAX_JOBS)
    
    print("=" * 50)
    print("LINKEDIN JOB SCRAPER")
    print("=" * 50)
    print(f"Searching for: {KEYWORDS}")
    print(f"Location: {LOCATION}")
    print(f"Target jobs: {MAX_JOBS}")
    print("=" * 50)
    
    # Initialize scraper
    scraper = LinkedInScraper()
    
    # Scrape jobs
    print("\n🚀 Starting job search...")
    jobs = scraper.scrape_jobs(
        keywords=KEYWORDS,
        location=LOCATION,
        results_wanted=MAX_JOBS,
        is_remote=False,
        job_type=None,
        hours_old=None
    )
    
    # Save results
    if jobs:
        df = save_to_csv(jobs, "linkedin_jobs.csv")
        
        # Display summary
        print("\n📊 JOB SEARCH SUMMARY:")
        print(f"Total jobs found: {len(jobs)}")
        
        # Show sample of jobs
        print("\n📋 SAMPLE JOBS:")
        for i, job in enumerate(jobs[:5], 1):
            print(f"{i}. {job.title}")
            print(f"   Company: {job.company_name}")
            print(f"   Location: {job.location}")
            print(f"   URL: {job.job_url}")
            print()
        
        # Show remote jobs count
        remote_count = sum(1 for job in jobs if job.is_remote)
        print(f"🌐 Remote jobs: {remote_count} out of {len(jobs)}")
        
    else:
        print("❌ No jobs found. Please check your search parameters or try again later.")

if __name__ == "__main__":
    main()