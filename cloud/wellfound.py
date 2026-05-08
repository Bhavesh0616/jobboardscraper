import asyncio
import random
import pandas as pd
from playwright.async_api import async_playwright

# ---------- INPUT ----------
keyword = input("Enter job role (e.g. software engineer): ").strip()
location_input = input("Enter location (e.g. bangalore urban): ").strip()
num_jobs = int(input("Enter number of jobs needed: ").strip())


# ---------- HELPERS ----------
def format_slug(text):
    return text.lower().replace(" ", "-")


role_slug = format_slug(keyword)
location_slug = format_slug(location_input)

url = f"https://wellfound.com/role/l/{role_slug}/{location_slug}"

print(f"\n🔗 Scraping URL: {url}\n")


# ---------- SCRAPER ----------
async def scrape():
    jobs = []
    seen_links = set()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=False,
            args=["--disable-blink-features=AutomationControlled"]
        )

        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        page = await context.new_page()

        # Go to page
        await page.goto(url, timeout=60000)

        # Wait + behave like human
        await page.wait_for_timeout(random.randint(3000, 5000))
        await page.mouse.move(random.randint(100, 500), random.randint(100, 500))

        # Wait for jobs to appear
        await page.wait_for_selector("a[href*='/jobs/']", timeout=20000)

        last_height = 0

        while len(jobs) < num_jobs:
            cards = await page.query_selector_all("a[href*='/jobs/']")

            for card in cards:
                try:
                    link = await card.get_attribute("href")

                    if not link or "/jobs/" not in link:
                        continue

                    job_url = "https://wellfound.com" + link

                    if job_url in seen_links:
                        continue

                    title = await card.inner_text()

                    jobs.append({
                        "title": title.strip(),
                        "link": job_url
                    })

                    seen_links.add(job_url)

                    print(f"✅ {title.strip()}")

                    if len(jobs) >= num_jobs:
                        break

                except:
                    continue

            # Scroll slowly (human-like)
            await page.mouse.wheel(0, random.randint(2000, 4000))
            await page.wait_for_timeout(random.randint(2000, 4000))

            # Stop if page not loading more
            new_height = await page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                print("⚠️ No more new jobs loading")
                break
            last_height = new_height

        await browser.close()

    return jobs


# ---------- RUN ----------
results = asyncio.run(scrape())

# ---------- SAVE ----------
if results:
    df = pd.DataFrame(results)
    df.to_csv("wellfound_jobs.csv", index=False)
    print(f"\n🎯 Saved {len(results)} jobs to wellfound_jobs.csv")
else:
    print("❌ No jobs found")

