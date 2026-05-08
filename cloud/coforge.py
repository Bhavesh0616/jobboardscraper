import csv
import time
from dataclasses import dataclass
from typing import List

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from webdriver_manager.chrome import ChromeDriverManager


BASE_URL = "https://careers.coforge.com/coforge/"


@dataclass
class Job:
    title: str
    location: str
    url: str


class CoforgeScraper:

    def __init__(self, keyword: str, location: str, limit: int):

        self.keyword = keyword.strip() if keyword else ""
        self.location = location.strip() if location else ""
        self.limit = limit

        self.jobs: List[Job] = []

        self.driver = self._setup_driver()
        self.wait = WebDriverWait(self.driver, 30)

    def _setup_driver(self):

        options = Options()

        options.add_argument("--start-maximized")
        options.add_argument("--disable-blink-features=AutomationControlled")

        options.add_experimental_option(
            "excludeSwitches",
            ["enable-automation"]
        )

        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=options
        )

        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return driver

    def open_page(self):

        print(f"Opening: {BASE_URL}")

        self.driver.get(BASE_URL)

        self.wait.until(
            EC.presence_of_element_located(
                (
                    By.CSS_SELECTOR,
                    "input[placeholder='Enter keywords to search']"
                )
            )
        )

        time.sleep(3)

        print("Page loaded successfully.")

        return True

    def search_jobs(self):

        try:

            search_input = self.driver.find_element(
                By.CSS_SELECTOR,
                "input[placeholder='Enter keywords to search']"
            )

            search_input.clear()

            time.sleep(1)

            search_input.send_keys(self.keyword)

            print(f"✅ Entered keyword: {self.keyword}")

            time.sleep(1)

            search_input.send_keys(Keys.ENTER)

            print("✅ Pressed ENTER to search")

            time.sleep(5)

            return True

        except Exception as e:

            print(f"❌ Search failed: {e}")

            return False

    def keyword_match(self, title: str):

        title_lower = title.lower()

        keyword_words = self.keyword.lower().split()

        for word in keyword_words:

            if len(word) >= 3 and word in title_lower:
                return True

        return False

    def location_match(self, location_text: str):

        location_text = location_text.lower()

        requested = self.location.lower()

        if requested == "bangalore":

            return (
                "bangalore" in location_text
                or
                "bengaluru" in location_text
            )

        if requested == "bengaluru":

            return (
                "bengaluru" in location_text
                or
                "bangalore" in location_text
            )

        return requested in location_text

    def scrape_jobs(self):

        self.wait.until(
            EC.presence_of_all_elements_located(
                (By.TAG_NAME, "mat-card")
            )
        )

        time.sleep(3)

        cards = self.driver.find_elements(
            By.TAG_NAME,
            "mat-card"
        )

        print(f"\n📋 Found {len(cards)} total cards")

        collected = 0

        for index in range(len(cards)):

            if collected >= self.limit:
                break

            try:

                cards = self.driver.find_elements(
                    By.TAG_NAME,
                    "mat-card"
                )

                card = cards[index]

                full_text = card.text.strip()

                if not full_text:
                    continue

                try:
                    title = card.find_element(
                        By.TAG_NAME,
                        "mat-card-title"
                    ).text.strip()

                except:
                    continue

                lines = full_text.split("\n")

                location = "Unknown"

                if len(lines) >= 2:
                    location = lines[1].strip()

                if not self.keyword_match(title):

                    print(f"⏭️ Keyword mismatch skipped: {title}")

                    continue

                if not self.location_match(location):

                    print(f"⏭️ Location mismatch skipped: {title} | {location}")

                    continue

                print(f"\n✅ MATCH FOUND")
                print(f"Title: {title}")
                print(f"Location: {location}")

                apply_btn = card.find_element(
                    By.CSS_SELECTOR,
                    "button[data-testid='job-apply-btn']"
                )

                self.driver.execute_script(
                    "arguments[0].scrollIntoView({block: 'center'});",
                    apply_btn
                )

                time.sleep(1)

                self.driver.execute_script(
                    "arguments[0].click();",
                    apply_btn
                )

                time.sleep(4)

                url = self.driver.current_url

                self.jobs.append(
                    Job(
                        title=title,
                        location=location,
                        url=url
                    )
                )

                collected += 1

                print(f"✔ Scraped: {title}")

                self.driver.back()

                time.sleep(4)

                self.wait.until(
                    EC.presence_of_all_elements_located(
                        (By.TAG_NAME, "mat-card")
                    )
                )

            except Exception as e:

                print(f"⚠️ Skipping card: {e}")

        print(f"\n📊 Total jobs scraped: {len(self.jobs)}")

    def save_csv(self, filename="coforge_jobs.csv"):

        if not self.jobs:

            print("❌ No data to save")

            return

        with open(filename, "w", newline="", encoding="utf-8") as f:

            writer = csv.writer(f)

            writer.writerow([
                "Job Title",
                "Location",
                "Job URL"
            ])

            for job in self.jobs:

                writer.writerow([
                    job.title,
                    job.location,
                    job.url
                ])

        print(f"\n✅ Saved {len(self.jobs)} jobs to {filename}")

    def close(self):

        self.driver.quit()


if __name__ == "__main__":

    keyword = input("Keyword: ")
    location = input("Location: ")
    limit = int(input("Limit: "))

    scraper = CoforgeScraper(
        keyword,
        location,
        limit
    )

    if scraper.open_page():

        if scraper.search_jobs():

            scraper.scrape_jobs()

            scraper.save_csv()

    scraper.close()