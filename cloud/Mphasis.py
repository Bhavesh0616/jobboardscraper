import time
import csv
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys


def scrape_mphasis(keyword, location, limit):
    options = Options()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)

    driver = webdriver.Chrome(options=options)

    driver.execute_script("""
    Object.defineProperty(navigator, 'webdriver', {
        get: () => undefined
    })
    """)

    wait = WebDriverWait(driver, 20)

    base = "https://mphasis.ripplehire.com/candidate/?token=ty4DfyWddnOrtpclQeia&source=CAREERSITE#list"

    try:
        print("🌐 Opening Mphasis careers page...")
        driver.get(base)

        time.sleep(5)

        # ---------------- LOCATION NORMALIZATION ----------------

        original_location = location.strip()

        location_variants = [original_location]

        if original_location.lower() == "bangalore":
            location_variants.append("Bengaluru")

        elif original_location.lower() == "bengaluru":
            location_variants.append("Bangalore")

        all_jobs = []

        # ---------------- TRY EACH LOCATION ----------------

        for current_location in location_variants:

            print(f"📍 Trying location: {current_location}")

            try:
                driver.get(base)
                time.sleep(4)

                # ---------------- OPEN LOCATION DROPDOWN ----------------

                location_dropdown = wait.until(
                    EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, ".location-btn")
                    )
                )

                driver.execute_script(
                    "arguments[0].click();",
                    location_dropdown
                )

                time.sleep(2)

                # ---------------- SEARCH LOCATION ----------------

                location_search = wait.until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "input.multiselect-search")
                    )
                )

                location_search.clear()
                location_search.send_keys(current_location)

                time.sleep(2)

                # ---------------- CLICK LOCATION CHECKBOX ----------------

                location_found = False

                labels = driver.find_elements(
                    By.CSS_SELECTOR,
                    "label.checkbox"
                )

                for label in labels:

                    text = label.text.strip().lower()

                    if current_location.lower() in text:

                        driver.execute_script(
                            "arguments[0].click();",
                            label
                        )

                        location_found = True

                        print(f"✅ Selected location: {label.text}")

                        break

                if not location_found:
                    print(f"❌ Location not found: {current_location}")
                    continue

                time.sleep(2)

                # ---------------- ENTER SKILL ----------------

                skill_input = wait.until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "input.search_textbox")
                    )
                )

                skill_input.clear()
                skill_input.send_keys(keyword)

                time.sleep(2)

                # ---------------- CLICK SEARCH BUTTON ----------------

                search_button = wait.until(
                    EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, ".btn-search")
                    )
                )

                driver.execute_script(
                    "arguments[0].click();",
                    search_button
                )

                print("🔍 Search triggered")

                time.sleep(6)

                # ---------------- SCRAPE JOBS ----------------

                job_cards = driver.find_elements(
                    By.CSS_SELECTOR,
                    "li.job"
                )

                print(f"📦 Found {len(job_cards)} job cards")

                jobs = []

                for card in job_cards:

                    try:
                        title_el = card.find_element(
                            By.CSS_SELECTOR,
                            ".job-title"
                        )

                        title = title_el.text.strip()

                        keyword_words = [
                            word.strip().lower()
                            for word in keyword.split()
                            if len(word.strip()) > 2
                        ]

                        title_lower = title.lower()

                        matched_words = sum(
                            1 for word in keyword_words
                            if word in title_lower
                        )

                        # Dynamic threshold
                        required_matches = 1

                        if len(keyword_words) >= 3:
                            required_matches = 2

                        if matched_words < required_matches:
                            continue

                        link = title_el.get_attribute("href")

                        try:
                            location_el = card.find_element(
                                By.CSS_SELECTOR,
                                ".location-text strong"
                            )

                            job_location = location_el.text.strip()

                        except:
                            job_location = current_location

                        jobs.append((
                            title,
                            job_location,
                            link
                        ))

                        print(f"✅ {title}")

                        if len(jobs) >= limit:
                            break

                    except Exception as e:
                        print(f"⚠️ Card parse error: {e}")

                # REMOVE DUPLICATES

                unique_jobs = []

                seen = set()

                for job in jobs:

                    if job[2] not in seen:

                        seen.add(job[2])

                        unique_jobs.append(job)

                if unique_jobs:

                    print(f"✅ Found {len(unique_jobs)} jobs using {current_location}")

                    driver.quit()

                    return unique_jobs[:limit]

                else:
                    print(f"❌ No matching jobs found for {current_location}")

            except Exception as e:
                print(f"❌ Location attempt failed: {e}")

        print(f"❌ No jobs found for '{keyword}' in '{location}'")

        driver.quit()

        return []

    except Exception as e:

        print(f"❌ Mphasis scraping error: {e}")

        driver.quit()

        return []


# ---------------- MAIN ---------------- #

if __name__ == "__main__":
    keyword = input("Enter job title: ")
    location = input("Enter location (optional, press Enter to skip): ")
    limit = int(input("How many jobs to scrape?: "))

    results = scrape_mphasis(keyword, location, limit)

    if results:
        with open("mphasis_jobs.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Job Title", "Location", "URL"])
            writer.writerows(results)

        print(f"✅ Saved {len(results)} jobs to mphasis_jobs.csv")
    else:
        print("❌ No jobs found.")