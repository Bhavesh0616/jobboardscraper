#!/usr/bin/env python3
"""
Hirist.tech Job Scraper - Single File
Scrapes job listings from https://www.hirist.tech/search/{keyword}
Exports to hirist_jobs.csv with all details.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from urllib.parse import urljoin, quote_plus
import sys
from datetime import datetime

class HiristScraper:
    def __init__(self, keyword="devops", max_pages=5):
        self.keyword = keyword.lower().strip()
        self.base_url = "https://www.hirist.tech"
        self.search_url = f"{self.base_url}/search/{quote_plus(self.keyword)}"
        self.max_pages = max_pages
        self.jobs = []
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
    
    def get_page(self, page=1):
        """Fetch a single page of job listings"""
        params = {'page': page} if page > 1 else {}
        try:
            print(f"Fetching page {page}: {self.search_url}{'?' + '&'.join(f'{k}={v}' for k,v in params.items()) if params else ''}")
            response = self.session.get(self.search_url, params=params, timeout=10)
            response.raise_for_status()
            return BeautifulSoup(response.text, 'html.parser')
        except Exception as e:
            print(f"Error fetching page {page}: {e}")
            return None
    
    def extract_jobs(self, soup):
        """Extract job listings from page HTML"""
        # Looking for job cards based on typical Hirist structure
        job_containers = soup.find_all(['div', 'article', 'section'], class_=lambda x: x and any(
            keyword in ' '.join(x.lower().split()).replace('-','') for keyword in 
            ['job', 'card', 'listing', 'vacancy', 'position']
        )) if soup else []
        
        if not job_containers:
            # Fallback: look for any divs with job-like content
            job_containers = soup.find_all('div', class_=lambda x: x and (
                len(x.get('class', [])) > 2 and 
                any(word in ' '.join(str(x.get_text())[:200]).lower() 
                   for word in ['hiring', 'required', 'experience', '₹', 'lpa'])
            ))
        
        jobs_found = 0
        for container in job_containers[:20]:  # Limit per page
            job_data = self.parse_job_card(container)
            if job_data:
                self.jobs.append(job_data)
                jobs_found += 1
        
        print(f"Found {jobs_found} jobs on this page")
        return jobs_found > 0
    
    def parse_job_card(self, container):
        """Parse individual job card"""
        try:
            # Title
            title_elem = container.find(['h1','h2','h3','a','div'], string=lambda t: t and any(w in t.lower() for w in ['engineer','developer','devops','manager','lead']))
            title = title_elem.get_text(strip=True) if title_elem else None
            
            if not title:
                # Fallback title detection
                title_text = container.get_text(strip=True)[:100]
                if any(word in title_text.lower() for word in ['engineer','developer','devops','manager','lead','architect']):
                    title = title_text.split('\n')[0].strip()
                else:
                    return None
            
            # Company
            company_elem = container.find(string=lambda t: t and any(w in t.lower() for w in ['pvt','ltd','inc','llc','technologies']))
            company = company_elem.get_text(strip=True) if company_elem else 'N/A'
            
            # Location
            location = 'N/A'
            location_text = container.get_text()
            if any(city in location_text.lower() for city in ['bangalore','mumbai','pune','hyderabad','chennai','delhi','noida','gurgaon']):
                for city in ['bangalore','mumbai','pune','hyderabad','chennai','delhi','noida','gurgaon','remote']:
                    if city in location_text.lower():
                        location = city.title()
                        break
            
            # Salary
            salary = 'N/A'
            salary_text = container.get_text()
            if '₹' in salary_text or 'lpa' in salary_text.lower():
                salary_parts = []
                for part in salary_text.split():
                    if '₹' in part or 'lpa' in part.lower() or ('-' in part and any(c.isdigit() for c in part)):
                        salary_parts.append(part)
                salary = ' '.join(salary_parts) if salary_parts else 'N/A'
            
            # Link
            link_elem = container.find('a', href=True)
            link = urljoin(self.base_url, link_elem['href']) if link_elem else None
            
            # Experience
            exp_match = None
            exp_text = container.get_text()
            exp_patterns = ['\d+[\s-]*years?', '\d+[\s-]*yrs?', '(\d+)-?(\d+)[^0-9]*exp']
            import re
            for pattern in exp_patterns:
                match = re.search(pattern, exp_text, re.IGNORECASE)
                if match:
                    exp_match = match.group()
                    break
            experience = exp_match or 'N/A'
            
            return {
                'title': title[:100],
                'company': company[:100],
                'location': location,
                'salary': salary,
                'experience': experience,
                'link': link,
                'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'search_keyword': self.keyword.title()
            }
        except:
            return None
    
    def scrape(self):
        """Main scraping function"""
        print(f"🚀 Starting Hirist.tech scraper for '{self.keyword}' (max {self.max_pages} pages)")
        print(f"📱 URL: {self.search_url}")
        print("-" * 60)
        
        for page in range(1, self.max_pages + 1):
            soup = self.get_page(page)
            if not soup:
                break
                
            has_jobs = self.extract_jobs(soup)
            if not has_jobs:
                print(f"✅ No more jobs found at page {page}")
                break
            
            # Be respectful - don't hammer the server
            if page < self.max_pages:
                wait_time = random.uniform(1, 3)
                print(f"⏳ Waiting {wait_time:.1f}s before next page...")
                time.sleep(wait_time)
        
        print(f"\n🎉 Scraping complete! Found {len(self.jobs)} total jobs")
        return self.jobs
    
    def save_csv(self, filename=None):
        """Save jobs to CSV"""
        if not self.jobs:
            print("No jobs to save!")
            return
        
        filename = filename or f"hirist_{self.keyword}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        df = pd.DataFrame(self.jobs)
        df.to_csv(filename, index=False)
        print(f"💾 Saved {len(self.jobs)} jobs to {filename}")
        print("\n📋 Columns:", ', '.join(df.columns.tolist()))

def main():
    print("=== Hirist.tech Job Scraper ===\n")
    
    # Default keyword from your paste.txt
    keyword = input("Enter search keyword (default: devops): ").strip() or "devops"
    max_pages = input("Max pages to scrape (default: 5): ").strip()
    max_pages = int(max_pages) if max_pages.isdigit() else 5
    
    scraper = HiristScraper(keyword=keyword, max_pages=max_pages)
    jobs = scraper.scrape()
    scraper.save_csv()

if __name__ == "__main__":
    # Check dependencies
    try:
        import requests, bs4, pandas
    except ImportError as e:
        print("❌ Missing dependency:", e)
        print("📦 Install with: pip install requests beautifulsoup4 pandas lxml")
        sys.exit(1)
    
    main()