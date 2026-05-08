import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager


def scrape_hexaware(keyword, location, limit):
    """
    Scrape Hexaware jobs - properly interacts with location autocomplete
    """
    
    # Base URL - start with just keyword
    base_url = "https://jobs.hexaware.com/#en/sites/CX_1/jobs?"
    params = []
    if keyword:
        params.append(f"keyword={keyword}")
    
    search_url = base_url + "&".join(params)
    
    print(f"🌐 Opening: {search_url}")
    print(f"🔍 Looking for: keyword='{keyword}', location='{location}'")
    
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )
    
    wait = WebDriverWait(driver, 30)
    driver.get(search_url)
    
    time.sleep(5)
    
    # =============================================
    # STEP 1: Set location using autocomplete
    # =============================================
    if location:
        try:
            print(f"📍 Setting location to: {location}")
            
            # Find location input
            location_input = wait.until(
                EC.presence_of_element_located((By.ID, "location"))
            )
            
            # Click and clear
            location_input.click()
            location_input.clear()
            time.sleep(0.5)
            
            # Type the location character by character (triggers Knockout.js)
            for char in location:
                location_input.send_keys(char)
                time.sleep(0.1)  # Small delay between keystrokes
            
            time.sleep(2)  # Wait for suggestions
            
            # Wait for suggestions container
            suggestions_container = wait.until(
                EC.presence_of_element_located((By.ID, "suggestions-locations"))
            )
            
            # Find all suggestion items
            suggestion_items = suggestions_container.find_elements(By.TAG_NAME, "li")
            
            print(f"📍 Found {len(suggestion_items)} suggestions")
            
            # Find matching suggestion
            matched = False
            for item in suggestion_items:
                item_text = item.text.lower()
                if location.lower() in item_text or item_text in location.lower():
                    print(f"✅ Selecting suggestion: {item.text}")
                    
                    # Click the suggestion
                    item.click()
                    time.sleep(1)
                    matched = True
                    break
            
            if not matched:
                print(f"⚠️ No matching suggestion for '{location}'. Available:")
                for item in suggestion_items[:5]:
                    print(f"   - {item.text}")
            
            # Press Enter to trigger search
            if matched:
                location_input.send_keys(Keys.ENTER)
                time.sleep(3)
                
                # Wait for jobs to reload
                wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "a.job-list-item__link"))
                )
                time.sleep(2)
                
        except Exception as e:
            print(f"⚠️ Could not set location: {e}")
    
    # =============================================
    # STEP 2: Scrape jobs with filtering
    # =============================================
    jobs = []
    scraped_urls = set()
    last_count = 0
    no_new_jobs_count = 0
    
    target_location = location.lower().strip() if location else ""
    target_keyword = keyword.lower().strip() if keyword else ""
    
    print(f"\n🎯 Filtering: location must contain '{target_location}'")
    
    while len(jobs) < limit:
        
        # Find job cards
        job_cards = driver.find_elements(By.CSS_SELECTOR, "a.job-list-item__link")
        
        if not job_cards:
            job_cards = driver.find_elements(By.CSS_SELECTOR, ".job-list-item")
        
        # Scroll if no new cards
        if len(job_cards) == last_count:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(3)
            no_new_jobs_count += 1
            if no_new_jobs_count > 5:
                print("⚠️ No more jobs loading")
                break
        else:
            no_new_jobs_count = 0
        
        last_count = len(job_cards)
        
        for card in job_cards:
            if len(jobs) >= limit:
                break
            
            # Get job URL
            try:
                if card.tag_name == "a":
                    job_url = card.get_attribute("href")
                else:
                    link = card.find_element(By.TAG_NAME, "a")
                    job_url = link.get_attribute("href")
            except:
                job_url = None
            
            if not job_url or job_url in scraped_urls:
                continue
            
            # Extract title
            title = "Not Found"
            try:
                title_elem = card.find_element(By.CSS_SELECTOR, ".job-title__title, .job-title, h3")
                title = title_elem.text.strip()
            except:
                pass
            
            # Extract location from the primaryLocation span
            job_location = "Not Found"
            try:
                location_span = card.find_element(By.CSS_SELECTOR, "span[data-bind*='primaryLocation']")
                job_location = location_span.text.strip()
            except:
                # Try alternative
                try:
                    location_span = card.find_element(By.CSS_SELECTOR, ".job-list-item__job-info-label--locations + span")
                    job_location = location_span.text.strip()
                except:
                    pass
            
            # Extract company
            company = "Hexaware"
            
            # FILTER: Check location match
            if target_location:
                normalized_job_loc = job_location.lower()
                if target_location not in normalized_job_loc:
                    print(f"⏭️ Skipping: '{job_location}' doesn't contain '{target_location}'")
                    scraped_urls.add(job_url)
                    continue
            
            # FILTER: Check keyword match if provided
            if target_keyword and target_keyword not in title.lower():
                print(f"⏭️ Skipping: '{title}' doesn't contain '{target_keyword}'")
                scraped_urls.add(job_url)
                continue
            
            # If we get here, job matches both filters
            scraped_urls.add(job_url)
            
            job_data = {
                "Job Title": title,
                "Company": company,
                "Location": job_location,
                "URL": job_url
            }
            
            jobs.append(job_data)
            print(f"✅ {len(jobs)} | {title} | {job_location}")
    
    driver.quit()
    
    print(f"\n📊 Complete: Found {len(jobs)} jobs matching '{keyword}' in '{location}'")
    
    if len(jobs) == 0:
        print(f"❌ No jobs found for {keyword} in {location}")
    
    return jobs


if __name__ == "__main__":
    keyword = input("Enter job title (press Enter to skip): ").strip()
    location = input("Enter location (press Enter to skip): ").strip()
    limit = int(input("How many jobs to scrape?: "))
    
    data = scrape_hexaware(keyword, location, limit)
    
    if data:
        df = pd.DataFrame(data)
        df.to_csv("hexaware_jobs.csv", index=False)
        print(f"\n💾 Saved {len(data)} jobs to hexaware_jobs.csv")
    else:
        print("\n❌ No jobs found")