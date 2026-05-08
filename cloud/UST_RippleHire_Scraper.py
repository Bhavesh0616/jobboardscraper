import time
import csv
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


BASE_URL = "https://usource.ripplehire.com/candidate/?token=xHQWoFn4C242POo7xMpH&source=CAREERSITE#list"


def title_matches_keyword(title, keyword):
    """Check if title contains the keyword as a whole word."""
    if not keyword:
        return True
    
    title_lower = title.lower()
    keyword_lower = keyword.lower()
    
    # Use regex to match whole word
    pattern = r'\b' + re.escape(keyword_lower) + r'\b'
    if re.search(pattern, title_lower):
        return True
    
    # Check hyphenated or concatenated words
    if keyword_lower in title_lower.replace('-', ' ').replace('_', ' ').split():
        return True
    
    return False


def location_matches_target(location_text, target_location):
    """Check if location contains target city."""
    if not target_location:
        return True
    
    location_lower = location_text.lower()
    target_lower = target_location.lower()
    
    # Handle variations
    location_map = {
        'bangalore': ['bangalore', 'bengaluru', 'bengaluru', 'bglr'],
        'bengaluru': ['bangalore', 'bengaluru', 'bglr'],
        'pune': ['pune', 'puna'],
        'mumbai': ['mumbai', 'bombay'],
        'chennai': ['chennai', 'madras'],
        'hyderabad': ['hyderabad', 'secunderabad'],
        'gurugram': ['gurugram', 'gurgaon'],
        'noida': ['noida'],
        'kolkata': ['kolkata', 'calcutta']
    }
    
    keywords = location_map.get(target_lower, [target_lower])
    return any(kw in location_lower for kw in keywords)


def setup_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver


def build_search_url(keyword, location=None, exp=None):
    url = f"{BASE_URL}/search={keyword}"
    
    if location:
        url += f"&location={location}"
    
    if exp:
        url += f"&exp={exp}"
    
    return url


def scroll_until_enough_jobs(driver, target_count):
    """Scroll until we have enough jobs to find matches."""
    print("\n⬇ Scrolling to load more jobs...\n")
    
    try:
        wrapper = driver.find_element(By.CLASS_NAME, "wrapper")
    except:
        print("⚠ Could not find wrapper container")
        return False
    
    previous_count = 0
    no_change_count = 0
    max_scrolls = 15
    
    for scroll in range(max_scrolls):
        jobs = driver.find_elements(By.XPATH, "//a[contains(@href,'#detail/job')]")
        current_count = len(jobs)
        
        print(f"UST Jobs Loaded: {current_count}")
        
        if current_count >= target_count * 3:  # Load 3x target to have enough matches
            print(f"✅ Loaded {current_count} jobs, enough for filtering\n")
            return True
        
        if current_count == previous_count:
            no_change_count += 1
            if no_change_count >= 3:
                print(f"⚠ No more jobs loading. Total: {current_count}\n")
                return True
        else:
            no_change_count = 0
        
        previous_count = current_count
        
        try:
            driver.execute_script(
                "arguments[0].scrollTop = arguments[0].scrollHeight;",
                wrapper
            )
            time.sleep(2)
        except:
            break
    
    return True


def scrape_jobs(keyword, location, exp, limit):
    """
    Scrape UST jobs with strict keyword and location filtering.
    """
    driver = None
    try:
        driver = setup_driver()
        wait = WebDriverWait(driver, 20)
        
        search_url = build_search_url(keyword, location, exp)
        print("\n🌐 Opening UST URL:", search_url)
        
        driver.get(search_url)
        time.sleep(5)
        
        # Wait for jobs to load
        try:
            wait.until(EC.presence_of_element_located((By.XPATH, "//a[contains(@href,'#detail/job')]")))
            print("✅ UST jobs page loaded")
        except:
            print("⚠ No UST jobs found")
            return []
        
        # Scroll to load more jobs
        scroll_until_enough_jobs(driver, limit)
        
        # Get all job cards
        job_cards = driver.find_elements(By.XPATH, "//a[contains(@href,'#detail/job')]")
        print(f"\n🔎 Total UST jobs found: {len(job_cards)}\n")
        
        # Filter jobs by keyword and location
        matched_jobs = []
        
        for job in job_cards:
            if len(matched_jobs) >= limit:
                break
            
            try:
                title = job.text.strip()
                if not title:
                    continue
                
                # Strict keyword matching
                if not title_matches_keyword(title, keyword):
                    print(f"  ⏭️ Skip (keyword): {title[:50]}")
                    continue
                
                url = job.get_attribute("href")
                
                # Extract location
                job_location = "Not Found"
                try:
                    parent = job.find_element(By.XPATH, "./ancestor::li")
                    location_elem = parent.find_element(By.CLASS_NAME, "location-text")
                    job_location = location_elem.text.strip()
                except:
                    try:
                        # Try to find location in the job card text
                        full_text = job.text
                        lines = full_text.split('\n')
                        for line in lines:
                            if 'Bangalore' in line or 'Pune' in line or 'Chennai' in line or 'Hyderabad' in line or 'Gurugram' in line:
                                job_location = line
                                break
                    except:
                        pass
                
                # Location filtering
                if location and not location_matches_target(job_location, location):
                    print(f"  ⏭️ Skip (location): {title[:40]} | {job_location[:30]}")
                    continue
                
                print(f"  ✅ MATCH #{len(matched_jobs) + 1}: {title[:50]} | {job_location[:40]}")
                matched_jobs.append([title, job_location, url])
                
            except Exception as e:
                print(f"  ⚠️ Error: {e}")
                continue
        
        # If we didn't get enough matches, try loading more by clicking "Show More" if available
        if len(matched_jobs) < limit:
            print(f"\n⚠️ Only found {len(matched_jobs)} matching jobs out of {limit} requested")
            
            # Try to find and click "Load More" or "Show More" button
            try:
                show_more = driver.find_element(By.XPATH, "//button[contains(text(),'Show More')] | //button[contains(text(),'Load More')]")
                if show_more.is_displayed():
                    print("🔄 Clicking 'Show More' to load additional jobs...")
                    driver.execute_script("arguments[0].click();", show_more)
                    time.sleep(3)
                    # Recursively try again (simple approach)
                    additional_jobs = scrape_jobs(keyword, location, exp, limit - len(matched_jobs))
                    for job in additional_jobs:
                        if len(matched_jobs) < limit:
                            matched_jobs.append(job)
            except:
                pass
        
        print(f"\n✅ UST successfully scraped {len(matched_jobs)} matching jobs")
        return matched_jobs[:limit]
        
    except Exception as e:
        print(f"❌ Error scraping UST jobs: {e}")
        return []
        
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass


# ---------------- RUN SCRIPT (for standalone testing) ---------------- #

if __name__ == "__main__":
    print("\n📍 UST RippleHire Scraper - Strict keyword & location matching")
    print("   Example: keyword='devops', location='bangalore'\n")
    
    keyword = input("Enter Job Title (keyword): ").strip()
    location = input("Enter Location (optional, e.g., bangalore, pune): ").strip()
    exp = input("Enter Experience (optional number only): ").strip()
    limit = int(input("How many jobs to scrape?: "))
    
    if not keyword:
        print("⚠️ Warning: No keyword provided. All jobs will be scraped (no keyword filtering).")
    
    data = scrape_jobs(keyword, location if location else None, exp if exp else None, limit)
    
    if data:
        filename = f"UST_{keyword}_{location}_jobs.csv" if location else f"UST_{keyword}_jobs.csv"
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Job Title", "Location", "Job URL"])
            writer.writerows(data)
        print(f"\n📁 Saved {len(data)} jobs to {filename}")
        
        print("\n📋 Job Summary:")
        for job in data:
            print(f"  - {job[0][:60]} | {job[1][:40]}")
    else:
        print("\n❌ No UST jobs found matching your criteria")