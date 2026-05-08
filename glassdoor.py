"""
Glassdoor Job Scraper - Multi-Fallback System
Hierarchy: Basic → Advanced → Proxy → Adzuna API
All methods include anti-detection measures
"""

import os
import re
import time
import random
import json
import requests
from datetime import datetime
from urllib.parse import quote
from bs4 import BeautifulSoup

# Selenium imports
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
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


class BasicGlassdoorScraper:
    """METHOD 1: Basic Selenium scraper for Glassdoor"""
    
    def __init__(self, headless=False):
        self.headless = headless
        self.base_url = "https://www.glassdoor.co.in"
        self.user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
    def _random_delay(self, min_seconds=4, max_seconds=10):
        """Human-like delay using gamma distribution"""
        delay = random.gauss((min_seconds + max_seconds) / 2, 1.5)
        delay = max(min_seconds, min(max_seconds, delay))
        print(f"    ⏰ Pause: {delay:.1f}s")
        time.sleep(delay)
    
    def _create_driver(self):
        """Create Chrome driver with basic anti-detection"""
        options = Options()
        
        # Use consistent profile
        profile_dir = os.path.join(os.getcwd(), "glassdoor_profile_basic")
        options.add_argument(f"user-data-dir={profile_dir}")
        
        # Window size (realistic)
        options.add_argument("--window-size=1920,1080")
        
        # Consistent user agent
        options.add_argument(f"user-agent={self.user_agent}")
        
        # Anti-detection (subtle, not overdone)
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
        
        # Minimal CDP commands
        driver.execute_cdp_cmd('Network.setUserAgentOverride', {"userAgent": self.user_agent})
        
        return driver
    
    def _human_type(self, element, text):
        """Type text like a human with random delays"""
        element.click()
        element.clear()
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.08, 0.25))
        self._random_delay(0.5, 1.0)
    
    def _random_mouse_move(self, driver):
        """Random mouse movement to appear human"""
        try:
            action = ActionChains(driver)
            action.move_by_offset(random.randint(-50, 50), random.randint(-30, 30))
            action.perform()
        except:
            pass
    
    def _scroll_slowly(self, driver, times=3):
        """Slow, human-like scrolling"""
        for i in range(times):
            scroll_amount = random.randint(300, 700)
            driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
            self._random_delay(0.5, 1.5)
    
    def _handle_popups(self, driver):
        """Handle various popups and modals slowly"""
        popup_selectors = [
            "//button[@aria-label='Close']",
            "//button[contains(text(), 'Dismiss')]",
            "//button[contains(text(), 'No thanks')]",
            "//button[contains(text(), 'Close')]",
            "//button[@data-test='modal-close']",
            "//button[contains(text(), 'Later')]"
        ]
        
        for selector in popup_selectors:
            try:
                btn = driver.find_element(By.XPATH, selector)
                if btn and btn.is_displayed() and btn.is_enabled():
                    self._random_mouse_move(driver)
                    self._random_delay(0.3, 0.8)
                    btn.click()
                    print(f"      ✅ Closed popup")
                    self._random_delay(0.5, 1)
            except:
                pass
        
        # Handle cookie consent
        try:
            cookie_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Accept')]")
            if cookie_btn and cookie_btn.is_displayed():
                self._random_mouse_move(driver)
                self._random_delay(0.5, 1)
                cookie_btn.click()
                print(f"      ✅ Accepted cookies")
        except:
            pass
    
    def _is_blocked(self, driver):
        """Check if blocked by captcha"""
        try:
            page_source = driver.page_source.lower()
            block_signals = ['captcha', 'verify you are human', 'access denied', 'unusual traffic']
            return any(signal in page_source for signal in block_signals)
        except:
            return True
    
    def search_jobs(self, keyword, location, max_jobs=10):
        """Search Glassdoor and scrape jobs"""
        print(f"\n🚀 METHOD 1: BasicGlassdoorScraper (Selenium)")
        
        driver = self._create_driver()
        all_jobs = []
        seen_urls = set()
        
        try:
            # Initial delay
            self._random_delay(4, 8)
            
            # Navigate to Glassdoor
            print(f"    🌐 Navigating to Glassdoor...")
            driver.get(self.base_url)
            self._random_delay(5, 8)
            
            # Handle popups
            self._handle_popups(driver)
            
            # Check for block
            if self._is_blocked(driver):
                print("    🚨 Block detected! Moving to next method.")
                return []
            
            # Find and fill search fields
            print(f"    🔍 Searching for '{keyword}' in '{location}'...")
            
            # Job title input
            keyword_input = None
            keyword_selectors = [
                "input[name='sc.keyword']",
                "input[placeholder*='job title']",
                "input[aria-label*='Job Title']",
                "input[data-test='search-bar-job-title']"
            ]
            
            for selector in keyword_selectors:
                try:
                    keyword_input = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                    )
                    if keyword_input:
                        break
                except:
                    continue
            
            if keyword_input:
                self._random_mouse_move(driver)
                self._human_type(keyword_input, keyword)
            else:
                print("    ❌ Could not find keyword input")
                return []
            
            # Location input
            location_input = None
            location_selectors = [
                "input[name='sc.location']",
                "input[placeholder*='location']",
                "input[aria-label*='Location']",
                "input[data-test='search-bar-location']"
            ]
            
            for selector in location_selectors:
                try:
                    location_input = WebDriverWait(driver, 5).until(
                        EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                    )
                    if location_input:
                        break
                except:
                    continue
            
            if location_input:
                self._random_mouse_move(driver)
                self._human_type(location_input, location)
                self._random_delay(2, 3)
                
                # Select suggestion
                location_input.send_keys(Keys.ARROW_DOWN)
                self._random_delay(0.5, 1)
                location_input.send_keys(Keys.ENTER)
                self._random_delay(1, 2)
            else:
                print("    ❌ Could not find location input")
                return []
            
            # Click search button
            search_btn = None
            btn_selectors = [
                "button[type='submit']",
                "button[data-test='search-button']",
                "//button[contains(text(), 'Search')]"
            ]
            
            for selector in btn_selectors:
                try:
                    if selector.startswith("//"):
                        search_btn = WebDriverWait(driver, 3).until(
                            EC.element_to_be_clickable((By.XPATH, selector))
                        )
                    else:
                        search_btn = WebDriverWait(driver, 3).until(
                            EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                        )
                    if search_btn:
                        break
                except:
                    continue
            
            if search_btn:
                self._random_mouse_move(driver)
                self._random_delay(0.5, 1)
                search_btn.click()
            else:
                keyword_input.send_keys(Keys.RETURN)
            
            # Wait for results
            print(f"    ⏳ Waiting for results...")
            self._random_delay(8, 12)
            
            # Handle any popups
            self._handle_popups(driver)
            
            # Check for block after search
            if self._is_blocked(driver):
                print("    🚨 Block detected after search!")
                return []
            
            # Scroll to load more jobs
            self._scroll_slowly(driver, 4)
            
            # Find job cards
            print(f"    📋 Looking for job listings...")
            job_cards = []
            selectors = [
                "li[data-test='job-listing']",
                "div[class*='JobCard']",
                "article",
                "div[class*='job-card']",
                "[data-test='job-card']"
            ]
            
            for selector in selectors:
                try:
                    cards = WebDriverWait(driver, 10).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, selector))
                    )
                    if cards:
                        job_cards = cards
                        print(f"    ✅ Found {len(job_cards)} job cards")
                        break
                except:
                    continue
            
            if not job_cards:
                print("    ⚠️ No job cards found")
                return []
            
            # Extract jobs slowly
            for card in job_cards[:max_jobs * 2]:
                if len(all_jobs) >= max_jobs:
                    break
                
                try:
                    # Extract title
                    title = "N/A"
                    title_selectors = [
                        "[data-test='job-title']",
                        "a[class*='job-title']",
                        "h3",
                        "a[class*='title']"
                    ]
                    for selector in title_selectors:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, selector)
                            title = elem.text.strip()
                            if title and len(title) > 2:
                                break
                        except:
                            continue
                    
                    if title == "N/A" or len(title) < 3:
                        continue
                    
                    # Extract company
                    company = "Unknown"
                    company_selectors = [
                        "[data-test='employer-name']",
                        "div[class*='company']",
                        "span[class*='employer']",
                        "div[class*='Company']"
                    ]
                    for selector in company_selectors:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, selector)
                            company = elem.text.strip()
                            if company:
                                break
                        except:
                            continue
                    
                    # Extract location
                    loc = location
                    location_selectors = [
                        "[data-test='location']",
                        "div[class*='location']",
                        "span[class*='loc']"
                    ]
                    for selector in location_selectors:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, selector)
                            loc = elem.text.strip()
                            if loc:
                                break
                        except:
                            continue
                    
                    # Extract URL
                    job_url = ""
                    try:
                        link_elem = card.find_element(By.CSS_SELECTOR, "a[href*='/job/']")
                        job_url = link_elem.get_attribute("href")
                        if job_url and not job_url.startswith("http"):
                            job_url = self.base_url + job_url
                    except:
                        pass
                    
                    if job_url and job_url not in seen_urls:
                        seen_urls.add(job_url)
                        all_jobs.append({
                            'title': title[:150],
                            'company': company[:100],
                            'location': loc[:100],
                            'job_url': job_url,
                            'source': 'glassdoor_basic'
                        })
                        print(f"      ✅ {title[:50]} - {company[:30]}")
                    
                    # Delay between jobs
                    self._random_delay(0.5, 1.5)
                    
                except Exception:
                    continue
            
            print(f"    📊 Basic scraper found {len(all_jobs)} jobs")
            return all_jobs
            
        except Exception as e:
            print(f"    ❌ Basic scraper error: {e}")
            return []
        finally:
            driver.quit()


class AdvancedGlassdoorScraper:
    """METHOD 2: Advanced Selenium scraper with enhanced anti-detection"""
    
    def __init__(self, headless=False):
        self.headless = headless
        self.base_url = "https://www.glassdoor.co.in"
        
        self.session_data = {
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'viewport': (1920, 1080),
            'platform': 'Windows',
            'languages': ['en-US', 'en']
        }
    
    def _human_delay(self, min_sec=5, max_sec=12):
        """Longer, more natural delays"""
        delay = random.gauss((min_sec + max_sec) / 2, 2)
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
        profile_dir = os.path.join(os.getcwd(), "glassdoor_profile_advanced")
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
    
    def search_jobs(self, keyword, location, max_jobs=10):
        """Advanced search with better human simulation"""
        print(f"\n🚀 METHOD 2: AdvancedGlassdoorScraper")
        
        driver = self._create_driver()
        all_jobs = []
        seen_urls = set()
        
        try:
            self._human_delay(4, 8)
            driver.get(self.base_url)
            self._human_delay(5, 10)
            
            # Search for jobs
            search_url = f"{self.base_url}/Job/jobs.htm?sc.keyword={quote(keyword)}&sc.location={quote(location)}"
            driver.get(search_url)
            self._human_delay(8, 12)
            
            self._human_like_scroll(driver)
            
            # Find job cards
            job_cards = []
            selectors = [
                "li[data-test='job-listing']",
                "div[class*='JobCard']"
            ]
            
            for selector in selectors:
                try:
                    cards = WebDriverWait(driver, 10).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, selector))
                    )
                    if cards:
                        job_cards = cards
                        break
                except:
                    continue
            
            if not job_cards:
                return []
            
            for card in job_cards[:max_jobs]:
                try:
                    title = "N/A"
                    for sel in ["[data-test='job-title']", "a[class*='job-title']"]:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, sel)
                            title = elem.text.strip()
                            if title:
                                break
                        except:
                            continue
                    
                    if title == "N/A":
                        continue
                    
                    company = "Unknown"
                    for sel in ["[data-test='employer-name']", "div[class*='company']"]:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, sel)
                            company = elem.text.strip()
                            if company:
                                break
                        except:
                            continue
                    
                    loc = location
                    for sel in ["[data-test='location']", "div[class*='location']"]:
                        try:
                            elem = card.find_element(By.CSS_SELECTOR, sel)
                            loc = elem.text.strip()
                            if loc:
                                break
                        except:
                            continue
                    
                    job_url = ""
                    try:
                        link_elem = card.find_element(By.CSS_SELECTOR, "a[href*='/job/']")
                        job_url = link_elem.get_attribute("href")
                    except:
                        pass
                    
                    if job_url and job_url not in seen_urls:
                        seen_urls.add(job_url)
                        all_jobs.append({
                            'title': title[:150],
                            'company': company[:100],
                            'location': loc[:100],
                            'job_url': job_url,
                            'source': 'glassdoor_advanced'
                        })
                        print(f"      ✅ {title[:50]} - {company[:30]}")
                    
                    self._human_delay(0.5, 1.5)
                    
                except Exception:
                    continue
            
            return all_jobs
            
        except Exception as e:
            print(f"    ❌ Advanced scraper error: {e}")
            return []
        finally:
            driver.quit()


class ProxyRotatorScraper:
    """METHOD 3: Proxy-based scraping using working_proxies.json"""
    
    def __init__(self):
        self.session = self._create_session()
        self.proxies = self._load_proxies()
    
    def _create_session(self):
        session = requests.Session()
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        })
        return session
    
    def _load_proxies(self):
        try:
            with open("working_proxies.json", "r", encoding="utf-8-sig") as f:
                proxies = json.load(f)
            print(f"    ✅ Loaded {len(proxies)} proxies")
            return proxies
        except:
            return []
    
    def _human_delay(self, min_sec=5, max_sec=10):
        delay = random.uniform(min_sec, max_sec)
        print(f"    ⏰ Proxy delay: {delay:.1f}s")
        time.sleep(delay)
    
    def _parse_jobs_from_html(self, html, default_location, max_jobs):
        jobs = []
        seen_urls = set()
        
        if not html:
            return jobs
        
        soup = BeautifulSoup(html, 'html.parser')
        
        job_cards = soup.find_all('li', {'data-test': 'job-listing'})
        if not job_cards:
            job_cards = soup.find_all('div', {'class': re.compile(r'JobCard', re.I)})
        
        for card in job_cards[:max_jobs]:
            try:
                title_elem = card.find('a', {'data-test': 'job-title'}) or card.find('h3')
                if not title_elem:
                    continue
                
                title = title_elem.get_text(strip=True)
                job_url = title_elem.get('href', '')
                
                if job_url and not job_url.startswith('http'):
                    job_url = f"https://www.glassdoor.com{job_url}"
                
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)
                
                company_elem = card.find('div', {'data-test': 'employer-name'}) or \
                              card.find('div', {'class': re.compile(r'employer', re.I)})
                company = company_elem.get_text(strip=True) if company_elem else 'Unknown'
                
                location_elem = card.find('div', {'data-test': 'location'}) or \
                               card.find('div', {'class': re.compile(r'location', re.I)})
                location = location_elem.get_text(strip=True) if location_elem else default_location
                
                jobs.append({
                    'title': title[:150],
                    'company': company[:100],
                    'location': location[:100],
                    'job_url': job_url,
                    'source': 'glassdoor_proxy'
                })
            except:
                continue
        
        return jobs
    
    def search_jobs(self, keyword, location, max_jobs=10):
        print(f"\n🚀 METHOD 3: ProxyRotatorScraper")
        
        if not self.proxies:
            print("    ❌ No proxies available")
            return []
        
        all_jobs = []
        shuffled_proxies = self.proxies.copy()
        random.shuffle(shuffled_proxies)
        
        url = f"https://www.glassdoor.com/Job/jobs.htm?sc.keyword={quote(keyword)}&sc.location={quote(location)}"
        
        for proxy in shuffled_proxies[:10]:
            if len(all_jobs) >= max_jobs:
                break
            
            print(f"    🌐 Trying proxy: {proxy[:50]}...")
            
            try:
                proxy_url = proxy if proxy.startswith('http') else f"http://{proxy}"
                proxies = {"http": proxy_url, "https": proxy_url}
                
                self._human_delay(3, 6)
                response = self.session.get(url, proxies=proxies, timeout=30)
                
                if response.status_code == 200 and len(response.text) > 5000:
                    jobs = self._parse_jobs_from_html(response.text, location, max_jobs - len(all_jobs))
                    all_jobs.extend(jobs)
                    print(f"    📊 Found {len(jobs)} jobs with this proxy")
                    
                    if len(all_jobs) >= max_jobs:
                        break
                else:
                    print(f"    ❌ Proxy failed (status {response.status_code})")
            except Exception as e:
                print(f"    ❌ Proxy error: {str(e)[:50]}")
                continue
            
            time.sleep(random.uniform(2, 5))
        
        return all_jobs


class AdzunaAPIScraper:
    """METHOD 4: LAST RESORT - Adzuna API (same as Indeed)"""
    
    def __init__(self):
        self.app_id = ADZUNA_APP_ID
        self.api_key = ADZUNA_API_KEY
    
    def _get_country_code(self, location):
        location_lower = location.lower()
        if any(k in location_lower for k in ['india', 'bangalore', 'bengaluru', 'mumbai', 'delhi']):
            return 'in'
        return 'in'
    
    def search_jobs(self, keyword, location, max_jobs=10, existing_urls=None):
        print(f"\n🚀 METHOD 4: Adzuna API (LAST RESORT)")
        
        country_code = self._get_country_code(location)
        url = f"https://api.adzuna.com/v1/api/jobs/{country_code}/search/1"
        
        params = {
            'app_id': self.app_id,
            'app_key': self.api_key,
            'what': keyword,
            'where': location,
            'results_per_page': max_jobs,
        }
        
        time.sleep(random.uniform(2, 4))
        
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
                        'source': 'glassdoor_adzuna'
                    }
                    jobs.append(job)
                
                print(f"    ✅ Adzuna API returned {len(jobs)} jobs")
                return jobs
            else:
                print(f"    ❌ Adzuna API error: {response.status_code}")
                return []
        except Exception as e:
            print(f"    ❌ Adzuna API exception: {e}")
            return []


class GlassdoorScraper:
    """MASTER SCRAPER - Multi-Fallback System for Glassdoor"""
    
    def __init__(self, api_key=None, headless=True):
        self.api_key = api_key
        self.headless = headless
        
        # Initialize all scrapers
        self.basic_scraper = BasicGlassdoorScraper(headless)
        self.advanced_scraper = AdvancedGlassdoorScraper(headless)
        self.proxy_scraper = ProxyRotatorScraper()
        self.adzuna_scraper = AdzunaAPIScraper()
        
        self.all_jobs = []
        self.used_methods = []
    
    def _long_delay_between_methods(self, method_name):
        delay = random.uniform(20, 40)
        print(f"\n⏰ Switching from {method_name} to next method. Waiting {delay:.1f} seconds...")
        time.sleep(delay)
    
    def search_jobs(self, keyword, location, max_jobs=20):
        """
        Main search with multi-fallback system
        Hierarchy: Basic → Advanced → Proxy → Adzuna API
        """
        print(f"\n{'='*70}")
        print(f"🔍 GLASSDOOR MULTI-FALLBACK SCRAPER")
        print(f"   Keyword: {keyword}")
        print(f"   Location: {location}")
        print(f"   Target: {max_jobs} jobs")
        print(f"   Hierarchy: Basic → Advanced → Proxy → Adzuna API")
        print(f"{'='*70}")
        
        # METHOD 1: Basic Glassdoor Scraper
        jobs = self.basic_scraper.search_jobs(keyword, location, max_jobs)
        self.all_jobs.extend(jobs)
        self.used_methods.append("Basic Scraper")
        
        if len(self.all_jobs) >= max_jobs:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Basic Scraper")
            return self.all_jobs[:max_jobs]
        
        self._long_delay_between_methods("Basic Scraper")
        
        # METHOD 2: Advanced Glassdoor Scraper
        jobs = self.advanced_scraper.search_jobs(keyword, location, max_jobs - len(self.all_jobs))
        self.all_jobs.extend(jobs)
        self.used_methods.append("Advanced Scraper")
        
        if len(self.all_jobs) >= max_jobs:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Advanced Scraper")
            return self.all_jobs[:max_jobs]
        
        self._long_delay_between_methods("Advanced Scraper")
        
        # METHOD 3: Proxy Scraper
        jobs = self.proxy_scraper.search_jobs(keyword, location, max_jobs - len(self.all_jobs))
        self.all_jobs.extend(jobs)
        self.used_methods.append("Proxy Scraper")
        
        if len(self.all_jobs) >= max_jobs:
            print(f"\n✅ SUCCESS! Found {len(self.all_jobs)} jobs using Proxy Scraper")
            return self.all_jobs[:max_jobs]
        
        self._long_delay_between_methods("Proxy Scraper")
        
        # METHOD 4: Adzuna API (LAST RESORT)
        jobs = self.adzuna_scraper.search_jobs(keyword, location, max_jobs - len(self.all_jobs))
        self.all_jobs.extend(jobs)
        self.used_methods.append("Adzuna API")
        
        # Final summary
        print(f"\n{'='*70}")
        print(f"📊 FINAL RESULTS")
        print(f"   Total jobs found: {len(self.all_jobs)}")
        print(f"   Methods used: {' → '.join(self.used_methods)}")
        if len(self.all_jobs) < max_jobs:
            print(f"   ⚠️ Could only find {len(self.all_jobs)} out of {max_jobs} requested jobs")
        print(f"{'='*70}")
        
        return self.all_jobs[:max_jobs]
    
    def close(self):
        pass


# Test
if __name__ == "__main__":
    scraper = GlassdoorScraper(headless=False)
    jobs = scraper.search_jobs("Software Engineer", "Bangalore", 5)
    
    print("\n📋 JOB LIST:")
    for i, job in enumerate(jobs, 1):
        print(f"{i}. {job['title']}")
        print(f"   Company: {job['company']}")
        print(f"   Location: {job['location']}")
        print(f"   URL: {job['job_url']}\n")
    
    scraper.close()