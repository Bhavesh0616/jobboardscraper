import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import os
import sys

class QuestGlobalScraper:

    def __init__(self, keyword, location, limit):
        self.keyword = keyword
        self.location = location  # Add location parameter
        self.limit = int(limit)
        self.base_url = "https://careers.quest-global.com/global/en/search-results"
        
        # Setup Chrome options
        chrome_options = Options()
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--disable-notifications")
        chrome_options.add_argument("--disable-popup-blocking")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # Initialize driver with error handling
        self.driver = self._setup_driver(chrome_options)
        self.wait = WebDriverWait(self.driver, 15)
        self.data = []
    
    def _setup_driver(self, chrome_options):
        """Setup ChromeDriver with proper error handling"""
        
        try:
            print("🔧 Attempting to setup ChromeDriver...")
            
            # Try to install with specific version and OS type
            driver_path = ChromeDriverManager(
                version="latest",
                os_type="win64"
            ).install()
            
            print(f"✅ ChromeDriver installed at: {driver_path}")
            
            # Verify the file exists
            if os.path.exists(driver_path):
                service = Service(driver_path)
                driver = webdriver.Chrome(service=service, options=chrome_options)
                return driver
            else:
                raise Exception("Driver file not found after installation")
                
        except Exception as e:
            print(f"⚠️ WebDriver Manager failed: {e}")
            print("🔄 Trying system ChromeDriver...")
            
            try:
                driver = webdriver.Chrome(options=chrome_options)
                print("✅ Using system ChromeDriver")
                return driver
            except Exception as e2:
                print(f"⚠️ System ChromeDriver not found: {e2}")
                
                print("\n" + "="*60)
                print("❌ CHROMEDRIVER SETUP FAILED")
                print("="*60)
                print("\nPlease follow these steps manually:")
                print("1. Download ChromeDriver from: https://chromedriver.chromium.org/downloads")
                print("2. Make sure to download the version matching your Chrome browser")
                print("3. Extract and place chromedriver.exe in your script folder")
                print("="*60)
                
                sys.exit(1)

    def collect_job_links(self):
        job_links = []
        offset = 0
        page_size = 10

        while len(job_links) < self.limit:
            # Try to add location if the site supports it
            # Note: Quest Global might not have location parameter in URL
            # We'll use the keyword only and filter later
            page_url = f"{self.base_url}?keywords={self.keyword}&from={offset}&s=1"
            print(f"\n📄 Opening Page Offset: {offset}")
            print(f"🔗 URL: {page_url}")

            try:
                self.driver.get(page_url)
                time.sleep(4)
                
                # Wait for jobs to load
                try:
                    self.wait.until(
                        EC.presence_of_all_elements_located(
                            (By.CSS_SELECTOR, "a[href*='/job/']")
                        )
                    )
                except:
                    print("⏱️ Timeout waiting for jobs to load")
                    break

                jobs = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/job/']")
                
                if not jobs:
                    print("❌ No jobs found on this page")
                    break
                
                print(f"📊 Found {len(jobs)} job links on this page")
                
                for job in jobs:
                    link = job.get_attribute("href")
                    if link and link not in job_links:
                        job_links.append(link)
                        if len(job_links) >= self.limit:
                            break
                
                offset += page_size
                
            except Exception as e:
                print(f"⚠️ Error on page: {e}")
                break

        print(f"\n✅ Total Links Collected: {len(job_links)}")
        return job_links[:self.limit]

    def is_relevant_location(self, location_text):
        """Check if job location matches the desired location"""
        if not self.location or self.location.lower() == 'any':
            return True
        
        if not location_text or location_text == "Not Found":
            return False
        
        location_lower = location_text.lower()
        desired_lower = self.location.lower()
        
        # Check if desired location is in the job location
        return desired_lower in location_lower

    def scrape_details(self, links):
        print(f"\n📝 Scraping details for {len(links)} jobs...")
        print(f"🎯 Filtering for location: {self.location if self.location else 'Any location'}")
        
        relevant_jobs = 0
        skipped_jobs = 0
        
        for idx, link in enumerate(links):
            try:
                print(f"\n🔄 Processing job {idx+1}/{len(links)}")
                self.driver.get(link)
                
                try:
                    self.wait.until(
                        EC.presence_of_element_located((By.TAG_NAME, "h1"))
                    )
                except:
                    print(f"⚠️ Could not load job page: {link}")
                    continue
                
                # Job Title
                job_title = self.driver.find_element(By.TAG_NAME, "h1").text.strip()
                job_url = self.driver.current_url
                
                # Location extraction
                try:
                    # Try multiple location selectors
                    location_selectors = [
                        "//span[contains(text(), ',')]",
                        "//div[contains(text(), ',')]",
                        "//p[contains(text(), ',')]",
                        "//li[contains(text(), ',')]",
                        "//*[contains(@class, 'location')]"
                    ]
                    
                    location_text = "Not Found"
                    for selector in location_selectors:
                        elements = self.driver.find_elements(By.XPATH, selector)
                        for elem in elements:
                            text = elem.text.strip()
                            if ',' in text and len(text.split(',')) >= 2:
                                location_text = text
                                break
                        if location_text != "Not Found":
                            break
                            
                except:
                    location_text = "Not Found"
                
                # Filter by location if specified
                if self.location and self.location.lower() != 'any':
                    if not self.is_relevant_location(location_text):
                        print(f"   ⏭️ Skipped (Location mismatch): {job_title[:40]}... | Location: {location_text}")
                        skipped_jobs += 1
                        continue
                
                # Parse location components
                city = state = country = "Not Found"
                
                if location_text != "Not Found":
                    parts = [x.strip() for x in location_text.split(",")]
                    if len(parts) >= 3:
                        city = parts[0]
                        state = parts[1]
                        country = parts[2]
                    elif len(parts) == 2:
                        city = parts[0]
                        state = parts[1]
                
                self.data.append({
                    "Job Title": job_title,
                    "Country": country,
                    "State": state,
                    "City": city,
                    "Job URL": job_url,
                    "Raw Location": location_text
                })
                
                relevant_jobs += 1
                print(f"✅ Scraped ({relevant_jobs}): {job_title[:50]}... | Location: {location_text}")
                
                # Stop if we've collected enough relevant jobs
                if relevant_jobs >= self.limit:
                    print(f"\n🎯 Reached target of {self.limit} jobs!")
                    break
                
                # Small delay to be respectful
                time.sleep(1)
                
            except Exception as e:
                print(f"⚠️ Error scraping job {idx+1}: {e}")
                continue
        
        print(f"\n📊 Summary:")
        print(f"   ✅ Relevant jobs collected: {relevant_jobs}")
        print(f"   ⏭️  Skipped (wrong location): {skipped_jobs}")
        print(f"   ❌ Failed to scrape: {len(links) - relevant_jobs - skipped_jobs}")
        
        return self.data

    def save(self):
        if self.data:
            df = pd.DataFrame(self.data)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            location_str = self.location.replace(" ", "_") if self.location else "any"
            filename = f"quest_global_jobs_{self.keyword}_{location_str}_{timestamp}.csv"
            df.to_csv(filename, index=False, encoding='utf-8')
            print(f"\n💾 Data saved to {filename}")
            print(f"📊 Total jobs scraped: {len(self.data)}")
            
            # Show summary
            print(f"\n📋 Job Summary (First 5):")
            for i, job in enumerate(self.data[:5], 1):
                print(f"   {i}. {job['Job Title']}")
                print(f"      📍 {job['City']}, {job['State']}, {job['Country']}")
            if len(self.data) > 5:
                print(f"   ... and {len(self.data) - 5} more")
        else:
            print("❌ No jobs found matching your criteria")

    def close(self):
        if self.driver:
            self.driver.quit()
            print("\n🔒 Browser closed")

def main():
    """Main function to run the scraper"""
    print("\n" + "="*60)
    print("🚀 QUEST GLOBAL JOBS SCRAPER")
    print("="*60)
    
    try:
        keyword = input("\n🔍 Enter Job Title (keyword): ").strip()
        if not keyword:
            keyword = "software engineer"
            print(f"Using default: {keyword}")
        
        location = input("📍 Enter Location (e.g., 'Bangalore', 'Hyderabad', or 'any' for all): ").strip()
        if not location:
            location = "any"
            print(f"Using default: {location} (will not filter by location)")
        
        limit = input("📊 How many jobs do you need? (default 20): ").strip()
        if not limit:
            limit = "20"
        
        scraper = QuestGlobalScraper(keyword, location, limit)
        
        print(f"\n🎯 Searching for '{keyword}'")
        print(f"📍 Location filter: {location if location != 'any' else 'No location filter'}")
        print(f"🎯 Target: {limit} jobs")
        
        links = scraper.collect_job_links()
        
        if links:
            jobs = scraper.scrape_details(links)
            if jobs:
                scraper.save()
            else:
                print("\n❌ No jobs found matching your location criteria.")
                print("💡 Tip: Try setting location to 'any' to see all available jobs.")
        else:
            print("❌ No job links found. Try different keywords.")
        
        scraper.close()
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Interrupted by user")
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()