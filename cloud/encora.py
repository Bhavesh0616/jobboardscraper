import csv
import time
from urllib.parse import quote
from dataclasses import dataclass
from typing import List, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager


BASE_URL = "https://careers.encora.com/search"


@dataclass
class Job:
    title: str
    location: str
    url: str


class EncoraScraper:

    def __init__(self, keyword: str, location: str, category: str, limit: int):
        self.keyword = keyword.strip() if keyword else ""
        self.location = location.strip() if location else "All Offices"
        self.category = category.strip() if category else "All Categories"
        self.limit = limit
        self.jobs: List[Job] = []

        self.driver = self._setup_driver()
        self.wait = WebDriverWait(self.driver, 30)

    def _setup_driver(self):
        options = Options()
        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )
        
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        
        return driver

    def build_url(self):
        keyword = quote(self.keyword) if self.keyword else ""
        return f"{BASE_URL}?keyword={keyword}"

    def apply_location_filter(self, target_location: str) -> bool:
        """
        Apply location filter by clicking "All Offices" dropdown and selecting the target location.
        Handles hierarchical dropdowns (e.g., Latin America > Brazil).
        """
        if not target_location or target_location.lower() == "all offices":
            return True

        print(f"📍 Applying location filter: {target_location}")
        
        # Capitalize first letter for exact matching (brazil -> Brazil)
        target_location_corrected = target_location.title()
        print(f"📍 Looking for: {target_location_corrected}")

        try:
            # STEP 1: Click "All Offices" dropdown
            all_offices = self.wait.until(
                EC.element_to_be_clickable((By.XPATH, "//*[normalize-space(text())='All Offices']"))
            )
            all_offices.click()
            time.sleep(2)

            # STEP 2: Find and click the target location using multiple strategies
            location_found = False
            
            # Strategy 1: Direct XPath with normalize-space
            try:
                location_elem = self.driver.find_element(By.XPATH, f"//*[normalize-space(text())='{target_location_corrected}']")
                if location_elem.is_displayed():
                    print(f"✅ Found '{target_location_corrected}' directly")
                    location_elem.click()
                    location_found = True
            except:
                pass
            
            # Strategy 2: Case-insensitive partial match (for nested items)
            if not location_found:
                try:
                    # Find all elements that might contain the location
                    all_items = self.driver.find_elements(By.XPATH, "//li | //div[@role='option'] | //div[@role='treeitem']")
                    for item in all_items:
                        text = item.text.strip()
                        if text and text.lower() == target_location.lower():
                            print(f"✅ Found '{text}'")
                            item.click()
                            location_found = True
                            break
                except:
                    pass
            
            # Strategy 3: Try to expand parent sections and search again
            if not location_found:
                # Common parent sections that might contain the location
                parent_sections = ["Latin America", "Asia Pacific", "Europe", "USA & Canada", "India Region"]
                for section in parent_sections:
                    try:
                        section_elem = self.driver.find_element(By.XPATH, f"//*[normalize-space(text())='{section}']")
                        if section_elem.is_displayed():
                            print(f"📍 Expanding '{section}' section...")
                            section_elem.click()
                            time.sleep(1)
                            
                            # Now try to find the location again
                            try:
                                location_elem = self.driver.find_element(By.XPATH, f"//*[normalize-space(text())='{target_location_corrected}']")
                                if location_elem.is_displayed():
                                    print(f"✅ Found '{target_location_corrected}' in {section}")
                                    location_elem.click()
                                    location_found = True
                                    break
                            except:
                                pass
                    except:
                        pass
            
            if location_found:
                time.sleep(2)
                print(f"✅ Location filter '{target_location_corrected}' applied")
                
                # Close dropdown by clicking outside
                self.driver.find_element(By.TAG_NAME, "body").click()
                time.sleep(1)
                return True
            else:
                print(f"❌ '{target_location}' not found in dropdown")
                print("Available locations in dropdown:")
                # Print available locations for debugging
                try:
                    all_items = self.driver.find_elements(By.XPATH, "//li | //div[@role='option']")
                    available = []
                    for item in all_items:
                        text = item.text.strip()
                        if text and len(text) < 50 and text not in available:
                            available.append(text)
                    print(f"  {', '.join(available[:20])}")
                except:
                    pass
                return False

        except Exception as e:
            print(f"⚠️ Error applying location filter: {e}")
            return False

    def open_page(self):
        url = self.build_url()
        print("Opening:", url)

        self.driver.get(url)

        self.wait.until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        time.sleep(3)

        # Apply location filter if specified
        if self.location and self.location.lower() != "all offices":
            success = self.apply_location_filter(self.location)
            if not success:
                print(f"⚠️ Could not apply location filter for '{self.location}'. No jobs will be scraped.")
                return False
            time.sleep(2)

        # Wait for job cards to load
        try:
            self.wait.until(
                EC.presence_of_element_located((By.CLASS_NAME, "card-job"))
            )
            print("Page loaded successfully.")
            return True
        except:
            print("No jobs found for this location.")
            return False

    def scroll_until_limit(self):
        print("\nScrolling to load jobs...\n")

        previous_count = 0
        no_change_count = 0

        while True:
            job_cards = self.driver.find_elements(By.CLASS_NAME, "card-job")
            current_count = len(job_cards)

            print("Currently visible jobs:", current_count)

            if current_count >= self.limit:
                print("Target reached.")
                break

            if current_count == previous_count:
                no_change_count += 1
                if no_change_count >= 3:
                    print("No more jobs available.")
                    break
            else:
                no_change_count = 0

            previous_count = current_count

            self.driver.execute_script(
                "window.scrollTo(0, document.body.scrollHeight);"
            )
            time.sleep(3)

    def scrape_jobs(self):
        self.scroll_until_limit()

        job_cards = self.driver.find_elements(By.CLASS_NAME, "card-job")

        for card in job_cards[:self.limit]:
            try:
                title = card.find_element(By.CLASS_NAME, "text-purple").text.strip()
                
                # Try multiple selectors for location
                location_text = "Not Found"
                try:
                    location_text = card.find_element(By.CLASS_NAME, "font-weight-700").text.strip()
                except:
                    try:
                        location_text = card.find_element(By.CSS_SELECTOR, "[class*='location']").text.strip()
                    except:
                        pass

                partial_url = card.find_element(By.CLASS_NAME, "arrow-right").get_attribute("href")

                if partial_url.startswith("/"):
                    url = "https://careers.encora.com" + partial_url
                else:
                    url = partial_url

                self.jobs.append(Job(title, location_text, url))
                print(f"✔ Scraped: {title} - {location_text}")

            except Exception as e:
                print(f"⚠️ Skipping job: {e}")

        print(f"\n📊 Total jobs scraped: {len(self.jobs)}")

    def save_csv(self, filename="encora_jobs.csv"):
        if not self.jobs:
            print("No jobs to save.")
            return

        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Job Title", "Location", "Job URL"])

            for job in self.jobs:
                writer.writerow([job.title, job.location, job.url])

        print(f"\n✅ Saved {len(self.jobs)} jobs to {filename}")

    def close(self):
        self.driver.quit()


if __name__ == "__main__":
    print("\n📍 Location examples: Bangalore, Pune, Brazil, Mexico, London, etc.\n")

    keyword = input("Enter job title (optional): ")
    location = input("Enter location (optional, default All Offices): ")
    category = input("Enter category (optional, default All Categories): ")
    limit = int(input("How many jobs to scrape?: "))

    scraper = EncoraScraper(keyword, location, category, limit)
    
    if scraper.open_page():
        scraper.scrape_jobs()
        scraper.save_csv()
    else:
        print("❌ Failed to load page or apply filters")
    
    scraper.close()