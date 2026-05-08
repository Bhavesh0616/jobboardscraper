import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


class QuestGlobalScraper:

    def __init__(
        self,
        keyword,
        location,
        limit,
        existing_urls=None
    ):
        self.keyword = keyword
        self.location = location
        self.limit = int(limit)
        self.base_url = "https://careers.quest-global.com/global/en/search-results"
        
        
        # Configure Chrome options
        chrome_options = Options()
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        self.driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=chrome_options
        )
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        self.data = []
        self.existing_urls = existing_urls or set()

    def click_js(self, element):
        """Click using JavaScript"""
        self.driver.execute_script("arguments[0].click();", element)

    def get_location_variants(self):

        variants = [self.location]

        if self.location.lower() == "bangalore":
            variants.append("bengaluru")

        elif self.location.lower() == "bengaluru":
            variants.append("bangalore")

        return variants

    def keyword_matches(self, text):

        text = text.lower()

        keyword_words = [
            word.strip().lower()
            for word in self.keyword.split()
            if len(word.strip()) > 2
        ]

        matched_words = sum(
            1 for word in keyword_words
            if word in text
        )

        required_matches = 1

        if len(keyword_words) >= 3:
            required_matches = 2

        return matched_words >= required_matches

    def scrape_jobs(self):
        """Main method to scrape jobs"""
        
        print(f"🔍 Starting search for '{self.keyword}' in '{self.location}'...")
        
        # Open the search page
        self.driver.get(self.base_url)
        time.sleep(5)
        
        try:
            # STEP 1: Find the search box
            search_box = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "input[placeholder='Search job title or location']"))
            )
            
            # Clear and enter keyword
            search_box.clear()
            search_box.send_keys(self.keyword)
            print(f"✓ Entered keyword: {self.keyword}")
            time.sleep(1)
            
            # STEP 2: Press Enter key to search
            search_box.send_keys(Keys.RETURN)
            print("✓ Pressed Enter to search")
            time.sleep(5)
            
            # STEP 3: Find and open City filter
            city_filter_clicked = self.driver.execute_script("""
                var elements = document.querySelectorAll('*');
                for(var i = 0; i < elements.length; i++) {
                    if(elements[i].innerText && elements[i].innerText.trim().toLowerCase() === 'city') {
                        elements[i].click();
                        return true;
                    }
                }
                return false;
            """)
            
            if city_filter_clicked:
                print("✓ Opened City filter")
                time.sleep(2)
            else:
                print("❌ Could not open City filter")
            
            # STEP 4: Select the location
            location_selected = False

            for current_location in self.get_location_variants():

                print(f"📍 Trying location: {current_location}")

                time.sleep(2)

                location_selected = self.driver.execute_script(f"""
                    var elements = document.querySelectorAll('label, span, div');

                    for(var i = 0; i < elements.length; i++) {{

                        var text = elements[i].innerText || '';

                        if(text.toLowerCase().includes('{current_location.lower()}')) {{

                            elements[i].click();

                            var checkbox = elements[i].querySelector('input[type="checkbox"]');

                            if(checkbox && !checkbox.checked) {{
                                checkbox.click();
                            }}

                            return true;
                        }}
                    }}

                    return false;
                """)

                if location_selected:

                    self.current_location = current_location

                    print(f"✓ Selected location: {current_location}")

                    time.sleep(5)

                    break

            else:

                print(f"❌ Could not select location: {current_location}")

                time.sleep(2)

            # AFTER trying all variants
            if not location_selected:

                print("❌ Could not select any matching location")

                return []
            
            # STEP 5: Collect job links
            job_links = []
            scroll_count = 0
            max_scrolls = 20
            
            print(f"\n📋 Collecting {self.limit} jobs matching '{self.keyword}' in '{self.location}'...")
            
            while len(job_links) < self.limit and scroll_count < max_scrolls:
                
                # Find all job links on current page
                jobs = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/job/']")
                print(f"  Scanning page (scroll {scroll_count + 1}), found {len(jobs)} total job links...")
                
                for job in jobs:
                    link = job.get_attribute("href")
                    if (
                        link and
                        link not in job_links and
                        link not in self.existing_urls
                    ):
                        # Get job text
                        job_text = job.text.lower() if job.text else ""
                        
                        # Also check parent for more context
                        try:

                            card = job.find_element(
                                By.XPATH,
                                "./ancestor::*[contains(@class,'job')]"
                            )

                            card_text = card.text.lower()

                            if card_text:
                                job_text = card_text

                        except:

                            try:
                                parent = job.find_element(By.XPATH, "..")

                                parent_text = parent.text.lower()

                                if parent_text:
                                    job_text = parent_text

                            except:
                                pass
                        
                        # Check if job matches criteria
                        keyword_match = self.keyword_matches(job_text)

                        location_match = False

                        for loc in self.get_location_variants():

                            if loc.lower() in job_text:
                                location_match = True
                                break

                        if keyword_match and location_match:
                            job_links.append(link)
                            title = job.text.strip()[:50] if job.text else f"Job {len(job_links)}"
                            print(f"  ✓ Found job {len(job_links)}/{self.limit}: {title}")
                            
                            if len(job_links) >= self.limit:
                                break
                
                if len(job_links) >= self.limit:
                    break
                
                # Scroll down
                self.driver.execute_script("window.scrollBy(0, 500);")
                time.sleep(2)
                scroll_count += 1
                
                # Try to click "Load More" every few scrolls
                if scroll_count % 3 == 0:
                    try:
                        load_more = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Load More')]")
                        if load_more.is_displayed():
                            self.click_js(load_more)
                            print("  📄 Clicked 'Load More'...")
                            time.sleep(3)
                    except:
                        pass
            
            print(f"\n✅ Total matching jobs found: {len(job_links)}")
            
            if not job_links:
                print("❌ No matching jobs found. Try different keyword or location.")
                return []
            
            # STEP 6: Scrape details from each job
            for idx, link in enumerate(job_links[:self.limit], 1):
                print(f"\n⚡ Scraping job {idx}/{min(self.limit, len(job_links))}...")
                self.scrape_job_details(link)
                time.sleep(1)  # Reduced wait time
            
            return job_links
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def scrape_job_details(self, url):
        """Scrape detailed information from individual job page"""
        try:
            self.driver.get(url)
            time.sleep(2)  # Reduced wait time
            
            # Get job title
            try:
                job_title = WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.TAG_NAME, "h1"))
                ).text.strip()
            except:
                job_title = "Not Found"
            
            # Extract location
            location_text = "Not Found"
            try:
                # Try multiple location selectors quickly
                for selector in ["//span[contains(@class, 'location')]", "//div[contains(@class, 'location')]", "//span[contains(text(), ',')]"]:
                    try:
                        elem = self.driver.find_element(By.XPATH, selector)
                        if elem.text and len(elem.text) > 3:
                            location_text = elem.text.strip()
                            break
                    except:
                        continue
            except:
                pass
            
            # Parse location components
            city = state = country = "Not Found"
            if location_text != "Not Found" and "," in location_text:
                parts = [x.strip() for x in location_text.split(",")]
                if len(parts) >= 3:
                    city = parts[0]
                    state = parts[1]
                    country = parts[2]
                elif len(parts) == 2:
                    city = parts[0]
                    state = parts[1]
                elif len(parts) == 1:
                    city = parts[0]
            
            self.data.append({
                "Job Title": job_title,
                "Country": country,
                "State": state,
                "City": city,
                "Job URL": url
            })
            
            print(f"  ✅ {job_title[:70]}")
            
        except Exception as e:
            print(f"  ⚠️ Error: {e}")
            self.data.append({
                "Job Title": "Error loading",
                "Country": "Not Found",
                "State": "Not Found",
                "City": self.location,
                "Job URL": url
            })
    
    def save(self):
        """Save scraped data to CSV"""
        if self.data:
            filename = f"quest_global_{self.keyword}_{self.location.lower()}.csv"
            df = pd.DataFrame(self.data)
            df.to_csv(filename, index=False)
            
            print(f"\n{'='*70}")
            print(f"✅ SUCCESS! Data saved to: {filename}")
            print(f"📊 Total jobs scraped: {len(self.data)}")
            print(f"🔍 Filter: '{self.keyword}' in '{self.location}'")
            print(f"{'='*70}")
            
            # Display summary
            print(f"\n{'No.':<4} {'Job Title':<50} {'Location'}")
            print("-"*70)
            for idx, job in enumerate(self.data, 1):
                title = job['Job Title'][:47] + "..." if len(job['Job Title']) > 50 else job['Job Title']
                location = f"{job['City']}" if job['City'] != "Not Found" else self.location
                print(f"{idx:<4} {title:<50} {location}")
            print("-"*70)
        else:
            print("\n❌ No data to save")
    
    def close(self):
        """Close the browser"""
        if self.driver:
            self.driver.quit()


if __name__ == "__main__":
    
    print("\n" + "="*60)
    print(" Quest Global Job Scraper")
    print("="*60)
    print("\n⚠️  Make sure you have a stable internet connection")
    print("⚠️  The browser window will open automatically\n")
    
    keyword = input("Enter Job Title (keyword): ").strip()
    location = input("Enter Location (Bangalore/Bengaluru/Hyderabad/Pune): ").strip()
    limit = input("How many jobs do you need?: ").strip()
    
    if not keyword or not location or not limit:
        print("❌ All fields are required!")
        exit(1)
    
    scraper = QuestGlobalScraper(keyword, location, limit)
    
    try:
        jobs = scraper.scrape_jobs()
        scraper.save()
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Process interrupted by user")
        if scraper.data:
            print(f"⚠️ Saved {len(scraper.data)} jobs before interruption")
            scraper.save()
        
    except Exception as e:
        print(f"\n❌ An error occurred: {e}")
        
    finally:
        scraper.close()
        print("\n✅ Browser closed. Scraping completed!")