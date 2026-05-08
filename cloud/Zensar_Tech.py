import csv
import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


def title_matches_keyword(title, keyword):
    """Check if title contains the keyword as a whole word."""
    if not keyword:
        return True
    
    title_lower = title.lower()
    keyword_lower = keyword.lower()
    
    pattern = r'\b' + re.escape(keyword_lower) + r'\b'
    if re.search(pattern, title_lower):
        return True
    
    if keyword_lower in title_lower.replace('-', ' ').replace('_', ' ').split():
        return True
    
    return False


def location_matches_target(location_text, target_location):
    """Check if location contains target city/state."""
    if not target_location:
        return True
    
    location_lower = location_text.lower()
    target_lower = target_location.lower()
    
    # List of related location words (city and state)
    location_map = {
        'bangalore': ['bangalore', 'bengaluru', 'karnataka'],
        'bengaluru': ['bangalore', 'bengaluru', 'karnataka'],
        'pune': ['pune', 'maharashtra'],
        'mumbai': ['mumbai', 'maharashtra'],
        'chennai': ['chennai', 'tamil nadu'],
        'hyderabad': ['hyderabad', 'telangana'],
        'kolkata': ['kolkata', 'west bengal'],
        'delhi': ['delhi', 'ncr'],
        'noida': ['noida', 'uttar pradesh'],
        'gurgaon': ['gurgaon', 'haryana']
    }
    
    keywords = location_map.get(target_lower, [target_lower])
    return any(kw in location_lower for kw in keywords)


def apply_location_filter(driver, target_location):
    """Apply location filter by typing and selecting from dropdown."""
    if not target_location:
        return True
    
    print(f"📍 Applying location filter for: {target_location}")
    
    try:
        # Click Locations dropdown
        loc_btn = driver.find_element(By.CSS_SELECTOR, "button[aria-label*='Locations filter'], button:has(span:contains('Locations'))")
        driver.execute_script("arguments[0].click();", loc_btn)
        print("📍 Opened Locations dropdown")
        time.sleep(2)
        
        # Find search input
        search_input = driver.find_element(By.CSS_SELECTOR, ".search-facet-dropdown__list-input, input[placeholder*='Filter']")
        search_input.click()
        search_input.clear()
        
        # Type location character by character
        for char in target_location:
            search_input.send_keys(char)
            time.sleep(0.08)
        
        time.sleep(2)
        
        # Find and click matching option
        options = driver.find_elements(By.CSS_SELECTOR, "li, div, label, span")
        for option in options:
            text = option.text.lower()
            if target_location.lower() in text:
                print(f"✅ Selecting: {option.text[:50]}")
                driver.execute_script("arguments[0].click();", option)
                # Click checkbox if exists
                try:
                    checkbox = option.find_element(By.CSS_SELECTOR, "input[type='checkbox']")
                    driver.execute_script("arguments[0].click();", checkbox)
                except:
                    pass
                break
        
        time.sleep(2)
        # Close dropdown
        driver.find_element(By.TAG_NAME, "body").click()
        time.sleep(1)
        
        print(f"✅ Location filter applied")
        return True
        
    except Exception as e:
        print(f"⚠️ Error applying location filter: {e}")
        return False


def scrape_zensar_jobs(keyword, location, total_jobs_required):
    """Scrape Zensar jobs with keyword and location filtering."""
    
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])

    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)

    url = "https://fa-etvl-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs"
    driver.get(url)
    time.sleep(3)

    # Accept Cookies
    try:
        cookie_btn = driver.find_element(By.XPATH, "//button[contains(text(),'ACCEPT')]")
        cookie_btn.click()
        print("✅ Cookies Accepted")
        time.sleep(2)
    except:
        print("⚠ Cookie popup not found")

    # Apply location filter
    if location:
        apply_location_filter(driver, location)

    # Search for keyword
    try:
        search_box = driver.find_element(By.CSS_SELECTOR, "input[placeholder*='Job title'], input[placeholder*='skill']")
        search_box.clear()
        search_box.send_keys(keyword)
        search_box.send_keys(Keys.ENTER)
        print(f"🔍 Searching for: {keyword}")
        time.sleep(4)
    except Exception as e:
        print(f"⚠️ Could not perform search: {e}")

    # Load more jobs until we have enough matching ones
    collected_jobs = []
    load_more_attempts = 0
    location_words = [location.lower(), 
                      'bangalore' if 'bangalore' in location.lower() else location.lower(),
                      'bengaluru' if 'bangalore' in location.lower() else '',
                      'karnataka' if 'bangalore' in location.lower() else '']
    location_words = [w for w in location_words if w]

    while len(collected_jobs) < total_jobs_required and load_more_attempts < 15:
        
        # Get all job cards
        job_cards = driver.find_elements(By.CSS_SELECTOR, ".job-grid-item")
        
        for card in job_cards:
            if len(collected_jobs) >= total_jobs_required:
                break
            
            try:
                # Extract title (first line)
                full_text = card.text
                lines = [l.strip() for l in full_text.split('\n') if l.strip()]
                title = lines[0] if lines else "Not Found"
                
                # Extract location (line containing India or city)
                job_location = "Not Found"
                for line in lines:
                    if 'India' in line or any(w in line.lower() for w in location_words):
                        job_location = line
                        break
                
                # Extract URL
                url = "#"
                try:
                    link = card.find_element(By.TAG_NAME, "a")
                    url = link.get_attribute("href")
                except:
                    pass
                
                # Check if job matches criteria
                keyword_match = title_matches_keyword(title, keyword) if keyword else True
                location_match = location_matches_target(job_location, location) if location else True
                
                if keyword_match and location_match:
                    print(f"  ✅ MATCH #{len(collected_jobs) + 1}: {title[:50]} | {job_location[:40]}")
                    collected_jobs.append({
                        "Title": title,
                        "Location": job_location,
                        "URL": url
                    })
                else:
                    if not keyword_match:
                        print(f"  ⏭️ Skip (keyword): {title[:40]}")
                    elif not location_match and location:
                        print(f"  ⏭️ Skip (location): {title[:40]} | {job_location[:30]}")
                        
            except Exception as e:
                print(f"  ⚠️ Error: {e}")
                continue
        
        # Try to load more jobs
        if len(collected_jobs) < total_jobs_required:
            try:
                show_more = driver.find_element(By.XPATH, "//span[contains(text(),'Show More')]/ancestor::button | //button[contains(.,'Show More')]")
                driver.execute_script("arguments[0].click();", show_more)
                print(f"🔄 Loading more jobs... (Found {len(collected_jobs)}/{total_jobs_required})")
                time.sleep(3)
                load_more_attempts += 1
            except:
                print("❌ No more jobs to load")
                break

    driver.quit()
    
    print(f"\n📊 Summary: Found {len(collected_jobs)} jobs matching '{keyword}' in '{location}'")
    
    return collected_jobs[:total_jobs_required]


# ==========================
# MAIN
# ==========================

if __name__ == "__main__":
    print("\n📍 Zensar Scraper")
    print("   Location examples: Bangalore, Pune, Mumbai, Hyderabad\n")
    
    keyword = input("Enter Job Title (keyword): ").strip()
    location = input("Enter Location (e.g., Bangalore, Pune, Mumbai): ").strip()
    count = int(input("How many jobs to scrape?: "))

    if not keyword:
        print("⚠️ Warning: No keyword provided. All jobs will be scraped.")
    
    jobs = scrape_zensar_jobs(keyword, location, count)

    if jobs:
        filename = f"zensar_{keyword}_{location}_jobs.csv" if location else f"zensar_{keyword}_jobs.csv"
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["Title", "Location", "URL"])
            writer.writeheader()
            writer.writerows(jobs)

        print(f"\n🎉 Saved {len(jobs)} jobs to {filename}")
        
        print("\n📋 Job Summary:")
        for job in jobs[:10]:
            print(f"  - {job['Title'][:60]} | {job['Location'][:50]}")
    else:
        print("❌ No jobs found matching your criteria")