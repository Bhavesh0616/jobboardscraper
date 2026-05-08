import time
import re
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


def title_matches_keyword(title, keyword):

    if not keyword:
        return True

    title = title.lower()

    keyword_words = [
        word.strip().lower()
        for word in keyword.split()
        if len(word.strip()) > 2
    ]

    matched_words = sum(
        1 for word in keyword_words
        if word in title
    )

    required_matches = 1

    if len(keyword_words) >= 3:
        required_matches = 2

    return matched_words >= required_matches

def get_location_variants(location):

    variants = [location]

    if location.lower() == "bangalore":
        variants.append("bengaluru")

    elif location.lower() == "bengaluru":
        variants.append("bangalore")

    return variants

def scrape_birlasoft_jobs(
    keyword,
    location,
    total_jobs_required,
    existing_urls=None
):
    """
    Scrape Birlasoft jobs with strict keyword matching.
    """
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()))
    wait = WebDriverWait(driver, 15)

    search_url = "https://jobs.birlasoft.com/search/"
    driver.get(search_url)

    time.sleep(3)

    # Accept cookies
    try:
        cookie_btn = wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Accept')]"))
        )
        cookie_btn.click()
        time.sleep(2)
    except:
        pass

    filter_applied = False

    for current_location in get_location_variants(location):

        print(f"\n📍 Trying location: {current_location}")

        try:

            # ENTER LOCATION
            location_input = wait.until(
                EC.presence_of_element_located(
                    (By.ID, "location")
                )
            )

            location_input.clear()

            location_input.send_keys(current_location)

            time.sleep(1)

            # ENTER KEYWORD
            title_input = wait.until(
                EC.presence_of_element_located(
                    (By.ID, "title")
                )
            )

            title_input.clear()

            title_input.send_keys(keyword)

            time.sleep(1)

            # CLICK FILTER
            filter_button = wait.until(
                EC.element_to_be_clickable(
                    (By.ID, "searchfilter-submit")
                )
            )

            driver.execute_script(
                "arguments[0].click();",
                filter_button
            )

            print("🔍 Filter applied")

            time.sleep(5)

            rows = driver.find_elements(
                By.CSS_SELECTOR,
                "tr.data-row"
            )

            print(f"📦 Found {len(rows)} filtered rows")

            if rows:

                filter_applied = True

                location = current_location

                break

        except Exception as e:

            print(f"❌ Filter error for {current_location}: {e}")

            time.sleep(2)

    if not filter_applied:

        print(f"❌ No jobs found for location: {location}")

        driver.quit()

        return []

    collected_jobs = []
    page_number = 1
    seen_urls = set()
    existing_urls = existing_urls or set()
    
    print(f"\n🔍 Birlasoft Search")
    print(f"Keyword: {keyword}")
    print(f"Location: {location}")
    print(f"Target Jobs: {total_jobs_required}")

    while len(collected_jobs) < total_jobs_required:

        print(f"\n📄 Scraping Page {page_number}")

        try:
            wait.until(
                EC.presence_of_element_located((By.ID, "searchresults"))
            )
        except:
            print("❌ Search results container not found")
            break

        rows = driver.find_elements(By.CSS_SELECTOR, "tr.data-row")
        
        if not rows:
            print("⚠️ No job rows found on this page")
            break

        page_jobs_found = 0

        for row in rows:

            if len(collected_jobs) >= total_jobs_required:
                break

            try:
                # Get title and URL
                title_element = row.find_element(By.CSS_SELECTOR, "a.jobTitle-link")
                title = title_element.text.strip()
                url = title_element.get_attribute("href")
                
                # Skip if already seen
                if url in seen_urls:
                    continue

                if url in existing_urls:

                    print(f"  ⏭️ Duplicate skipped: {title}")

                    continue
                
                # STRICT KEYWORD MATCHING
                if not title_matches_keyword(title, keyword):
                    print(f"  ⏭️ Skip (keyword): '{title}'")
                    continue

                # SIMPLE LOCATION EXTRACTION

                try:

                    row_text = row.text.strip()

                    location_match = re.search(
                        r'INDIA\s*-\s*([A-Z\s\-]+)',
                        row_text,
                        re.IGNORECASE
                    )

                    if location_match:

                        extracted_location = location_match.group(1)

                        location_text = extracted_location.replace("-", " ").strip()

                    else:

                        location_text = location

                except:

                    location_text = location
                
 
                collected_jobs.append({
                    "Title": title,
                    "Location": location_text,
                    "URL": url
                })
                page_jobs_found += 1
                print(f"  ✅ MATCH #{len(collected_jobs)}: {title} | {location_text}")

            except Exception as e:
                print(f"  ⚠️ Error processing job: {e}")
                continue

        print(f"📊 Page {page_number}: Found {page_jobs_found} matching jobs (Total: {len(collected_jobs)}/{total_jobs_required})")

        if len(collected_jobs) >= total_jobs_required:
            break

        # Pagination
        try:
            # Try to find next page button
            next_btn = driver.find_element(
                By.CSS_SELECTOR,
                f"a[title='Page {page_number + 1}']"
            )
            driver.execute_script("arguments[0].click();", next_btn)
            page_number += 1
            time.sleep(3)
        except:
            # Try alternative pagination
            try:
                next_btn = driver.find_element(By.CSS_SELECTOR, "a.pagination-next")
                if "disabled" in next_btn.get_attribute("class"):
                    print("❌ No more pages (next button disabled)")
                    break
                driver.execute_script("arguments[0].click();", next_btn)
                page_number += 1
                time.sleep(3)
            except:
                print("❌ No more pages available")
                break

    driver.quit()
    
    print(f"\n✅ Birlasoft returned {len(collected_jobs)} jobs")
    
    return collected_jobs


