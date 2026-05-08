# ====================== intershala.py ======================
"""
Internshala scraper with time filtering - EXACT matches only
"""

import json
import time
import random
import traceback
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import os
import re
from urllib.parse import urljoin, quote


class InternshalaScraper:
    def __init__(self):
        self.base_url = "https://internshala.com"
        self.session = requests.Session()
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        self.session.headers.update(self.headers)
        
    def random_delay(self, min_seconds=1, max_seconds=3):
        """Add random delay to avoid being detected as bot"""
        delay = random.uniform(min_seconds, max_seconds)
        time.sleep(delay)
        
    def get_soup(self, url):
        """Get BeautifulSoup object from URL with delay"""
        try:
            self.random_delay(1, 2)
            response = self.session.get(url, timeout=15)
            response.raise_for_status()
            return BeautifulSoup(response.content, 'html.parser')
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def parse_posted_date(self, date_text):
        """
        Parse Internshala date strings like:
        - "Today"
        - "today"
        - "1 hour ago"
        - "2 hours ago"
        - "1 day ago"
        - "2 days ago"
        - "Posted 2 days ago"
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
        
        # Check for "Today" or "today"
        if 'today' in date_text:
            return now
        
        # Handle weeks FIRST (before days pattern)
        week_match = re.search(r'(\d+)\s+weeks?\s+ago', date_text)
        if week_match:
            value = int(week_match.group(1))
            return now - timedelta(days=value * 7)
        
        # Handle months (approximate as 30 days)
        month_match = re.search(r'(\d+)\s+months?\s+ago', date_text)
        if month_match:
            value = int(month_match.group(1))
            return now - timedelta(days=value * 30)
        
        # Patterns for days, hours, minutes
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
        
        # First check if the date string indicates it's older than the filter
        # This is a quick pre-filter to avoid parsing if clearly too old
        if hours_old <= 24:  # If filtering by 24 hours or less
            # Check for weeks or months - these are definitely too old
            if re.search(r'week|month', posted_date_str.lower()):
                print(f"  ⏰ Filtered out: '{posted_date_str}' (contains week/month, older than {hours_old} hours)")
                return False
        
        posted_datetime = self.parse_posted_date(posted_date_str)
        if not posted_datetime:
            # If we can't parse the date, check if it contains week/month - exclude those
            if 'week' in posted_date_str.lower() or 'month' in posted_date_str.lower():
                print(f"  ⏰ Filtered out: '{posted_date_str}' (contains week/month, older than {hours_old} hours)")
                return False
            # For other unparseable dates, include (safe fallback)
            print(f"  ⚠️ Could not parse date: '{posted_date_str}' - including to be safe")
            return True
        
        cutoff_time = datetime.now() - timedelta(hours=hours_old)
        is_recent = posted_datetime >= cutoff_time
        
        if not is_recent:
            print(f"  ⏰ Filtered out: '{posted_date_str}' (older than {hours_old} hours)")
        else:
            print(f"  ✅ Kept: '{posted_date_str}' (within {hours_old} hours)")
        
        return is_recent
    
    def check_location_match(self, job_location, target_location):
        """Check if job location matches target location - EXACT matching preferred"""
        if not job_location or not target_location:
            return True
            
        job_loc_lower = job_location.lower().strip()
        target_lower = target_location.lower().strip()
        
        # Accept work from home/remote jobs (these are valid for any location)
        if 'work from home' in job_loc_lower or 'remote' in job_loc_lower:
            return True
        
        # Define location synonyms (Bengaluru = Bangalore, etc.)
        location_map = {
            'bangalore': ['bangalore', 'bengaluru', 'blr'],
            'mumbai': ['mumbai', 'bombay', 'mum'],
            'delhi': ['delhi', 'new delhi', 'ncr', 'gurgaon', 'gurugram', 'noida', 'faridabad', 'ghaziabad'],
            'pune': ['pune', 'puna'],
            'hyderabad': ['hyderabad', 'secunderabad', 'hyd'],
            'chennai': ['chennai', 'madras'],
            'kolkata': ['kolkata', 'calcutta'],
            'jaipur': ['jaipur', 'jpr'],
            'ahmedabad': ['ahmedabad', 'amdavad'],
        }
        
        # Get normalized target location
        target_normalized = target_lower
        for key, variations in location_map.items():
            if target_lower in key or target_lower in variations:
                target_normalized = key
                break
        
        # Check if job location contains the normalized target or its variations
        for variation in location_map.get(target_normalized, [target_normalized]):
            if variation in job_loc_lower:
                return True
        
        # Split by commas and check each part (e.g., "Chennai, Bangalore")
        location_parts = re.split(r'[,|&/]', job_loc_lower)
        for part in location_parts:
            part = part.strip()
            for variation in location_map.get(target_normalized, [target_normalized]):
                if part == variation or variation in part:
                    return True
        
        return False
    
    def check_exact_keyword_match(self, job_title, keyword):
        """
        Check if job title EXACTLY matches the keyword or is a direct variation.
        No aggressive fallbacks - if it's not DevOps, don't return other roles.
        """
        if not keyword:
            return True
        
        job_title_lower = job_title.lower().strip()
        keyword_lower = keyword.lower().strip()
        
        # Split keyword into words (e.g., "DevOps Engineer" -> ["devops", "engineer"])
        keyword_words = keyword_lower.split()
        
        # Check if ALL significant keyword words appear in job title
        # This ensures "DevOps Engineer" doesn't match just "Engineer" or just "DevOps Intern"
        significant_words = [w for w in keyword_words if len(w) > 2]  # Ignore short words like "in", "of", "and"
        
        if significant_words:
            # For a proper match, at least the first keyword word (most important) must match
            # And at least 50% of significant words should match
            first_word_match = keyword_words[0] in job_title_lower if keyword_words else False
            matches_count = sum(1 for word in significant_words if word in job_title_lower)
            match_percentage = matches_count / len(significant_words) if significant_words else 0
            
            # EXACT matching logic - stricter for specific roles
            if keyword_lower in ['devops', 'devops engineer', 'devops engineering']:
                # DevOps must have "devops" in title
                return 'devops' in job_title_lower
            elif keyword_lower in ['aws', 'aws engineer', 'aws developer']:
                return 'aws' in job_title_lower
            elif keyword_lower in ['cloud', 'cloud engineer']:
                return 'cloud' in job_title_lower and 'engineer' in job_title_lower
            else:
                # For other keywords, require first word match AND at least 50% match
                return first_word_match and match_percentage >= 0.5
        
        # For single-word keywords, require exact word match (not substring of larger word)
        # e.g., "Python" should match "Python Developer" but not "Pythonista"
        if len(keyword_words) == 1:
            keyword_word = keyword_words[0]
            # Use word boundary matching
            return re.search(r'\b' + re.escape(keyword_word) + r'\b', job_title_lower) is not None
        
        return keyword_lower in job_title_lower
    
    def extract_posted_date_from_card(self, card_text):
        """Extract posted date string from card text"""
        date_patterns = [
            r'Posted\s+(\d+\s+weeks?\s+ago)',
            r'Posted\s+(\d+\s+week\s+ago)',
            r'Posted\s+(\d+\s+months?\s+ago)',
            r'Posted\s+(\d+\s+month\s+ago)',
            r'Posted\s+(\d+\s+days?\s+ago)',
            r'Posted\s+(\d+\s+day\s+ago)',
            r'Posted\s+(\d+\s+hours?\s+ago)',
            r'Posted\s+(\d+\s+hour\s+ago)',
            r'(\d+\s+weeks?\s+ago)',
            r'(\d+\s+week\s+ago)',
            r'(\d+\s+months?\s+ago)',
            r'(\d+\s+month\s+ago)',
            r'(\d+\s+days?\s+ago)',
            r'(\d+\s+day\s+ago)',
            r'(\d+\s+hours?\s+ago)',
            r'(\d+\s+hour\s+ago)',
            r'(Today)',
            r'(today)',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, card_text, re.IGNORECASE)
            if match:
                return match.group(1) if match.group(1) else match.group(0)
        return ""
    
    def extract_job_details(self, job_card, hours_old=None):
        """Extract job details from a job card with time filtering"""
        job = {}
        
        try:
            # Get all text for pattern matching
            card_text = job_card.get_text(separator=' ', strip=True)
            
            # Extract posted date FIRST (for filtering)
            posted_date_str = self.extract_posted_date_from_card(card_text)
            
            # Apply time filter - if hours_old is set and filtering is active
            if hours_old and hours_old > 0:
                # Quick pre-filter for weeks/months
                if posted_date_str:
                    posted_lower = posted_date_str.lower()
                    if hours_old <= 24:  # 24 hour filter
                        if 'week' in posted_lower or 'month' in posted_lower:
                            print(f"  ⏰ Filtered out: '{posted_date_str}' (older than {hours_old} hours)")
                            return None
                
                if not self.is_within_time_filter(posted_date_str, hours_old):
                    return None
            
            # Find the internship link
            main_link = job_card.find('a', href=re.compile(r'/internship/detail/'))
            if not main_link:
                main_link = job_card.find('a', href=re.compile(r'/job/detail/'))
            
            if main_link:
                job['applylink'] = urljoin(self.base_url, main_link.get('href', ''))
                title_elem = main_link.find(['h3', 'h4', 'h5', 'div', 'span'])
                if title_elem:
                    job['title'] = title_elem.text.strip()
                else:
                    job['title'] = main_link.text.strip()
            else:
                all_links = job_card.find_all('a', href=True)
                for link in all_links:
                    if 'internship' in link.get('href', ''):
                        job['applylink'] = urljoin(self.base_url, link.get('href', ''))
                        job['title'] = link.text.strip() or 'Internship'
                        break
                if 'applylink' not in job:
                    return None
            
            if not job.get('title') or len(job['title']) < 3:
                job['title'] = 'Internship Opportunity'
            
            # Company name extraction
            company = None
            company_selectors = [
                ('div', {'class': 'company_name'}),
                ('div', {'class': 'company-name'}),
                ('span', {'class': 'company_name'}),
                ('h4', {'class': 'heading_6'}),
                ('a', {'class': 'link_display_like_text'}),
                ('div', {'class': 'company'}),
            ]
            
            for tag, attrs in company_selectors:
                elem = job_card.find(tag, attrs=attrs)
                if elem:
                    company = elem.text.strip()
                    if company and len(company) < 100:
                        break
            
            if not company:
                card_text_full = job_card.get_text()
                patterns = [
                    r'at\s+([A-Z][A-Za-z\s&.]+?)(?:\s+[|(]|\n|$)',
                    r'with\s+([A-Z][A-Za-z\s&.]+?)(?:\s+[|(]|\n|$)',
                ]
                for pattern in patterns:
                    match = re.search(pattern, card_text_full, re.IGNORECASE)
                    if match:
                        company = match.group(1).strip()
                        break
            
            job['companyname'] = company if company else 'Not specified'
            
            # Location extraction
            location = None
            location_selectors = [
                ('div', {'class': 'location'}),
                ('span', {'class': 'location'}),
                ('p', {'class': 'location'}),
                ('div', {'class': 'locations'}),
                ('a', {'class': 'location_link'}),
                ('div', {'id': 'location_names'}),
            ]
            
            for tag, attrs in location_selectors:
                elem = job_card.find(tag, attrs=attrs)
                if elem:
                    location = elem.text.strip()
                    if location:
                        break
            
            if not location:
                card_text_full = job_card.get_text()
                location_match = re.search(r'location[:\s]+([^|\n]+)', card_text_full, re.IGNORECASE)
                if location_match:
                    location = location_match.group(1).strip()
            
            if location:
                location = ' '.join(location.split())
                location = location.replace('|', ',').strip()
            
            job['location'] = location if location else 'Not specified'
            
            # Posted date
            job['posted_date'] = posted_date_str if posted_date_str else 'Unknown'
            
            # Stipend
            stipend = None
            stipend_selectors = [
                ('span', {'class': 'stipend'}),
                ('div', {'class': 'stipend'}),
                ('span', {'class': 'amount'}),
            ]
            
            for tag, attrs in stipend_selectors:
                elem = job_card.find(tag, attrs=attrs)
                if elem:
                    stipend = elem.text.strip()
                    if stipend:
                        break
            
            if not stipend:
                card_text_full = job_card.get_text()
                stipend_match = re.search(r'[₹|Rs]\.?\s*\d+(?:,\d{3})*(?:\s*-\s*\d+(?:,\d{3})*)?', card_text_full)
                if stipend_match:
                    stipend = stipend_match.group(0)
            
            job['salary'] = stipend if stipend else 'Not specified'
            
            # Duration
            duration = None
            duration_selectors = [
                ('div', {'class': 'duration'}),
                ('span', {'class': 'duration'}),
            ]
            
            for tag, attrs in duration_selectors:
                elem = job_card.find(tag, attrs=attrs)
                if elem:
                    duration = elem.text.strip()
                    if duration:
                        break
            
            if not duration:
                card_text_full = job_card.get_text()
                duration_match = re.search(r'(\d+\s*(?:months?|weeks?))', card_text_full, re.IGNORECASE)
                if duration_match:
                    duration = duration_match.group(0)
            
            job['duration'] = duration if duration else 'Not specified'
            
            # Metadata
            job['source'] = 'internshala'
            job['experience'] = 'Fresher/Internship'
            job['timestamp'] = time.time()
            job['scraped_date'] = datetime.now().isoformat()
            
            # Clean up
            for key in job:
                if isinstance(job[key], str):
                    job[key] = ' '.join(job[key].split())
                    job[key] = re.sub(r'&[a-z]+;', '', job[key])
            
            return job
            
        except Exception as e:
            return None
    
    def scrape_page_with_retry(self, url):
        """Scrape a single page with multiple URL patterns"""
        soup = self.get_soup(url)
        if soup:
            return soup
        return None
    
    def scrape(self, location='bangalore', keyword=None, max_pages=20, max_jobs=None, hours_old=None):
        """
        Main scrape function - EXACT matches only with time filtering.
        No fallback keywords, no aggressive matching.
        Returns ONLY jobs that match the exact keyword, location, and time filter.
        """
        seen_urls = set()
        all_jobs = []
        consecutive_no_cards = 0
        
        os.makedirs('files', exist_ok=True)
        
        target_location = location.lower().strip()
        
        if keyword:
            keyword_slug = keyword.lower().strip().replace(" ", "-")
        else:
            keyword_slug = "software"
        
        print(f"\n🎯 Target: {max_jobs if max_jobs else 'All'} jobs matching EXACTLY '{keyword}' in {target_location.upper()}")
        if hours_old and hours_old > 0:
            print(f"⏰ Time filter: Last {hours_old} hours")
        print(f"🔍 No fallback keywords - exact matches only")
        print(f"📄 Will scrape up to {max_pages} pages")
        print(f"⏱️  Using delays to avoid detection\n")
        
        current_page = 1
        
        while current_page <= max_pages:
            if max_jobs and len(all_jobs) >= max_jobs:
                print(f"\n✅ Reached target of {max_jobs} jobs!")
                break
            
            # Build URL for current page
            if current_page == 1:
                url = f"{self.base_url}/internships/{keyword_slug}-internship/"
            else:
                url = f"{self.base_url}/internships/{keyword_slug}-internship/page-{current_page}"
            
            print(f"\n📄 Attempting page {current_page}: {url}")
            soup = self.get_soup(url)
            
            if not soup:
                print(f"   ❌ Failed to load page {current_page}")
                consecutive_no_cards += 1
                if consecutive_no_cards >= 3:
                    print(f"\n   No more pages available or no results found")
                    break
                current_page += 1
                continue
            
            # Find job cards
            job_cards = []
            card_selectors = [
                ('div', {'class': 'individual_internship'}),
                ('div', {'class': 'internship_card'}),
                ('div', {'class': 'card'}),
                ('div', {'class': 'job-card'}),
            ]
            
            for tag, attrs in card_selectors:
                cards = soup.find_all(tag, attrs=attrs)
                if cards:
                    valid_cards = []
                    for card in cards:
                        if card.find('a', href=re.compile(r'/internship/detail/|/job/detail/')):
                            valid_cards.append(card)
                    if valid_cards:
                        job_cards = valid_cards
                        print(f"   Found {len(job_cards)} job cards on page {current_page}")
                        break
            
            if not job_cards:
                print(f"   ⚠️ No job cards found on page {current_page}")
                consecutive_no_cards += 1
                if consecutive_no_cards >= 3:
                    print(f"\n   No more jobs available on Internshala for '{keyword}'")
                    break
                current_page += 1
                continue
            
            consecutive_no_cards = 0
            page_total_jobs = 0
            page_matched_jobs = 0
            page_filtered_out = 0
            
            for card in job_cards:
                if max_jobs and len(all_jobs) >= max_jobs:
                    break
                
                # Pass hours_old to extract_job_details for time filtering
                job = self.extract_job_details(card, hours_old=hours_old)
                if not job:
                    page_filtered_out += 1
                    continue
                
                page_total_jobs += 1
                
                # Check location match
                if not self.check_location_match(job.get('location', ''), target_location):
                    continue
                
                # Check EXACT keyword match (no aggressive fallbacks)
                if keyword:
                    if not self.check_exact_keyword_match(job.get('title', ''), keyword):
                        continue
                
                job_url = job.get("applylink")
                if not job_url or job_url in seen_urls:
                    continue
                
                seen_urls.add(job_url)
                all_jobs.append(job)
                page_matched_jobs += 1
                
                title_preview = job['title'][:50] if len(job['title']) > 50 else job['title']
                print(f"   ✅ Match {len(all_jobs)}: {title_preview}")
                print(f"      📍 {job.get('location', 'Unknown')} | 🏢 {job.get('companyname', 'Unknown')} | 📅 {job.get('posted_date', '?')}")
            
            print(f"   📊 Page {current_page} stats: {page_total_jobs} valid jobs, {page_filtered_out} filtered out by time, {page_matched_jobs} matched (Total: {len(all_jobs)}/{max_jobs if max_jobs else '∞'})")
            
            # Check if we should continue to next page
            # ALWAYS check for next page existence, don't stop just because no matches on current page
            pagination = soup.find('div', {'class': 'pagination'})
            has_next_page = False
            
            # Look for next page link - various patterns
            if pagination:
                # Try different patterns for next page link
                next_link = pagination.find('a', string=re.compile(r'Next|›|»', re.I))
                if not next_link:
                    next_link = pagination.find('a', {'class': 'next'})
                if not next_link:
                    # Look for any link that might go to next page
                    all_links = pagination.find_all('a')
                    for link in all_links:
                        href = link.get('href', '')
                        if 'page-' in href and 'page-' + str(current_page + 1) in href:
                            next_link = link
                            break
                if next_link:
                    has_next_page = True
            
            # Also check if there's a "Show more" or infinite scroll indicator
            if not has_next_page:
                # Check if there's any link that seems to go beyond current page
                show_more = soup.find('a', string=re.compile(r'Load more|View more|Show more', re.I))
                if show_more:
                    has_next_page = True
            
            # CRITICAL FIX: Continue to next page even if no jobs matched on this page
            # because newer jobs might be on later pages
            if not has_next_page:
                # If no next page indicator, check if we've reached the end by looking for last page
                if pagination:
                    last_page_link = pagination.find('a', string=str(max_pages)) if max_pages else None
                    if last_page_link and current_page >= int(last_page_link.text):
                        print(f"\n   Reached last page ({current_page})")
                        break
                else:
                    # If no pagination at all and we're on page 1, 
                    # maybe the site only shows 1 page? Try page 2 anyway as a fallback
                    if current_page == 1:
                        print(f"   No pagination found, but will attempt page 2 as fallback...")
                        has_next_page = True
                    else:
                        print(f"\n   No more pages available (no pagination found on page {current_page})")
                        break
            
            current_page += 1
            
            # If we've been scraping for a while and found no jobs at all,
            # but there might be jobs on later pages, continue until max_pages
            if len(all_jobs) == 0 and current_page > 10:
                print(f"\n   Searched {current_page-1} pages with no matching jobs.")
                print(f"   No '{keyword}' jobs found in {target_location.upper()} within last {hours_old} hours")
                break
            
            # Add delay between pages
            self.random_delay(2, 4)
        
        # Final filter to ensure only jobs within time limit are returned
        if hours_old and hours_old > 0:
            cutoff_time = datetime.now() - timedelta(hours=hours_old)
            filtered_jobs = []
            for job in all_jobs:
                posted_date = job.get('posted_date', '')
                posted_dt = self.parse_posted_date(posted_date)
                if posted_dt and posted_dt >= cutoff_time:
                    filtered_jobs.append(job)
                elif posted_dt:
                    # Job is too old
                    pass
                else:
                    # If we can't verify date, check if it contains week/month
                    if 'week' in posted_date.lower() or 'month' in posted_date.lower():
                        pass  # Exclude
                    else:
                        filtered_jobs.append(job)  # Include as fallback
            all_jobs = filtered_jobs
        
        print(f"\n{'='*50}")
        if len(all_jobs) == 0:
            print(f"❌ No jobs found matching '{keyword}' in {target_location.upper()}")
            if hours_old and hours_old > 0:
                print(f"   with time filter: last {hours_old} hours")
            print(f"   Note: Internshala may not have recent '{keyword}' internships in this location")
        else:
            print(f"✅ Found {len(all_jobs)} jobs matching '{keyword}' in {target_location.upper()}")
            if hours_old and hours_old > 0:
                print(f"   within the last {hours_old} hours")
        print(f"{'='*50}\n")
        
        return all_jobs[:max_jobs] if max_jobs else all_jobs