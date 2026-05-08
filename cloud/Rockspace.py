import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.options import Options


def scrape_rackspace_jobs(keyword, location, limit):

    from selenium.webdriver.common.keys import Keys

    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=chrome_options
    )

    wait = WebDriverWait(driver, 20)

    # ✅ Open correct Workday page
    driver.get("https://rackspace.wd1.myworkdayjobs.com/External")

    # ---------------- KEYWORD ----------------
    keyword_input = wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, "input[data-automation-id='keywordSearchInput']")
    ))

    keyword_input.clear()
    keyword_input.send_keys(keyword)

    # ---------------- LOCATION ----------------
    if location:
        location_input = wait.until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "input[data-automation-id='searchInput']")
        ))

        location_input.clear()
        location_input.send_keys(location)

        time.sleep(2)

        # ✅ Select first suggestion
        location_input.send_keys(Keys.ARROW_DOWN)
        location_input.send_keys(Keys.ENTER)

    # ---------------- SEARCH ----------------
    search_btn = driver.find_element(By.XPATH, "//button[contains(.,'Search')]")
    search_btn.click()

    time.sleep(5)

    # ---------------- SCRAPE ----------------
    jobs = []

    cards = driver.find_elements(By.CSS_SELECTOR, "li[data-automation-id='jobPosting']")

    for card in cards[:limit]:
        try:
            title = card.find_element(By.CSS_SELECTOR, "a").text
            link = card.find_element(By.CSS_SELECTOR, "a").get_attribute("href")
        except:
            continue

        jobs.append({
            "Title": title,
            "Location": location,
            "Link": link
        })

    driver.quit()

    return jobs