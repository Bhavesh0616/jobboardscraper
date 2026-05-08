import os
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options


class SimpleIndeedScraper:

    def __init__(self, country="in"):

        domain_map = {
            "us": "www.indeed.com",
            "uk": "www.indeed.co.uk",
            "in": "in.indeed.com",
            "ca": "ca.indeed.com",
            "au": "au.indeed.com"
        }

        self.base_domain = domain_map.get(country, "in.indeed.com")
        self.base_url = f"https://{self.base_domain}"

    def _create_driver(self):

        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        # 🔥 Persistent profile for login session
        profile_path = os.path.join(os.getcwd(), "indeed_profile")
        options.add_argument(f"user-data-dir={profile_path}")

        driver = webdriver.Chrome(options=options)
        driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        return driver

    def _extract_job_id(self, job_element):

        job_id = job_element.get_attribute("data-jk")
        if job_id:
            return job_id

        try:
            link = job_element.find_element(By.CSS_SELECTOR, "a[href*='jk=']")
            href = link.get_attribute("href")
            match = re.search(r"jk=([a-zA-Z0-9]+)", href)
            if match:
                return match.group(1)
        except:
            pass

        return None

    def _handle_login_if_needed(self, driver):

        current_url = driver.current_url.lower()

        if any(term in current_url for term in
               ["secure.indeed.com", "auth", "login", "signin", "account"]):

            print("\n🔐 Indeed login required.")
            print("Please login manually in the opened browser.")
            print("Waiting for login...")

            while True:
                time.sleep(5)
                current_url = driver.current_url.lower()

                if not any(term in current_url for term in
                           ["secure.indeed.com", "auth", "login", "signin", "account"]):
                    print("✅ Login successful. Resuming scraping.")
                    time.sleep(3)
                    return True

        return True

    def search(self, keyword, location, results_wanted=10, max_pages=5, existing_urls=None):

        if existing_urls is None:
            existing_urls = set()

        driver = self._create_driver()
        jobs_collected = []
        seen = set()

        try:
            for page in range(max_pages):

                if len(jobs_collected) >= results_wanted:
                    break

                start = page * 10
                url = f"{self.base_url}/jobs?q={keyword}&l={location}&start={start}"
                print(f"Indeed Page {page+1}: {url}")

                driver.get(url)
                time.sleep(4)

                self._handle_login_if_needed(driver)

                try:
                    job_cards = WebDriverWait(driver, 10).until(
                        EC.presence_of_all_elements_located(
                            (By.CSS_SELECTOR, "div.job_seen_beacon")
                        )
                    )
                except:
                    print("No jobs found or blocked.")
                    continue

                for job in job_cards:

                    if len(jobs_collected) >= results_wanted:
                        break

                    job_id = self._extract_job_id(job)
                    if not job_id:
                        continue

                    job_url = f"{self.base_url}/viewjob?jk={job_id}"

                    if job_url in seen or job_url in existing_urls:
                        continue

                    seen.add(job_url)

                    try:
                        title = job.find_element(
                            By.CSS_SELECTOR, "h2 span[title]"
                        ).text.strip()
                    except:
                        title = "N/A"

                    try:
                        company = job.find_element(
                            By.CSS_SELECTOR, "span.companyName"
                        ).text.strip()
                    except:
                        company = "N/A"

                    try:
                        location_text = job.find_element(
                            By.CSS_SELECTOR, "div.companyLocation"
                        ).text.strip()
                    except:
                        location_text = "N/A"

                    jobs_collected.append({
                        "title": title,
                        "company": company,
                        "location": location_text,
                        "job_url": job_url,
                        "source": "indeed"
                    })

                time.sleep(3)

        finally:
            driver.quit()

        return jobs_collected[:results_wanted]