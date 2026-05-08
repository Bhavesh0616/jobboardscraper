# import undetected_chromedriver as uc
# from selenium.webdriver.common.by import By
# import time


# def scrape_google_jobs(search_query, location, max_jobs=10):

#     skill = search_query.strip().replace(' ', '+')
#     place = location.strip().replace(' ', '+')

#     options = uc.ChromeOptions()
#     options.add_argument('--no-sandbox')
#     options.add_argument('--disable-dev-shm-usage')
#     options.add_argument('--disable-blink-features=AutomationControlled')
#     options.add_argument('--disable-extensions')
#     options.add_argument('--disable-infobars')
#     options.add_argument('--start-maximized')

#     driver = uc.Chrome(options=options)
#     driver.implicitly_wait(10)

#     jobs_data = []

#     try:
#         url = f"https://www.google.com/search?q={skill}+jobs&l={place}&ibp=htl;jobs"
#         driver.get(url)
#         time.sleep(3)

#         jobs = driver.find_elements(By.CSS_SELECTOR, "[jsname='t9oc1']")

#         for job in jobs[:max_jobs]:

#             try:
#                 title = job.text.split('\n')[0]
#                 link_elem = job.find_element(By.TAG_NAME, "a")
#                 link = link_elem.get_attribute('href')

#                 jobs_data.append({
#                     "title": title,
#                     "company": "N/A",
#                     "location": location,
#                     "url": link
#                 })

#             except:
#                 continue

#         return jobs_data

#     finally:
#         driver.quit()

# # ---------------- CLI MODE (OPTIONAL) ----------------

# if __name__ == "__main__":

#     skill = input("Enter Skill: ")
#     place = input("Enter Location: ")
#     pages = int(input("Pages (1-3): "))

#     results = scrape_google_jobs(skill, place, pages * 10)

#     print("\nResults:")
#     for r in results:
#         print(r)

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time


def scrape_google_jobs(search_query, location, max_jobs=10):

    skill = search_query.strip().replace(" ", "+")
    place = location.strip().replace(" ", "+")

    options = uc.ChromeOptions()
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")

    driver = uc.Chrome(options=options)
    wait = WebDriverWait(driver, 15)

    jobs_data = []

    try:
        url = f"https://www.google.com/search?q={skill}+jobs+in+{place}&ibp=htl;jobs"
        print("Opening:", url)

        driver.get(url)
        time.sleep(5)

        print("Page title:", driver.title)

        # Try multiple possible selectors (Google keeps changing DOM)
        possible_selectors = [
            "div[role='treeitem']",
            "div[role='listitem']",
            "g-card",
            "div[jscontroller]"
        ]

        job_cards = []

        for selector in possible_selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                if len(elements) > 5:
                    job_cards = elements
                    print(f"Using selector: {selector}")
                    break
            except:
                continue

        if not job_cards:
            print("⚠ No job cards found. Google layout may have changed.")
            return []

        print(f"Found {len(job_cards)} job cards")

        for card in job_cards[:max_jobs]:

            try:
                text_lines = card.text.strip().split("\n")

                if not text_lines:
                    continue

                title = text_lines[0]
                company = text_lines[1] if len(text_lines) > 1 else "N/A"

                jobs_data.append({
                    "title": title,
                    "company": company,
                    "location": location,
                    "url": driver.current_url
                })

            except Exception as e:
                print("Error extracting card:", e)
                continue

        return jobs_data

    except TimeoutException:
        print("❌ Google loading timeout.")
        return []

    except Exception as e:
        print("❌ Google scraper crashed:", e)
        return []

    finally:
        driver.quit()


# ---------------- CLI TEST MODE ----------------
if __name__ == "__main__":

    skill = input("Enter Skill: ")
    place = input("Enter Location: ")
    max_jobs = int(input("Max jobs: "))

    results = scrape_google_jobs(skill, place, max_jobs)

    print("\nResults:")
    for r in results:
        print(r)