import csv
import time
from dataclasses import dataclass
from typing import List, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager


# ==========================
# 🔗 BASE TOKEN URL
# Replace token if expired
# ==========================

BASE_URL = "https://citiustech.ripplehire.com/candidate/?token=bCKlfz3OO8vQIgiM2vuI&source=CAREERSITE"


# ==========================
# 📦 DATA STRUCTURE
# ==========================

@dataclass
class Job:
    title: str
    url: str
    location: str = "Not Found"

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

# ==========================
# 🚀 SCRAPER CLASS
# ==========================

class RippleHireScraper:

    def __init__(
        self,
        job_title: Optional[str] = None,
        location: Optional[str] = None,
        experience: Optional[str] = None,
        limit: int = 5,
        existing_urls=None
    ):
        self.job_title = job_title
        self.location = location
        self.experience = experience
        self.limit = limit
        self.jobs: List[Job] = []
        self.existing_urls = existing_urls or set()

        self.driver = self._setup_driver()
        self.wait = WebDriverWait(self.driver, 20)

    # ==========================
    # 🔐 Anti Detection Setup
    # ==========================

    def _setup_driver(self):
        options = Options()
        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )

        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return driver

    # ==========================
    # 🌐 BUILD FILTERED URL
    # ==========================

    def build_url(self):
        url = BASE_URL + "#list"
        filters = []

        if self.job_title:
            filters.append(f"search={self.job_title}")

        # Note: Location is handled via UI interaction, not URL parameter
        # because RippleHire uses checkbox-based location filtering

        if self.experience:
            filters.append(f"exp={self.experience}")

        if filters:
            url += "/" + "&".join(filters)

        return url

    # ==========================
    # 📍 APPLY LOCATION FILTER
    # ==========================

    def apply_location_filter(self, target_location: str) -> bool:

        if not target_location:
            return True

        for current_location in get_location_variants(target_location):

            print(f"📍 Trying location: {current_location}")

            try:

                location_btn = self.wait.until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//*[normalize-space(text())='Location']")
                    )
                )

                location_btn.click()

                time.sleep(2)

                search_input = self.wait.until(
                    EC.presence_of_element_located(
                        (
                            By.CSS_SELECTOR,
                            "input[placeholder*='Search Location'], input[type='search']"
                        )
                    )
                )

                search_input.clear()

                time.sleep(1)

                for char in current_location:
                    search_input.send_keys(char)
                    time.sleep(0.08)

                time.sleep(3)

                location_options = self.driver.find_elements(
                    By.XPATH,
                    f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{current_location.lower()}')]"
                )

                for opt in location_options:

                    text = opt.text.lower()

                    if current_location.lower() in text:

                        print(f"📍 Found location option: {opt.text}")

                        self.driver.execute_script(
                            "arguments[0].click();",
                            opt
                        )

                        time.sleep(5)

                        location_btn.click()

                        print(f"✅ Location filter applied: {current_location}")

                        return True

            except Exception as e:

                try:
                    self.driver.refresh()
                    time.sleep(5)
                except:
                    pass

                print(f"❌ Location attempt failed: {current_location} | {e}")

        return False

    # ==========================
    # 🌐 OPEN PAGE
    # ==========================

    def open_page(self):
        final_url = self.build_url()
        print("Opening:", final_url)

        self.driver.get(final_url)

        try:
            self.wait.until(
                EC.presence_of_element_located((By.XPATH, "//a[contains(@href,'detail/job')]"))
            )
            print("Page loaded successfully.")
            time.sleep(2)  # Extra wait for dynamic content

            # Apply location filter if specified
            if self.location:
                success = self.apply_location_filter(self.location)
                if not success:
                    print(f"⚠️ Could not apply location filter for '{self.location}'. No jobs will be scraped.")
                    return False
                time.sleep(2)  # Wait for filtered results to load

            return True

        except Exception as e:
            print(f"⚠ Page may not have loaded: {e}")
            return False

    # ==========================
    # 🔍 SCRAPE JOBS
    # ==========================

    def scrape_jobs(self):

        try:

            time.sleep(5)

            cards = self.driver.find_elements(
                By.CSS_SELECTOR,
                ".job-card, li, .card, .job-item"
            )

            if not cards:

                cards = self.driver.find_elements(
                    By.XPATH,
                    "//a[contains(@href,'detail/job')]"
                )

            print(f"📦 Visible cards found: {len(cards)}")

            seen = set()

            for card in cards:

                if len(self.jobs) >= self.limit:
                    break

                try:

                    if card.tag_name == "a":

                        link = card

                    else:

                        link = card.find_element(
                            By.XPATH,
                            ".//a[contains(@href,'detail/job')]"
                        )

                    title = link.text.strip()

                    url = link.get_attribute("href")

                    full_text = card.text.lower()

                    if not title or not url:
                        continue

                    if url in seen:
                        continue

                    if url in self.existing_urls:

                        print(f"⏭️ Duplicate skipped: {title}")

                        continue

                    # KEYWORD VALIDATION
                    if self.job_title:

                        if not title_matches_keyword(
                            title,
                            self.job_title
                        ):

                            continue

                    # LOCATION VALIDATION
                    if self.location:

                        location_variants = get_location_variants(
                            self.location
                        )

                        if not any(
                            loc.lower() in full_text
                            for loc in location_variants
                        ):

                            continue

                    seen.add(url)

                    self.jobs.append(
                        Job(
                            title=title,
                            url=url,
                            location=self.location
                        )
                    )

                    print(f"✔ Scraped: {title}")

                except Exception as e:

                    print(f"⚠️ Card parse error: {e}")

            print(f"\n📊 Total jobs scraped: {len(self.jobs)}")

        except Exception as e:

            print(f"❌ Scraping error: {e}")

    # ==========================
    # 💾 SAVE CSV
    # ==========================

    def save_csv(self, filename="citiustech_jobs.csv"):
        if not self.jobs:
            print("No data to save.")
            return

        with open(filename, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["Job Title", "Location", "Job URL"])

            for job in self.jobs:
                writer.writerow([job.title, job.location, job.url])

        print(f"\n✅ Saved {len(self.jobs)} jobs to {filename}")

    # ==========================
    # 🧹 CLOSE
    # ==========================

    def close(self):
        self.driver.quit()


# ==========================
# 🏁 MAIN
# ==========================

if __name__ == "__main__":

    print("\n⚠ Location examples: Bangalore, Pune, Chennai, Mumbai, etc.\n")

    job_title = input("Enter job title (optional): ")
    location = input("Enter location (optional): ")
    experience = input("Enter experience in years (optional): ")
    limit = int(input("How many jobs to scrape?: "))

    scraper = RippleHireScraper(
        job_title=job_title or None,
        location=location or None,
        experience=experience or None,
        limit=limit
    )

    if scraper.open_page():
        scraper.scrape_jobs()
        scraper.save_csv()
    else:
        print("❌ Failed to load page or apply filters")

    scraper.close()