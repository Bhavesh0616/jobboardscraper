# ====================== shine.py ======================
"""
Shine.com scraper with time filtering and improved location extraction
"""

import json
import time
import traceback
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import os
import re
from urllib.parse import urljoin, quote

class ShineScraper:
    def __init__(self):
        self.base_url = "https://www.shine.com"
        self.search_url = "https://www.shine.com/job-search/"
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        self.session.headers.update(self.headers)
    
    def parse_posted_date(self, date_text):
        """
        Parse Shine date strings like:
        - "Today"
        - "1 hour ago"
        - "2 hours ago"
        - "1 day ago"
        - "2 days ago"
        - "posted 2 days ago"
        - "3 days ago"
        - "1 week ago"
        - "2 weeks ago"
        - "1 month ago"
        - "2 months ago"
        """
        if not date_text:
            return None
        
        date_text = date_text.lower().strip()
        
        # Remove "posted" prefix if present
        date_text = re.sub(r'^posted\s*', '', date_text)
        
        now = datetime.now()
        
        # Check for "Today"
        if 'today' in date_text:
            return now
        
        # Handle weeks
        week_match = re.search(r'(\d+)\s+week[s]?\s+ago', date_text)
        if week_match:
            value = int(week_match.group(1))
            return now - timedelta(days=value * 7)
        
        # Handle months (approximate as 30 days)
        month_match = re.search(r'(\d+)\s+month[s]?\s+ago', date_text)
        if month_match:
            value = int(month_match.group(1))
            return now - timedelta(days=value * 30)
        
        # Patterns for Shine
        patterns = [
            (r'(\d+)\s+days?\s+ago', 'day'),
            (r'(\d+)\s+day\s+ago', 'day'),
            (r'(\d+)\s+hours?\s+ago', 'hour'),
            (r'(\d+)\s+hour\s+ago', 'hour'),
            (r'(\d+)\s+minutes?\s+ago', 'minute'),
            (r'(\d+)\s+minute\s+ago', 'minute'),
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
    
    def is_within_time_filter(self, posted_date_str, hours_old):
        """Check if job posting is within the time filter"""
        if not hours_old or hours_old <= 0:
            return True
        
        posted_datetime = self.parse_posted_date(posted_date_str)
        if not posted_datetime:
            # If we can't parse the date, log and exclude (don't include unknown dates)
            print(f"  ⏰ Could not parse date: '{posted_date_str}' - excluding")
            return False
        
        cutoff_time = datetime.now() - timedelta(hours=hours_old)
        is_recent = posted_datetime >= cutoff_time
        
        if not is_recent:
            print(f"  ⏰ Filtered out: '{posted_date_str}' (older than {hours_old} hours)")
        else:
            print(f"  ✅ Kept: '{posted_date_str}' (within {hours_old} hours)")
        
        return is_recent
    
    def get_soup(self, url):
        """Get BeautifulSoup object from URL"""
        try:
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def extract_job_details(self, job_card, hours_old=None):
        """Extract job details from a job card with time filtering"""
        job = {}
        
        try:
            # Get all text for pattern matching
            card_text = job_card.get_text(separator=' ', strip=True)
            
            # Extract posted date - look for date patterns anywhere in the card
            posted_date_str = ""
            
            # Common date patterns on Shine
            date_patterns = [
                r'posted\s+(\d+\s+days?\s+ago)',
                r'posted\s+(\d+\s+day\s+ago)',
                r'posted\s+(\d+\s+hours?\s+ago)',
                r'posted\s+(\d+\s+hour\s+ago)',
                r'posted\s+(\d+\s+weeks?\s+ago)',
                r'posted\s+(\d+\s+week\s+ago)',
                r'posted\s+(\d+\s+months?\s+ago)',
                r'posted\s+(\d+\s+month\s+ago)',
                r'(\d+\s+days?\s+ago)',
                r'(\d+\s+day\s+ago)',
                r'(\d+\s+hours?\s+ago)',
                r'(\d+\s+hour\s+ago)',
                r'(\d+\s+weeks?\s+ago)',
                r'(\d+\s+week\s+ago)',
                r'(\d+\s+months?\s+ago)',
                r'(\d+\s+month\s+ago)',
                r'(Today)',
            ]
            
            for pattern in date_patterns:
                match = re.search(pattern, card_text, re.IGNORECASE)
                if match:
                    posted_date_str = match.group(1) if match.group(1) else match.group(0)
                    break
            
            # If no date found, check for "posted X days ago" format specifically
            if not posted_date_str:
                posted_match = re.search(r'posted\s+(\d+)\s+days?\s+ago', card_text, re.IGNORECASE)
                if posted_match:
                    posted_date_str = f"{posted_match.group(1)} days ago"
            
            # Apply time filter
            if hours_old and hours_old > 0:
                if not self.is_within_time_filter(posted_date_str, hours_old):
                    return None
            
            # Find the job link - look for anchor with href containing /jobs/
            job_url = ""
            title = ""
            
            # Try to find the job link
            job_link = None
            for link in job_card.find_all('a', href=True):
                href = link.get('href', '')
                if '/jobs/' in href:
                    job_link = link
                    break
            
            if job_link:
                job_url = urljoin(self.base_url, job_link.get('href', ''))
                title = job_link.text.strip()
            
            # If no title found, try other methods
            if not title:
                # Look for h2, h3 with job title
                title_elem = (job_card.find('h2') or job_card.find('h3') or 
                             job_card.find('h4') or job_card.find('a', class_='jobTitle'))
                if title_elem:
                    title = title_elem.text.strip()
            
            # Fallback to regex on text
            if not title:
                title_match = re.search(r'([A-Z][A-Za-z0-9\s\-/]{5,80})', card_text)
                if title_match:
                    title = title_match.group(1).strip()
            
            if not title or len(title) < 3:
                return None
            
            job['title'] = title
            job['job_url'] = job_url if job_url else ''
            
            # Company name extraction
            company = ""
            company_elem = (job_card.find('p', class_='companyName') or
                          job_card.find('span', class_='compName') or
                          job_card.find('p', class_='company') or
                          job_card.find('span', class_='employer') or
                          job_card.find('div', class_='company-details'))
            
            if company_elem:
                company = company_elem.text.strip()
            else:
                # Try to find company in text
                company_patterns = [
                    r'([A-Z][A-Za-z0-9&.\-\s]{2,60}(?:Ltd|Limited|Pvt|Technologies|Solutions|Services|Company|Corp|Inc))',
                    r'(?:at|with|@)\s+([A-Z][A-Za-z0-9&.\-\s]{3,50})',
                ]
                for pattern in company_patterns:
                    match = re.search(pattern, card_text, re.IGNORECASE)
                    if match:
                        company = match.group(1).strip()
                        break
            
            job['company'] = company if company else 'Not specified'
            
            # Location extraction
            location_text = ""
            location_elem = (job_card.find('span', class_='location') or
                           job_card.find('p', class_='job-location') or
                           job_card.find('span', class_='loc') or
                           job_card.find('span', class_='place') or
                           job_card.find('div', class_='job-location'))
            
            if location_elem:
                location_text = location_elem.text.strip()
            else:
                # Extract location from text
                location_match = re.search(r'(Bangalore|Bengaluru|Mumbai|Delhi|Pune|Hyderabad|Chennai|Kolkata|Noida|Gurgaon)', card_text, re.IGNORECASE)
                if location_match:
                    location_text = location_match.group(1).title()
            
            # Clean up location - if multiple locations, take first
            if location_text:
                if ',' in location_text:
                    location_text = location_text.split(',')[0].strip()
                job['location'] = location_text
            else:
                job['location'] = 'Bangalore'  # Default
            
            # Experience
            exp_match = re.search(r'(\d+\s*[-–]\s*\d+\s*years?|\d+\+?\s*years?)', card_text, re.IGNORECASE)
            job['experience'] = exp_match.group(0) if exp_match else 'Not specified'
            
            # Salary
            salary_match = re.search(r'([₹|Rs]\.?\s*\d+\s*[-–]\s*\d+\s*(?:LPA|Lakhs|PA))', card_text, re.IGNORECASE)
            job['salary'] = salary_match.group(0) if salary_match else 'Not disclosed'
            
            # Posted date
            job['posted_date'] = posted_date_str if posted_date_str else 'Unknown'
            
            # Skills
            skills = []
            skill_elem = job_card.find('div', class_='skill')
            if skill_elem:
                skill_spans = skill_elem.find_all('span')
                skills = [s.text.strip() for s in skill_spans if s.text.strip()]
            job['skills'] = ', '.join(skills[:5]) if skills else ''
            
            # Add metadata
            job['source'] = 'shine'
            job['scraped_date'] = datetime.now().isoformat()
            
            # Clean up text
            for key in job:
                if isinstance(job[key], str):
                    job[key] = ' '.join(job[key].split())
            
            return job
            
        except Exception as e:
            print(f"Error extracting job details: {e}")
            return None
    
    def scrape(self, keyword='python developer', location='bangalore', max_pages=5, max_jobs=50, hours_old=None):
        """Main scrape function for Shine.com with time filtering"""
        all_jobs = []
        seen_urls = set()
        
        # Format keyword for URL
        keyword_formatted = keyword.lower().replace(' ', '-')
        location_formatted = location.lower().replace(' ', '-')
        
        print(f"\n🔍 Shine: Searching for '{keyword}' in '{location}'")
        if hours_old and hours_old > 0:
            print(f"⏰ Shine: Filtering jobs within last {hours_old} hours")
        
        for page in range(1, max_pages + 1):
            if len(all_jobs) >= max_jobs:
                print(f"Shine: Reached target of {max_jobs} jobs")
                break
                
            print(f"\n--- Shine: Scraping page {page} ---")
            
            # Build URL based on page
            if page == 1:
                url = f"{self.search_url}{keyword_formatted}-jobs-in-{location_formatted}"
            else:
                url = f"{self.search_url}{keyword_formatted}-jobs-in-{location_formatted}-{page}"
            
            print(f"URL: {url}")
            soup = self.get_soup(url)
            
            if not soup:
                print(f"Failed to get page {page}")
                break
            
            # Find job cards - look for job listing containers
            job_cards = []
            
            # Try different selectors based on the actual Shine HTML
            selectors = [
                'div[id*="job-"]',
                'div[class*="jobCard"]',
                'div[class*="job-card"]',
                'div[class*="jobRow"]',
                'div[class*="job-list"]',
                'li[class*="job"]',
                'div.job-container',
                'div[data-job-id]',
            ]
            
            for selector in selectors:
                job_cards = soup.select(selector)
                if job_cards:
                    print(f"Found {len(job_cards)} potential jobs using selector: {selector}")
                    break
            
            # If no cards found, look for any div containing job link
            if not job_cards:
                all_links = soup.find_all('a', href=True)
                job_containers = set()
                for link in all_links:
                    if '/jobs/' in link.get('href', ''):
                        # Get the parent container
                        parent = link.find_parent(['div', 'li', 'article'])
                        if parent:
                            job_containers.add(parent)
                job_cards = list(job_containers)
                if job_cards:
                    print(f"Found {len(job_cards)} job containers by link detection")
            
            if not job_cards:
                print("No job cards found on this page")
                break
            
            page_jobs = 0
            for card in job_cards:
                if len(all_jobs) >= max_jobs:
                    break
                
                job = self.extract_job_details(card, hours_old=hours_old)
                if job:
                    # Check for duplicate URLs
                    if job.get('job_url') and job['job_url'] not in seen_urls:
                        seen_urls.add(job['job_url'])
                        all_jobs.append(job)
                        page_jobs += 1
                        print(f"  ✓ {job['title'][:50]} | {job['company'][:30]} | {job.get('posted_date', '?')}")
            
            print(f"Page {page}: Found {page_jobs} jobs (total: {len(all_jobs)}/{max_jobs})")
            
            if page_jobs == 0 and page > 1:
                print("No more matching jobs found. Stopping.")
                break
            
            # Delay between pages
            time.sleep(2)
        
        # Filter to ensure we only return jobs within the time limit
        if hours_old and hours_old > 0:
            cutoff_time = datetime.now() - timedelta(hours=hours_old)
            filtered_jobs = []
            for job in all_jobs:
                posted_date = job.get('posted_date', '')
                posted_dt = self.parse_posted_date(posted_date)
                if posted_dt and posted_dt >= cutoff_time:
                    filtered_jobs.append(job)
                elif not posted_dt:
                    # If we can't verify date, exclude to be safe
                    pass
            all_jobs = filtered_jobs
            print(f"\n✅ Shine: After final filtering: {len(all_jobs)} jobs within last {hours_old} hours")
        
        print(f"\n✅ Shine: Total jobs returning: {len(all_jobs)}")
        return all_jobs
    
    def save_to_json(self, jobs, filename=None):
        """Save jobs to JSON file"""
        if not filename:
            filename = f"shine_jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        os.makedirs('files', exist_ok=True)
        filepath = os.path.join('files', filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(jobs, f, indent=2, ensure_ascii=False)
        
        print(f"\n✅ Saved {len(jobs)} jobs to {filepath}")
        return filepath


if __name__ == "__main__":
    try:
        scraper = ShineScraper()
        jobs = scraper.scrape(
            keyword="devops",
            location="bangalore",
            max_pages=3,
            max_jobs=10,
            hours_old=24
        )
        print(f"\n📊 Found {len(jobs)} jobs within last 24 hours")
        for job in jobs[:5]:
            print(f"- {job['title']} @ {job['company']} ({job.get('posted_date', '?')})")
    except Exception as e:
        print(f"\n❌ Error occurred: {e}")
        traceback.print_exc()