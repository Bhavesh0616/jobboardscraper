import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import re


class EPAMScraper:

    def __init__(self, keyword, location, limit):
        self.keyword = keyword
        self.location = location
        self.limit = int(limit)
        self.base_url = "https://careers.epam.com/en/jobs"
        self.driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))
        self.wait = WebDriverWait(self.driver, 15)
        self.data = []

    def build_search_url(self):
        # India country ID
        country_id = "4060741400035606931"
        
        # City mapping for EPAM
        city_mapping = {
            "bangalore": "4060741400041705330",
            "bengaluru": "4060741400041705330",
            "mumbai": "4060741400041705420",
            "pune": "4060741400041705410",
            "hyderabad": "4060741400041705390",
            "chennai": "4060741400041705380",
            "noida": "4060741400041705430",
            "gurgaon": "4060741400041705440",
        }
        
        city_id = city_mapping.get(self.location.lower(), "")
        
        if city_id:
            return f"{self.base_url}?country={country_id}&city={city_id}&search={self.keyword}"
        else:
            return f"{self.base_url}?country={country_id}&search={self.keyword}"

    def check_keyword_in_title(self, title, keyword):
        """Check if the keyword appears in the job title"""
        if not keyword or not title:
            return True
        
        title_lower = title.lower()
        keyword_lower = keyword.lower().strip()
        
        # Split keyword into words (e.g., "ai engineer" -> ["ai", "engineer"])
        keyword_words = keyword_lower.split()
        
        if len(keyword_words) == 1:
            # Single word keyword - check if it appears as a whole word
            return re.search(r'\b' + re.escape(keyword_lower) + r'\b', title_lower) is not None
        else:
            # Multiple word keyword - check if ALL words appear in title
            # This ensures "AI Engineer" matches only jobs with both "AI" AND "Engineer"
            all_words_present = all(word in title_lower for word in keyword_words)
            return all_words_present

    def extract_location_from_card(self, card_text):
        """Extract location from card text"""
        location_patterns = [
            r'(Bengaluru,\s*India)',
            r'(Bangalore,\s*India)',
            r'(BENGALURU)',
            r'(Bengaluru)',
            r'(Bangalore)',
            r'(Mumbai,\s*India)',
            r'(Pune,\s*India)',
            r'(Hyderabad,\s*India)',
            r'(Chennai,\s*India)',
            r'(Noida,\s*India)',
            r'(Gurgaon,\s*India)',
        ]
        
        for pattern in location_patterns:
            match = re.search(pattern, card_text, re.IGNORECASE)
            if match:
                return match.group(1)
        
        return None

    def extract_location_from_detail_page(self):
        """Extract location from job detail page"""
        try:
            location_selectors = [
                "//div[contains(@class, 'location')]",
                "//span[contains(@class, 'location')]",
                "//div[contains(text(), 'Office')]",
                "//div[contains(text(), 'OFFICE')]",
                "//div[contains(@class, 'workplace')]",
                "//div[contains(@class, 'job-location')]",
            ]
            
            for selector in location_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    for elem in elements:
                        text = elem.text.strip()
                        if text and ('Bengaluru' in text or 'Bangalore' in text or 
                                   'Mumbai' in text or 'Pune' in text or 
                                   'Hyderabad' in text or 'Chennai' in text):
                            return text
                except:
                    continue
            
            page_text = self.driver.find_element(By.TAG_NAME, "body").text
            
            location_patterns = [
                r'(Bengaluru,\s*India)',
                r'(Bangalore,\s*India)',
                r'(Mumbai,\s*India)',
                r'(Pune,\s*India)',
                r'(Hyderabad,\s*India)',
                r'(Chennai,\s*India)',
                r'(Noida,\s*India)',
            ]
            
            for pattern in location_patterns:
                match = re.search(pattern, page_text, re.IGNORECASE)
                if match:
                    return match.group(1)
            
            return "Not Found"
            
        except Exception as e:
            print(f"Error extracting location from detail page: {e}")
            return "Not Found"

    def collect_job_links(self):
        collected_links = []
        page = 1
        max_pages = 20  # Limit to 20 pages to avoid infinite loops

        print(f"🔍 EPAM: Searching for jobs with '{self.keyword}' in title only")

        while len(collected_links) < self.limit and page <= max_pages:
            search_url = self.build_search_url() + f"&page={page}"
            print(f"📄 Opening Page {page}: {search_url}")

            self.driver.get(search_url)
            time.sleep(4)

            # Scroll to load more jobs
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)

            # Find job links
            jobs = self.driver.find_elements(
                By.XPATH,
                "//a[contains(@href,'/en/vacancy/')]"
            )

            if not jobs:
                print(f"❌ No more jobs found on page {page}")
                break

            page_jobs_collected = 0
            for job in jobs:
                if len(collected_links) >= self.limit:
                    break
                
                link = job.get_attribute("href")
                if not link or link in collected_links:
                    continue
                
                # Get the job title from the link text or nearby element
                job_title = job.text.strip()
                
                # If the link doesn't have text, try to get from parent
                if not job_title:
                    try:
                        parent = job.find_element(By.XPATH, "..")
                        job_title = parent.text.strip()
                    except:
                        job_title = ""
                
                # CRITICAL: Check if keyword is in job title
                if self.check_keyword_in_title(job_title, self.keyword):
                    collected_links.append(link)
                    page_jobs_collected += 1
                    print(f"   ✅ MATCH: {job_title[:60]}...")
                else:
                    print(f"   ❌ SKIPPED (no '{self.keyword}' in title): {job_title[:40]}...")

            print(f"📊 Page {page}: Found {page_jobs_collected} matching jobs (Total: {len(collected_links)}/{self.limit})")
            
            # If no jobs matched on this page, continue to next page (there might be matches on later pages)
            page += 1

            # Add small delay between pages
            time.sleep(2)

        print(f"✅ Total Links Collected: {len(collected_links)}")
        
        if len(collected_links) == 0:
            print(f"⚠️ No jobs found with '{self.keyword}' in the title. Try a different keyword.")
        
        return collected_links[:self.limit]

    def scrape_details(self, links):
        if not links:
            print("❌ No links to scrape. Exiting.")
            return
            
        for idx, link in enumerate(links):
            print(f"\n📌 Processing job {idx+1}/{len(links)}: {link}")
            
            self.driver.get(link)

            try:
                self.wait.until(
                    EC.presence_of_element_located((By.TAG_NAME, "h1"))
                )
            except:
                print(f"⚠️ Timeout loading page: {link}")
                continue

            time.sleep(2)

            # Extract job title
            try:
                job_title = self.driver.find_element(By.TAG_NAME, "h1").text.strip()
            except:
                job_title = "Not Found"
            
            job_url = self.driver.current_url

            # Extract location - try multiple methods
            location = None
            
            # Method 1: Check URL for city parameter
            if 'city=' in job_url:
                city_match = re.search(r'city=([^&]+)', job_url)
                if city_match:
                    city_code = city_match.group(1)
                    city_mapping_reverse = {
                        "4060741400041705330": "Bengaluru, India",
                        "4060741400041705420": "Mumbai, India",
                        "4060741400041705410": "Pune, India",
                        "4060741400041705390": "Hyderabad, India",
                        "4060741400041705380": "Chennai, India",
                        "4060741400041705430": "Noida, India",
                        "4060741400041705440": "Gurgaon, India",
                    }
                    if city_code in city_mapping_reverse:
                        location = city_mapping_reverse[city_code]
            
            # Method 2: Extract from page text
            if not location:
                page_text = self.driver.find_element(By.TAG_NAME, "body").text
                
                location_patterns = [
                    r'(Bengaluru,\s*India)',
                    r'(Bangalore,\s*India)',
                    r'(Mumbai,\s*India)',
                    r'(Pune,\s*India)',
                    r'(Hyderabad,\s*India)',
                    r'(Chennai,\s*India)',
                    r'(Noida,\s*India)',
                    r'(Gurgaon,\s*India)',
                ]
                
                for pattern in location_patterns:
                    match = re.search(pattern, page_text, re.IGNORECASE)
                    if match:
                        location = match.group(1)
                        break
            
            # Method 3: Look for Office location
            if not location:
                try:
                    office_elements = self.driver.find_elements(
                        By.XPATH,
                        "//div[contains(text(), 'Office') or contains(text(), 'OFFICE')]"
                    )
                    for elem in office_elements:
                        text = elem.text
                        if 'Bengaluru' in text or 'Bangalore' in text:
                            location = "Bengaluru, India"
                            break
                        elif 'Mumbai' in text:
                            location = "Mumbai, India"
                            break
                        elif 'Pune' in text:
                            location = "Pune, India"
                            break
                except:
                    pass
            
            # Method 4: Check if job is remote
            if not location:
                page_text_lower = page_text.lower() if 'page_text' in dir() else ""
                if 'remote' in page_text_lower or 'work from home' in page_text_lower:
                    location = "Remote"
            
            # Final fallback
            if not location:
                location = "Not Found"

            self.data.append({
                "Job Title": job_title,
                "Location": location,
                "Job URL": job_url
            })

            print(f"⚡ Scraped ({idx+1}): {job_title}")
            print(f"   📍 Location: {location}")

    def save(self):
        if self.data:
            df = pd.DataFrame(self.data)
            df.to_csv("epam_jobs.csv", index=False)
            print(f"✅ Data saved to epam_jobs.csv ({len(self.data)} jobs)")
        else:
            print("❌ No jobs scraped")

    def close(self):
        self.driver.quit()


if __name__ == "__main__":
    keyword = input("Enter Job Title (keyword): ")
    location = input("Enter Location (example: Bangalore): ")
    limit = input("How many jobs do you need?: ")

    scraper = EPAMScraper(keyword, location, limit)

    links = scraper.collect_job_links()
    if links:
        scraper.scrape_details(links)
    else:
        print("⚠️ No matching jobs found. Try a different keyword.")
    scraper.save()
    scraper.close()