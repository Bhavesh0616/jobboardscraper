"""
Indeed Job Scraper - Multi-Fallback System
Hierarchy: BasicScraper → AdvancedScraper → Proxy Rotation → Adzuna API
"""

import os
import re
import time
import random
import json
import requests
from datetime import datetime
from urllib.parse import urlencode, quote
from bs4 import BeautifulSoup

# Selenium imports
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# ============================================
# ADZUNA API KEYS (LAST RESORT ONLY)
# ============================================
ADZUNA_APP_ID = "d956a360"
ADZUNA_API_KEY = "7b6aee12ab0f3580d4258930736738e1"


class BasicIndeedScraper:
    """METHOD 1: Basic Selenium scraper"""
    
    def __init__(self, country="in", headless=False):
        self.country = country
        self.headless = headless
        
        self.domain_map = {
            "us": "www.indeed.com",
            "uk": "www.indeed.co.uk",
            "in": "in.indeed.com",
            "ca": "ca.indeed.com",
            "au": "au.indeed.com"
        }
        self.base_domain = self.domain_map.get(country, "in.indeed.com")
        self.base_url = f"https://{self.base_domain}"
        self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
    def _random_delay(self, min_seconds=5, max_seconds=12):
        delay = random.gauss((min_seconds + max_seconds) / 2, 2)
        delay = max(min_seconds, min(max_seconds, delay))
        print(f"    ⏰ Pause: {delay:.1f}s")
        time.sleep(delay)
    
    def _create_driver(self):
        options = Options()
        profile_dir = os.path.join(os.getcwd(), f"indeed_profile_basic")
        options.add_argument(f"user-data-dir={profile_dir}")
        options.add_argument("--window-size=1920,1080")
        options.add_argument(f"user-agent={self.user_agent}")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-notifications")
        
        if self.headless:
            options.add_argument("--headless=new")
        
        driver = webdriver.Chrome(options=options)
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": self.user_agent})
        return driver
    
    def _extract_job_id(self, job_element):
        job_id = job_element.get_attribute("data-jk")
        if job_id:
            return job_id
        try:
            link = job_element.find_element(By.CSS_SELECTOR, "a[href*='jk=']")
            href = link.get_attribute("href")
            match = re.search(r"jk=([a-zA-Z0-9]+)", href)
            if match:
                return match.group(1)
        except:
            pass
        return None
    
    def _scroll_page(self, driver):
        scroll_height = driver.execute_script("return document.body.scrollHeight")
        current_position = 0
        while current_position < scroll_height:
            chunk = random.randint(200, 500)
            current_position += chunk
            driver.execute_script(f"window.scrollTo(0, {current_position});")
            time.sleep(random.uniform(0.3, 0.8))
        while current_position > 0:
            current_position -= random.randint(100, 300)
            driver.execute_script(f"window.scrollTo(0, {current_position});")
            time.sleep(random.uniform(0.2, 0.5))
    
    def _is_blocked(self, driver):
        try:
            page_source = driver.page_source.lower()
            block_signals = ['captcha', 'verify you are human', 'unusual traffic', 'access denied']
            return any(signal in page_source for signal in block_signals)
        except:
            return True
    
    def search(self, keyword, location, results_wanted=10, max_pages=3, existing_urls=None):
        print(f"\n🚀 METHOD 1: BasicIndeedScraper (Selenium)")
        
        if existing_urls is None:
            existing_urls = set()
        
        driver = self._create_driver()
        jobs_collected = []
        seen_urls = set()
        
        try:
            self._random_delay(6, 12)
            
            for page in range(max_pages):
                if len(jobs_collected) >= results_wanted:
                    break
                
                start = page * 10
                url = f"{self.base_url}/jobs?q={quote(keyword)}&l={quote(location)}&start={start}"
                print(f"    📄 Page {page+1}: {url[:80]}...")
                
                driver.get(url)
                self._random_delay(6, 12)
                
                if self._is_blocked(driver):
                    print("    🚨 Block detected in Basic scraper!")
                    return jobs_collected
                
                self._scroll_page(driver)
                
                try:
                    job_cards = WebDriverWait(driver, 15).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.job_seen_beacon"))
                    )
                except:
                    print("    ⚠️ No job cards found")
                    break
                
                for job_card in job_cards:
                    if len(jobs_collected) >= results_wanted:
                        break
                    
                    try:
                        job_id = self._extract_job_id(job_card)
                        if not job_id:
                            continue
                        
                        job_url = f"{self.base_url}/viewjob?jk={job_id}"
                        
                        if job_url in seen_urls or job_url in existing_urls:
                            continue
                        
                        seen_urls.add(job_url)
                        
                        # NEW CODE - Using selectors confirmed from console
                        title = "N/A"
                        try:
                            # Try the confirmed working selector first
                            title_elem = job_card.find_element(By.CSS_SELECTOR, "a[class*='jcs-JobTitle'] span")
                            title = title_elem.text.strip()
                        except:
                            try:
                                title_elem = job_card.find_element(By.CSS_SELECTOR, "h2.jobTitle span")
                                title = title_elem.text.strip()
                            except:
                                try:
                                    title_elem = job_card.find_element(By.CSS_SELECTOR, "a[data-testid='sl-job-card-jobtitle']")
                                    title = title_elem.text.strip()
                                except:
                                    pass

                        if title == "N/A" or not title:
                            continue

                        # Company name - using confirmed selector
                        company = "Unknown"
                        try:
                            company_elem = job_card.find_element(By.CSS_SELECTOR, "span[data-testid='company-name']")
                            company = company_elem.text.strip()
                        except:
                            try:
                                company_elem = job_card.find_element(By.CSS_SELECTOR, "span.companyName")
                                company = company_elem.text.strip()
                            except:
                                pass

                        # Location - using confirmed selector
                        loc = location
                        try:
                            loc_elem = job_card.find_element(By.CSS_SELECTOR, "div[data-testid='text-location']")
                            loc = loc_elem.text.strip()
                        except:
                            try:
                                loc_elem = job_card.find_element(By.CSS_SELECTOR, "div.companyLocation")
                                loc = loc_elem.text.strip()
                            except:
                                pass
                        
                        jobs_collected.append({
                            'title': title[:150],
                            'company': company[:100],
                            'location': loc[:100],
                            'job_url': job_url,
                            'source': 'indeed_basic'
                        })
                        
                        print(f"      ✅ {title[:50]} - {company[:30]}")
                        time.sleep(random.uniform(1.5, 3.5))
                        
                    except Exception:
                        continue
                
                if page < max_pages - 1:
                    self._random_delay(10, 18)
            
            print(f"    📊 Basic scraper found {len(jobs_collected)} jobs")
            return jobs_collected
            
        except Exception as e:
            print(f"    ❌ Basic scraper error: {e}")
            return jobs_collected
        finally:
            driver.quit()


class AdvancedIndeedScraper:
    """METHOD 2: Advanced Selenium scraper with enhanced anti-detection"""
    
    def __init__(self, country="in", headless=False):
        self.country = country
        self.headless = headless
        
        self.domain_map = {
            "us": "www.indeed.com",
            "uk": "www.indeed.co.uk",
            "in": "in.indeed.com",
            "ca": "ca.indeed.com",
            "au": "au.indeed.com"
        }
        self.base_domain = self.domain_map.get(country, "in.indeed.com")
        self.base_url = f"https://{self.base_domain}"
        
        self.session_data = {
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'viewport': (1920, 1080),
            'platform': 'Windows',
            'languages': ['en-US', 'en']
        }
    
    def _human_delay(self, min_sec=6, max_sec=15):  # Was (4,12)
        delay = random.gauss((min_sec + max_sec) / 2, 2.5)  # Increased sigma
        delay = max(min_sec, min(max_sec, delay))
        print(f"    ⏰ Natural pause: {delay:.1f}s")
        time.sleep(delay)
    
    def _random_mouse_movement(self, driver, element=None):
        try:
            actions = ActionChains(driver)
            if element:
                offset_x = random.randint(-5, 5)
                offset_y = random.randint(-5, 5)
                actions.move_to_element_with_offset(element, offset_x, offset_y)
            else:
                x = random.randint(100, 1800)
                y = random.randint(100, 900)
                actions.move_by_offset(x, y)
            actions.pause(random.uniform(0.1, 0.3))
            actions.perform()
        except:
            pass
    
    def _human_like_scroll(self, driver, max_scrolls=4):
        scrolls = random.randint(3, max_scrolls)
        for _ in range(scrolls):
            amount = random.randint(300, 800)
            remaining = amount
            while remaining > 0:
                chunk = min(remaining, random.randint(80, 200))
                driver.execute_script(f"window.scrollBy(0, {chunk});")
                remaining -= chunk
                time.sleep(random.uniform(0.08, 0.2))
            time.sleep(random.uniform(0.5, 1.5))
            if random.random() < 0.2:
                back = random.randint(50, 150)
                driver.execute_script(f"window.scrollBy(0, -{back});")
                time.sleep(random.uniform(0.3, 0.7))
    
    def _create_driver(self):
        options = Options()
        profile_dir = os.path.join(os.getcwd(), f"indeed_profile_advanced")
        options.add_argument(f"user-data-dir={profile_dir}")
        options.add_argument(f"--window-size={self.session_data['viewport'][0]},{self.session_data['viewport'][1]}")
        options.add_argument(f"user-agent={self.session_data['user_agent']}")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-notifications")
        
        if self.headless:
            options.add_argument("--headless=new")
        
        driver = webdriver.Chrome(options=options)
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {
            "userAgent": self.session_data['user_agent'],
            "platform": self.session_data['platform'],
            "acceptLanguage": ",".join(self.session_data['languages'])
        })
        return driver
    
    def _extract_jobs_from_page(self, driver, keyword, location, existing_urls, max_jobs):
        jobs = []
        seen_ids = set()
        
        selectors = [
            "div[data-testid='sl-joblist-item']",
            "div.job_seen_beacon",
            "div[class*='card']",
            "li[class*='job']"
        ]
        
        job_elements = []
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    job_elements = elements
                    break
            except:
                continue
        
        if not job_elements:
            return jobs
        
        for element in job_elements[:max_jobs * 2]:
            try:
                job_info = {}
                
                try:
                    links = element.find_elements(By.CSS_SELECTOR, "a[href*='/viewjob']")
                    if links:
                        job_url = links[0].get_attribute("href")
                        if "jk=" in job_url:
                            job_id = job_url.split("jk=")[1].split("&")[0]
                            job_info["job_id"] = job_id
                            job_info["url"] = job_url
                    else:
                        continue
                except:
                    continue
                
                if job_info.get("url") in existing_urls or job_info.get("job_id") in seen_ids:
                    continue
                
                seen_ids.add(job_info.get("job_id"))
                
                title_selectors = ["h2", "h3", "[data-testid='job-title']", "[class*='title']"]
                for selector in title_selectors:
                    try:
                        title_elem = element.find_element(By.CSS_SELECTOR, selector)
                        job_info["title"] = title_elem.text.strip()
                        if job_info["title"]:
                            break
                    except:
                        continue
                
                if not job_info.get("title"):
                    continue
                
                company_selectors = ["[data-testid='company-name']", "[class*='company']", "span[class*='company']"]
                for selector in company_selectors:
                    try:
                        company_elem = element.find_element(By.CSS_SELECTOR, selector)
                        job_info["company"] = company_elem.text.strip()
                        if job_info["company"]:
                            break
                    except:
                        continue
                
                if not job_info.get("company"):
                    job_info["company"] = "Unknown"
                
                location_selectors = ["[data-testid='location']", "[class*='location']", "div[class*='location']"]
                for selector in location_selectors:
                    try:
                        loc_elem = element.find_element(By.CSS_SELECTOR, selector)
                        job_info["location"] = loc_elem.text.strip()
                        if job_info["location"]:
                            break
                    except:
                        continue
                
                if not job_info.get("location"):
                    job_info["location"] = location
                
                jobs.append(job_info)
                
            except Exception:
                continue
        
        return jobs
    
    def search(self, keyword, location, results_wanted=10, max_pages=3, existing_urls=None):
        print(f"\n🚀 METHOD 2: AdvancedIndeedScraper")
        
        if existing_urls is None:
            existing_urls = set()
        
        driver = self._create_driver()
        all_jobs = []
        
        try:
            print("    🌐 Establishing session...")
            driver.get(self.base_url)
            self._human_delay(4, 8)
            
            search_url = f"{self.base_url}/jobs?q={quote(keyword)}&l={quote(location)}"
            driver.get(search_url)
            self._human_delay(5, 10)
            self._human_like_scroll(driver)
            
            current_page = 0
            while len(all_jobs) < results_wanted and current_page < max_pages:
                print(f"    📄 Page {current_page + 1}")
                
                page_jobs = self._extract_jobs_from_page(
                    driver, keyword, location, existing_urls, 
                    results_wanted - len(all_jobs)
                )
                
                for job in page_jobs:
                    if len(all_jobs) < results_wanted:
                        formatted_job = {
                            'title': job.get('title', 'N/A')[:150],
                            'company': job.get('company', 'Unknown')[:100],
                            'location': job.get('location', location)[:100],
                            'job_url': job.get('url', '#'),
                            'source': 'indeed_advanced'
                        }
                        all_jobs.append(formatted_job)
                        print(f"      ✅ {formatted_job['title'][:50]} - {formatted_job['company']}")
                        existing_urls.add(job.get('url'))
                
                print(f"    📊 Collected {len(all_jobs)}/{results_wanted} jobs")
                
                if len(all_jobs) < results_wanted and current_page < max_pages - 1:
                    try:
                        next_buttons = driver.find_elements(By.CSS_SELECTOR, "a[aria-label='Next'], a[data-testid='pagination-next']")
                        if next_buttons:
                            self._random_mouse_movement(driver, next_buttons[0])
                            self._human_delay(0.5, 1)
                            next_buttons[0].click()
                            self._human_delay(6, 12)
                            self._human_like_scroll(driver)
                        else:
                            break
                    except:
                        break
                
                current_page += 1
                
                if random.random() < 0.3:
                    long_pause = random.randint(8, 20)
                    print(f"    ☕ Taking a break ({long_pause}s)...")
                    time.sleep(long_pause)
            
            print(f"    📊 Advanced scraper found {len(all_jobs)} jobs")
            return all_jobs
            
        except Exception as e:
            print(f"    ❌ Advanced scraper error: {e}")
            return all_jobs
        finally:
            driver.quit()


class ProxyRotatorScraper:
    """METHOD 3: Proxy-based scraping"""
    
    def __init__(self):
        self.session = self._create_session()
        self.proxies = self._load_proxies()
        
    def _create_session(self):
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })
        return session
    
    def _load_proxies(self):
        try:
            with open("working_proxies.json", "r", encoding="utf-8-sig") as f:
                proxies = json.load(f)
            print(f"    ✅ Loaded {len(proxies)} proxies")
            return proxies
        except Exception as e:
            print(f"    ⚠️ Could not load proxies: {e}")
            return []
    
    def _human_delay(self, min_sec=5, max_sec=12):
        delay = random.uniform(min_sec, max_sec)
        print(f"    ⏰ Proxy delay: {delay:.1f}s")
        time.sleep(delay)
    
    def _is_blocked(self, html):
        if not html or len(html) < 2000:
            return True
        html_lower = html.lower()
        block_signals = ['captcha', 'access denied', 'unusual traffic', 'verify you are human']
        return any(signal in html_lower for signal in block_signals)
    
    def _parse_jobs_from_html(self, html, default_location, max_jobs):
        jobs = []
        seen_urls = set()
        
        if not html:
            return jobs
        
        soup = BeautifulSoup(html, 'html.parser')
        
        job_cards = soup.find_all('div', {'data-testid': 'sl-joblist-item'})
        if not job_cards:
            job_cards = soup.find_all('div', {'class': 'job_seen_beacon'})
        
        for card in job_cards[:max_jobs]:
            try:
                title_elem = card.find('h2') or card.find('a', href=re.compile(r'/viewjob'))
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                job_url = title_elem.get('href', '')
                
                if job_url and not job_url.startswith('http'):
                    job_url = f"https://www.indeed.com{job_url}"
                
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)
                
                company_elem = card.find('span', {'data-testid': 'company-name'}) or \
                              card.find('span', {'class': 'companyName'})
                company = company_elem.get_text(strip=True) if company_elem else 'Unknown'
                
                location_elem = card.find('div', {'data-testid': 'text-location'}) or \
                               card.find('div', {'class': 'companyLocation'})
                location = location_elem.get_text(strip=True) if location_elem else default_location
                
                jobs.append({
                    'title': title[:150],
                    'company': company[:100],
                    'location': location[:100],
                    'job_url': job_url,
                    'source': 'indeed_proxy'
                })
                
            except Exception:
                continue
        
        return jobs
    
    def search(self, keyword, location, results_wanted=10, existing_urls=None):
        print(f"\n🚀 METHOD 3: ProxyRotatorScraper")
        
        if not self.proxies:
            print("    ❌ No proxies available")
            return []
        
        all_jobs = []
        shuffled_proxies = self.proxies.copy()
        random.shuffle(shuffled_proxies)
        
        url = f"https://in.indeed.com/jobs?q={quote(keyword)}&l={quote(location)}"
        
        for proxy in shuffled_proxies[:10]:
            if len(all_jobs) >= results_wanted:
                break
            
            print(f"    🌐 Trying proxy: {proxy[:50]}...")
            
            try:
                proxy_url = proxy if proxy.startswith('http') else f"http://{proxy}"
                proxies = {"http": proxy_url, "https": proxy_url}
                
                self._human_delay(3, 6)
                response = self.session.get(url, proxies=proxies, timeout=30)
                
                if response.status_code == 200 and not self._is_blocked(response.text):
                    jobs = self._parse_jobs_from_html(response.text, location, results_wanted - len(all_jobs))
                    
                    for job in jobs:
                        if job['job_url'] not in [j['job_url'] for j in all_jobs] and \
                           (not existing_urls or job['job_url'] not in existing_urls):
                            all_jobs.append(job)
                            print(f"      ✅ {job['title'][:50]} - {job['company']}")
                    
                    print(f"    📊 Found {len(jobs)} jobs with this proxy")
                    
                    if len(all_jobs) >= results_wanted:
                        break
                else:
                    print(f"    ❌ Proxy failed (status {response.status_code})")
                    
            except Exception as e:
                print(f"    ❌ Proxy error: {str(e)[:50]}")
                continue
            
            time.sleep(random.uniform(2, 5))
        
        print(f"    📊 Proxy scraper found {len(all_jobs)} jobs")
        return all_jobs


class AdzunaAPIScraper:
    """METHOD 4: LAST RESORT - Adzuna API"""
    
    def __init__(self):
        self.app_id = ADZUNA_APP_ID
        self.api_key = ADZUNA_API_KEY
    
    def _human_delay(self, min_sec=2, max_sec=5):
        delay = random.uniform(min_sec, max_sec)
        print(f"    ⏰ API delay: {delay:.1f}s")
        time.sleep(delay)
    
    def _get_country_code(self, location):
        location_lower = location.lower()
        if any(k in location_lower for k in ['india', 'bangalore', 'mumbai', 'delhi', 'chennai']):
            return 'in'
        elif any(k in location_lower for k in ['us', 'usa', 'new york']):
            return 'us'
        elif any(k in location_lower for k in ['uk', 'london']):
            return 'gb'
        return 'in'
    
    def search(self, keyword, location, results_wanted=10, existing_urls=None):
        print(f"\n🚀 METHOD 4: Adzuna API (LAST RESORT)")
        
        country_code = self._get_country_code(location)
        url = f"https://api.adzuna.com/v1/api/jobs/{country_code}/search/1"
        
        params = {
            'app_id': self.app_id,
            'app_key': self.api_key,
            'what': keyword,
            'where': location,
            'results_per_page': results_wanted,
        }
        
        self._human_delay(2, 4)
        
        try:
            session = requests.Session()
            session.headers.update({'Accept': 'application/json'})
            
            response = session.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                jobs = []
                
                for result in data.get('results', []):
                    location_obj = result.get('location', {})
                    company_obj = result.get('company', {})
                    
                    job = {
                        'title': result.get('title', 'N/A')[:150],
                        'company': company_obj.get('display_name', 'Unknown')[:100],
                        'location': location_obj.get('display_name', location)[:100],
                        'job_url': result.get('redirect_url', '#'),
                        'source': 'indeed_adzuna'
                    }
                    
                    if not existing_urls or job['job_url'] not in existing_urls:
                        jobs.append(job)
                
                print(f"    ✅ Adzuna API returned {len(jobs)} jobs")
                return jobs
            else:
                print(f"    ❌ Adzuna API error: {response.status_code}")
                return []
                
        except Exception as e:
            print(f"    ❌ Adzuna API exception: {e}")
            return []


class IndeedScraper:
    """MASTER SCRAPER - Multi-Fallback System"""
    
    def __init__(self, country="in", headless=False):
        self.country = country
        self.headless = headless
        
        # Initialize all scrapers with unique names (NO circular reference)
        self.basic_scraper = BasicIndeedScraper(country, headless)
        self.advanced_scraper = AdvancedIndeedScraper(country, headless)
        self.proxy_scraper = ProxyRotatorScraper()
        self.adzuna_scraper = AdzunaAPIScraper()
        
        self.all_jobs = []
        self.used_methods = []
    
    def _long_delay_between_methods(self, method_name):
        delay = random.uniform(20, 40)
        print(f"\n⏰ Switching from {method_name} to next method. Waiting {delay:.1f} seconds...")
        time.sleep(delay)
    
    def search(self, keyword, location, results_wanted=10, max_pages=3, existing_urls=None):
        print(f"\n{'='*70}")
        print(f"🔍 INDEED MULTI-FALLBACK SCRAPER")
        print(f"   Keyword: {keyword}")
        print(f"   Location: {location}")
        print(f"   Target: {results_wanted} jobs")
        print(f"   Hierarchy: Basic → Advanced → Proxy → Adzuna API")
        print(f"{'='*70}")
        
        if existing_urls is None:
            existing_urls = set()
        
        # METHOD 1: Basic scraper
        jobs = self.basic_scraper.search(keyword, location, results_wanted, max_pages, existing_urls)
        self.all_jobs.extend(jobs)
        self.used_methods.append("Basic Scraper")
        
        for job in jobs:
            existing_urls.add(job['job_url'])
        
        if len(self.all_jobs) >= results_wanted:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Basic Scraper")
            return self.all_jobs[:results_wanted]
        
        self._long_delay_between_methods("Basic Scraper")
        
        # METHOD 2: Advanced scraper
        jobs = self.advanced_scraper.search(keyword, location, results_wanted - len(self.all_jobs), max_pages, existing_urls)
        self.all_jobs.extend(jobs)
        self.used_methods.append("Advanced Scraper")
        
        for job in jobs:
            existing_urls.add(job['job_url'])
        
        if len(self.all_jobs) >= results_wanted:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Advanced Scraper")
            return self.all_jobs[:results_wanted]
        
        self._long_delay_between_methods("Advanced Scraper")
        
        # METHOD 3: Proxy scraper
        jobs = self.proxy_scraper.search(keyword, location, results_wanted - len(self.all_jobs), existing_urls)
        self.all_jobs.extend(jobs)
        self.used_methods.append("Proxy Scraper")
        
        for job in jobs:
            existing_urls.add(job['job_url'])
        
        if len(self.all_jobs) >= results_wanted:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Proxy Scraper")
            return self.all_jobs[:results_wanted]
        
        self._long_delay_between_methods("Proxy Scraper")
        
        # METHOD 4: Adzuna API (LAST RESORT)
        jobs = self.adzuna_scraper.search(keyword, location, results_wanted - len(self.all_jobs), existing_urls)
        self.all_jobs.extend(jobs)
        self.used_methods.append("Adzuna API")
        
        # Final summary
        print(f"\n{'='*70}")
        print(f"📊 FINAL RESULTS")
        print(f"   Total jobs found: {len(self.all_jobs)}")
        print(f"   Methods used: {' → '.join(self.used_methods)}")
        if len(self.all_jobs) < results_wanted:
            print(f"   ⚠️ Could only find {len(self.all_jobs)} out of {results_wanted} requested jobs")
        print(f"{'='*70}")
        
        return self.all_jobs[:results_wanted]
    
    def close(self):
        pass


# For compatibility with app.py
SimpleIndeedScraper = IndeedScraper


# Test
if __name__ == "__main__":
    scraper = IndeedScraper(country="in")
    jobs = scraper.search("python developer", "Bangalore", 5)
    
    print("\n📋 JOB LIST:")
    for i, job in enumerate(jobs, 1):
        print(f"{i}. {job['title']}")
        print(f"   Company: {job['company']}")
        print(f"   Location: {job['location']}")
        print(f"   URL: {job['job_url']}\n")
    
    scraper.close()