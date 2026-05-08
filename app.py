from flask import Flask, request, jsonify
import sqlite3
import threading
from datetime import datetime

# Import your scrapers
from naukri_scraper import scrape_naukri_jobs
from linkedin import LinkedInScraper
# from indeed import SimpleIndeedScraper  # COMMENT THIS OUT - we'll use the new one
from flask import render_template
from shine import ShineScraper
from kyndril import scrape_kyndryl_jobs
from google import scrape_google_jobs
from intershala import InternshalaScraper
from amazon import AmazonJobsScraper
# from glassdoor_brightdata import GlassdoorBrightDataScraper, IndeedBrightDataScraper  # COMMENT THIS OUT
from config import proxy_manager 
# Import the NEW hybrid scrapers
# from glassdoor import GlassdoorScraper
# from indeed import SimpleIndeedScraper
from indeed import IndeedScraper as SimpleIndeedScraper

# Add your BrightData API key
BRIGHTDATA_API_KEY = "99d368d1-2030-4da0-a187-2987806c4281"

# Rest of your imports remain the same...
from cloud.Mphasis import scrape_mphasis
from cloud.quest import QuestGlobalScraper
from cloud.Rockspace import scrape_rackspace_jobs
from cloud.citiustech_scraper import RippleHireScraper
from cloud.UST_RippleHire_Scraper import scrape_jobs as scrape_ust
from cloud.Zensar_Tech import scrape_zensar_jobs
from cloud.Birlasoft import scrape_birlasoft_jobs
from cloud.Brillio_Scraper import scrape_brillio
from cloud.coforge import CoforgeScraper
from cloud.epam import EPAMScraper
from cloud.hexaware import scrape_hexaware
from cloud.well_found_scraper import scrape_wellfound_jobs

import json
from proxy_manager import ProxyManager

proxy_manager = ProxyManager()

import json
from config import proxy_manager  # Import from config instead

# Load working proxies from single file
with open("working_proxies.json", encoding="utf-8-sig") as f:
    all_proxies = json.load(f)

proxy_manager.load_from_json(all_proxies)
print(f"✅ Loaded {proxy_manager.get_proxy_count()} working proxies")
app = Flask(__name__)
DB = "store.db"


# ---------------- DB INIT ----------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS searches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT,
        location TEXT,
        boards TEXT,
        requested_jobs INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        search_id INTEGER,
        title TEXT,
        company TEXT,
        location TEXT,
        job_url TEXT UNIQUE,
        source TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


# ---------------- SAVE JOB ----------------
def save_job(search_id, job):
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    try:
        c.execute("""
        INSERT INTO jobs (search_id, title, company, location, job_url, source)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            search_id,
            job.get("title"),
            job.get("company"),
            job.get("location"),
            job.get("job_url"),
            job.get("source")
        ))
        conn.commit()
        inserted = True
    except sqlite3.IntegrityError:
        inserted = False

    conn.close()
    return inserted

# ---------------- HOME (UI) ----------------
@app.route("/")
def home():
    return render_template("index.html")


# ---------------- SEARCH ENDPOINT ----------------
@app.route("/search", methods=["POST"])
def search_jobs():
    data = request.json

    keyword = data["keyword"]
    location = data["location"]
    boards = data["boards"]  # list
    time_filter_hours = data.get("time_filter", 0)  # Get time filter, default 0 (no filter)
    linkedin_apply_filter = data.get("linkedin_apply_filter", "all")
    print(f"Time filter: {time_filter_hours} hours")

    if not boards:
       return jsonify({"error": "No job boards selected"}), 400

    total_jobs = int(data["max_jobs"])

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
    INSERT INTO searches (keyword, location, boards, requested_jobs)
    VALUES (?, ?, ?, ?)
    """, (keyword, location, ",".join(boards), total_jobs))

    search_id = c.lastrowid
    conn.commit()
    conn.close()

    base = total_jobs // len(boards)
    remainder = total_jobs % len(boards)


    collected_jobs = []
    new_count = 0
    board_errors = []  # Track errors per board

    # ---------------- ORCHESTRATION ----------------
    for i, board in enumerate(boards):

        # Proper professional distribution
        jobs_for_this_board = base + (1 if i < remainder else 0)

        print(f"{board} → requesting {jobs_for_this_board} jobs")

        if jobs_for_this_board <= 0:
            continue

        if board == "naukri":
            print(f"Naukri: Searching for '{keyword}' in '{location}' with time filter {time_filter_hours} hours")
            
            try:
                jobs = []
                page = 1
                per_page = 20
                max_pages = 10
                
                import time

                while len(jobs) < jobs_for_this_board and page <= max_pages:
                    batch = scrape_naukri_jobs(
                        keyword,
                        location,
                        page=page,
                        per_page=per_page,
                        hours_old=time_filter_hours if time_filter_hours > 0 else None
                    )

                    if not batch:
                        print(f"Naukri: No more jobs found at page {page}")
                        break

                    valid_jobs = [j for j in batch if j.get("title") and j.get("title") != "N/A"]
                    
                    if valid_jobs:
                        jobs.extend(valid_jobs)
                        print(f"Naukri: Page {page} returned {len(valid_jobs)} valid jobs (total: {len(jobs)}/{jobs_for_this_board})")
                    else:
                        print(f"Naukri: Page {page} returned no valid jobs")
                        break

                    page += 1
                    time.sleep(1)

                jobs = jobs[:jobs_for_this_board]
                
                if not jobs:
                    board_errors.append(f"Naukri: No jobs found for '{keyword}' in '{location}'")
                    print(f"⚠️ {board_errors[-1]}")
                
                print(f"Naukri: Final count = {len(jobs)} jobs")
                
            except Exception as e:
                board_errors.append(f"Naukri: Error - {str(e)}")
                print(f"❌ {board_errors[-1]}")
                jobs = []

        elif board == "linkedin":
            try:
                scraper = LinkedInScraper()
                jobs = scraper.scrape_jobs(
                    keyword,
                    location,
                    results_wanted=jobs_for_this_board,
                    hours_old=time_filter_hours if time_filter_hours > 0 else None,
                    apply_filter=linkedin_apply_filter
                )

                jobs = [{
                    "title": j.title,
                    "company": j.company_name,
                    "location": str(j.location),
                    "job_url": j.job_url,
                    "source": "linkedin",
                    "apply_type": getattr(j, "apply_type", "unknown")
                } for j in jobs]
                
                if not jobs:
                    board_errors.append(f"LinkedIn: No jobs found for '{keyword}' in '{location}'")
                    print(f"⚠️ {board_errors[-1]}")
                    
            except Exception as e:
                board_errors.append(f"LinkedIn: Error - {str(e)}")
                print(f"❌ {board_errors[-1]}")
                jobs = []

        elif board == "shine":
            try:
                print(f"Shine: Searching for '{keyword}' in '{location}' with time filter {time_filter_hours} hours")
                
                scraper = ShineScraper()
                
                # Scrape with time filter
                shine_jobs = scraper.scrape(
                    keyword=keyword,
                    location=location,
                    max_pages=10,  # More pages to ensure we find enough
                    max_jobs=jobs_for_this_board,
                    hours_old=time_filter_hours if time_filter_hours > 0 else None
                )
                
                # Remove duplicates by job_url
                unique_jobs = {}
                for job in shine_jobs:
                    if job.get("job_url"):
                        unique_jobs[job["job_url"]] = job
                
                shine_jobs = list(unique_jobs.values())
                
                # Limit results to requested number
                shine_jobs = shine_jobs[:jobs_for_this_board]
                
                # Convert to system format
                jobs = [{
                    "title": j.get("title", "N/A"),
                    "company": j.get("company", "N/A"),
                    "location": j.get("location", location),
                    "job_url": j.get("job_url", "#"),
                    "source": "shine"
                } for j in shine_jobs]
                
                print(f"Shine: Found {len(jobs)} jobs after filtering")
                
            except Exception as e:
                print(f"Error scraping Shine: {e}")
                import traceback
                traceback.print_exc()
                jobs = []

        elif board == "kyndryl":
            try:
                print(f"Kyndryl: Searching for '{keyword}' in '{location}'")
                
                # We want this many NEW jobs
                target_new_jobs = jobs_for_this_board
                collected_kyndryl_jobs = []
                current_page = 1
                max_search_pages = 10
                
                while len(collected_kyndryl_jobs) < target_new_jobs and current_page <= max_search_pages:
                    jobs = scrape_kyndryl_jobs(
                        keyword=keyword,
                        location=location,
                        limit=target_new_jobs * 3,
                        hours_old=None  # CHANGE THIS: Don't filter by time
                    )
                    
                    if not jobs:
                        print(f"Kyndryl: No more jobs found")
                        break
                    
                    # Convert to system format
                    formatted_jobs = []
                    for job in jobs:
                        formatted_jobs.append({
                            "title": job.get("title", "N/A"),
                            "company": job.get("company", "Kyndryl"),
                            "location": job.get("location", location),
                            "job_url": job.get("job_url", "#"),
                            "source": "kyndryl",
                            "posted_date": job.get("posted_date", "")
                        })
                    
                    # Check each job if it's NEW (not in DB)
                    for job in formatted_jobs:
                        if len(collected_kyndryl_jobs) >= target_new_jobs:
                            break
                        
                        # Check if job already exists in DB
                        conn = sqlite3.connect(DB)
                        c = conn.cursor()
                        c.execute("SELECT 1 FROM jobs WHERE job_url = ?", (job.get("job_url"),))
                        exists = c.fetchone() is not None
                        conn.close()
                        
                        if not exists:
                            collected_kyndryl_jobs.append(job)
                            print(f"  ✅ Kyndryl: New job found - {job.get('title', '')[:50]}")
                        else:
                            print(f"  ⏭️ Kyndryl: Duplicate job skipped - {job.get('title', '')[:50]}")
                    
                    current_page += 1
                
                jobs = collected_kyndryl_jobs
                
                if not jobs:
                    board_errors.append(f"Kyndryl: No NEW jobs found for '{keyword}' in '{location}' (found {len(formatted_jobs)} total but all were duplicates)")
                    print(f"⚠️ {board_errors[-1]}")
                else:
                    print(f"✅ Kyndryl: Found {len(jobs)} NEW jobs (searched {current_page-1} pages)")
                
            except Exception as e:
                print(f"Error scraping Kyndryl: {e}")
                import traceback
                traceback.print_exc()
                board_errors.append(f"Kyndryl: Error - {str(e)}")
                jobs = []


        # In app.py, find the glassdoor board section and replace it with:

        elif board == "glassdoor":
            try:
                print(f"🎯 Scraping Glassdoor for '{keyword}' in '{location}'")
                
                # Import the HYBRID scraper
                from glassdoor_hybrid import HybridGlassdoorScraper
                
                conn = sqlite3.connect(DB)
                c = conn.cursor()

                existing_urls = {
                    row[0] for row in c.execute(
                        "SELECT job_url FROM jobs WHERE job_url != ''"
                    ).fetchall()
                }

                conn.close()
                # Create scraper instance
                scraper = HybridGlassdoorScraper(
                    api_key=BRIGHTDATA_API_KEY, 
                    headless=True
                )
                
                # Search for jobs
                jobs = scraper.search_jobs(
                    keyword,
                    location,
                    max_jobs=jobs_for_this_board,
                    existing_urls=existing_urls
                )
                
                # Convert to the format expected by app.py
                formatted_jobs = [{
                    "title": job.get("title", "N/A"),
                    "company": job.get("company", "N/A"),
                    "location": job.get("location", location),
                    "job_url": job.get("job_url", ""),
                    "source": "glassdoor"
                } for job in jobs]
                
                jobs = formatted_jobs
                print(f"✅ Glassdoor returned {len(jobs)} jobs")
                
            except Exception as e:
                print(f"❌ Error scraping Glassdoor: {e}")
                import traceback
                traceback.print_exc()
                jobs = []


        # elif board == "glassdoor":
        #     try:
        #         print(f"🎯 Scraping Glassdoor for '{keyword}' in '{location}'")
                
        #         # Create scraper instance
        #         from glassdoor_playwright import GlassdoorPlaywrightScraper
        #         scraper = GlassdoorPlaywrightScraper(headless=False)
                
        #         # Launch browser
        #         if scraper.launch():
        #             # Search for jobs
        #             if scraper.search_jobs(keyword, location):
        #                 # Scrape jobs
        #                 scraped_jobs = scraper.scrape_jobs(keyword, location, jobs_for_this_board)
                        
        #                 # Convert to system format
        #                 jobs = [{
        #                     "title": job.get("title", "N/A"),
        #                     "company": job.get("company", ""),
        #                     "location": job.get("location", location),
        #                     "job_url": job.get("job_url", "#"),
        #                     "source": "glassdoor"
        #                 } for job in scraped_jobs]
                        
        #                 scraper.close()
        #                 print(f"✅ Glassdoor returned {len(jobs)} jobs")
        #             else:
        #                 scraper.close()
        #                 jobs = []
        #         else:
        #             print("❌ Could not launch browser")
        #             jobs = []
                    
        #     except Exception as e:
        #         print(f"❌ Error scraping Glassdoor: {e}")
        #         import traceback
        #         traceback.print_exc()
        #         jobs = []

        elif board == "google":

            google_jobs = scrape_google_jobs(
                search_query=keyword,
                location=location,
                max_jobs=jobs_for_this_board
            )

            jobs = [{
                "title": j.get("title"),
                "company": j.get("company"),
                "location": j.get("location"),
                "job_url": j.get("url"),
                "source": "google"
            } for j in google_jobs]

        elif board == "mphasis":

            try:

                print(f"Mphasis: Searching for '{keyword}' in '{location}'")

                raw_jobs = scrape_mphasis(
                    keyword,
                    location,
                    jobs_for_this_board
                )

                jobs = [{
                    "title": j[0],
                    "company": "Mphasis",
                    "location": j[1],
                    "job_url": j[2],
                    "source": "mphasis"
                } for j in raw_jobs]

                if not jobs:

                    board_errors.append(
                        f"Mphasis: No jobs found for '{keyword}' in '{location}'"
                    )

                    print(f"⚠️ {board_errors[-1]}")

                else:

                    print(f"✅ Mphasis returned {len(jobs)} jobs")

            except Exception as e:

                print(f"❌ Error scraping Mphasis: {e}")

                board_errors.append(
                    f"Mphasis: Error - {str(e)}"
                )

                jobs = []

        elif board == "quest":

            try:

                conn = sqlite3.connect(DB)

                c = conn.cursor()

                existing_urls = {
                    row[0]
                    for row in c.execute(
                        "SELECT job_url FROM jobs"
                    ).fetchall()
                }

                conn.close()

                scraper = QuestGlobalScraper(
                    keyword,
                    location,
                    jobs_for_this_board,
                    existing_urls
                )

                scraper.scrape_jobs()

                scraper.save()

                raw = scraper.data

                scraper.close()

                jobs = [{
                    "title": j.get("Job Title"),
                    "company": "Quest Global",
                    "location": f"{j.get('City')}, {j.get('State')}, {j.get('Country')}",
                    "job_url": j.get("Job URL"),
                    "source": "quest"
                } for j in raw]

                if not jobs:

                    board_errors.append(
                        f"Quest: No jobs found for '{keyword}' in '{location}'"
                    )

                    print(f"⚠️ {board_errors[-1]}")

                else:

                    print(f"✅ Quest returned {len(jobs)} jobs")

            except Exception as e:

                print(f"❌ Quest scraper error: {e}")

                board_errors.append(
                    f"Quest: Error - {str(e)}"
                )

                jobs = []

        elif board == "rackspace":

            raw = scrape_rackspace_jobs(keyword, location, jobs_for_this_board)

            jobs = [{
                "title": j["Title"],
                "company": "Rackspace",
                "location": j["Location"],
                "job_url": j["Link"],
                "source": "rackspace"
            } for j in raw]

        elif board == "ust":

            raw = scrape_ust(keyword, location, None, jobs_for_this_board)

            jobs = [{
                "title": j[0],
                "company": "UST",
                "location": j[1],
                "job_url": j[2],
                "source": "ust"
            } for j in raw]

        # In app.py, find the hexaware board section and replace with:

        elif board == "hexaware":
            try:
                print(f"Starting Hexaware scraper for {jobs_for_this_board} jobs")
                print(f"Searching for: keyword='{keyword}', location='{location}'")
                
                jobs_raw = scrape_hexaware(keyword, location, jobs_for_this_board)
                
                print(f"Hexaware raw data count: {len(jobs_raw)}")
                
                if not jobs_raw:
                    print("⚠️ Hexaware: No jobs found matching criteria")
                    jobs = []
                else:
                    jobs = [{
                        "title": job.get("Job Title", "N/A"),
                        "company": job.get("Company", "Hexaware"),
                        "location": job.get("Location", location),
                        "job_url": job.get("URL", "#"),
                        "source": "hexaware"
                    } for job in jobs_raw]
                    
                    print(f"✅ Hexaware scraped {len(jobs)} matching jobs")
            except Exception as e:
                print(f"❌ Error scraping Hexaware: {e}")
                import traceback
                traceback.print_exc()
                jobs = []

       

        # Add this in the board conditions (add before the else block)
        elif board == "citiustech":
            try:
                print(f"Starting Citiustech scraper for {jobs_for_this_board} jobs")
                print(f"Searching for: keyword='{keyword}', location='{location}'")
                
                conn = sqlite3.connect(DB)

                c = conn.cursor()

                existing_urls = {
                    row[0]
                    for row in c.execute(
                        "SELECT job_url FROM jobs"
                    ).fetchall()
                }

                conn.close()

                scraper = RippleHireScraper(
                    job_title=keyword or None,
                    location=location or None,
                    experience=None,
                    limit=jobs_for_this_board,
                    existing_urls=existing_urls
                )
                
                if scraper.open_page():
                    scraper.scrape_jobs()
                    scraper.save_csv()  # Optional: saves to file
                    
                    # Convert to system format
                    jobs = [{
                        "title": job.title,
                        "company": "Citiustech",
                        "location": job.location,
                        "job_url": job.url,
                        "source": "citiustech"
                    } for job in scraper.jobs]
                    
                    scraper.close()
                    print(f"✅ Citiustech scraped {len(jobs)} jobs")
                else:
                    print("⚠️ Citiustech: No jobs found matching criteria")
                    jobs = []
                    
            except Exception as e:
                print(f"❌ Error scraping Citiustech: {e}")
                import traceback
                traceback.print_exc()
                jobs = []

        # Remove the duplicate hexaware entry (there were two in your app.py)

        elif board == "birlasoft":

            try:

                print(f"Birlasoft: Searching for '{keyword}' in '{location}'")

                conn = sqlite3.connect(DB)

                c = conn.cursor()

                existing_urls = {
                    row[0]
                    for row in c.execute(
                        "SELECT job_url FROM jobs"
                    ).fetchall()
                }

                conn.close()

                raw_jobs = scrape_birlasoft_jobs(
                    keyword,
                    location,
                    jobs_for_this_board,
                    existing_urls
                )

                jobs = [{
                    "title": j.get("Title", "N/A"),
                    "company": "Birlasoft",
                    "location": j.get("Location", location),
                    "job_url": j.get("URL", "#"),
                    "source": "birlasoft"
                } for j in raw_jobs]

                if not jobs:

                    board_errors.append(
                        f"Birlasoft: No jobs found for '{keyword}' in '{location}'"
                    )

                    print(f"⚠️ {board_errors[-1]}")

                else:

                    print(f"✅ Birlasoft returned {len(jobs)} jobs")

            except Exception as e:

                print(f"❌ Error scraping Birlasoft: {e}")

                board_errors.append(
                    f"Birlasoft: Error - {str(e)}"
                )

                jobs = []

        elif board == "brillio":
            try:
                print(f"Starting Brillio scraper for {jobs_for_this_board} jobs")
                print(f"Searching for: keyword='{keyword}', location='{location}'")
                
                # Pass the city directly - the scraper will map it to country
                # and then filter results to only this city
                jobs_raw = scrape_brillio(
                    search_title=keyword, 
                    target_city=location, 
                    limit=jobs_for_this_board,
                    max_pages=50  # Safety limit
                )
                
                jobs = [{
                    "title": job[0],  # Job Title
                    "company": "Brillio",
                    "location": job[1],  # Location
                    "job_url": job[2],  # Job URL
                    "source": "brillio"
                } for job in jobs_raw]
                
                print(f"✅ Brillio scraped {len(jobs)} jobs matching '{keyword}' in '{location}'")
                
            except Exception as e:
                print(f"❌ Error scraping Brillio: {e}")
                import traceback
                traceback.print_exc()
                jobs = []

        # In app.py, update the encora board section:

        elif board == "coforge":

            try:

                print(f"Starting Coforge scraper for {jobs_for_this_board} jobs")

                print(f"Searching for: keyword='{keyword}', location='{location}'")

                scraper = CoforgeScraper(
                    keyword,
                    location,
                    jobs_for_this_board
                )

                if scraper.open_page():

                    if scraper.search_jobs():

                        scraper.scrape_jobs()

                        scraper.save_csv()

                        jobs = [{
                            "title": job.title,
                            "company": "Coforge",
                            "location": job.location,
                            "job_url": job.url,
                            "source": "coforge"
                        } for job in scraper.jobs]

                        print(f"✅ Coforge scraped {len(jobs)} jobs")

                    else:

                        print("⚠️ Coforge search failed")

                        jobs = []

                    scraper.close()

                else:

                    print("⚠️ Coforge page failed")

                    jobs = []

            except Exception as e:

                print(f"❌ Error scraping Coforge: {e}")

                import traceback

                traceback.print_exc()

                jobs = []

        elif board == "epam":
            try:
                # Initialize EPAM scraper
                scraper = EPAMScraper(keyword, location, jobs_for_this_board)
                
                # Collect links and scrape details
                links = scraper.collect_job_links()
                scraper.scrape_details(links)
                
                # Convert to system format
                jobs = [{
                    "title": job.get("Job Title", "N/A"),
                    "company": "EPAM",
                    "location": job.get("Location", location),
                    "job_url": job.get("Job URL", "#"),
                    "source": "epam"
                } for job in scraper.data]
                
                scraper.close()
                print(f"EPAM scraped {len(jobs)} jobs")
            except Exception as e:
                print(f"Error scraping EPAM: {e}")
                jobs = []

        elif board == "hexaware":
            try:
                jobs_raw = scrape_hexaware(keyword, location, jobs_for_this_board)
                
                jobs = [{
                    "title": job.get("Job Title", "N/A"),
                    "company": "Hexaware",
                    "location": job.get("Location", location),
                    "job_url": job.get("URL", "#"),
                    "source": "hexaware"
                } for job in jobs_raw]
                
                print(f"Hexaware scraped {len(jobs)} jobs")
            except Exception as e:
                print(f"Error scraping Hexaware: {e}")
                jobs = []


        elif board == "zensar":
            try:
                print(f"Starting Zensar scraper for {jobs_for_this_board} jobs")
                print(f"Searching for: keyword='{keyword}', location='{location}'")
                
                raw = scrape_zensar_jobs(keyword, location, jobs_for_this_board)

                jobs = [{
                    "title": j.get("Title", "N/A"),
                    "company": "Zensar",
                    "location": j.get("Location", location),
                    "job_url": j.get("URL", "#"),
                    "source": "zensar"
                } for j in raw]
                
                print(f"✅ Zensar scraped {len(jobs)} jobs matching '{keyword}' in '{location}'")
                
            except Exception as e:
                print(f"❌ Error scraping Zensar: {e}")
                import traceback
                traceback.print_exc()
                jobs = []

        elif board == "internshala":
            try:
                scraper = InternshalaScraper()
                
                print(f"Internshala: Looking for {jobs_for_this_board} '{keyword}' jobs in {location}")
                if time_filter_hours > 0:
                    print(f"⏰ Internshala: Filtering jobs within last {time_filter_hours} hours")
                
                intern_jobs = scraper.scrape(
                    location=location,
                    keyword=keyword,
                    max_pages=30,
                    max_jobs=jobs_for_this_board,
                    hours_old=time_filter_hours if time_filter_hours > 0 else None
                )
                
                # Deduplicate by URL
                unique_jobs = {}
                for job in intern_jobs:
                    url = job.get("applylink", "")
                    if url and url not in unique_jobs:
                        unique_jobs[url] = job
                
                intern_jobs = list(unique_jobs.values())
                
                jobs = [{
                    "title": j.get("title", "N/A"),
                    "company": j.get("companyname", "N/A"),
                    "location": j.get("location", location),
                    "job_url": j.get("applylink", "#"),
                    "source": "internshala"
                } for j in intern_jobs]
                
                # Add error if no jobs found
                if not jobs:
                    board_errors.append(f"Internshala: No jobs found for '{keyword}' in '{location}'")
                    print(f"⚠️ {board_errors[-1]}")
                    if time_filter_hours > 0:
                        print(f"   within last {time_filter_hours} hours")
                
                print(f"✅ Internshala: Found {len(jobs)} jobs matching '{keyword}' in {location}")
                if time_filter_hours > 0:
                    print(f"   within last {time_filter_hours} hours")
                
            except Exception as e:
                error_msg = f"Internshala: Error - {str(e)}"
                board_errors.append(error_msg)
                print(f"❌ {error_msg}")
                import traceback
                traceback.print_exc()
                jobs = []

        # Add this block where other board conditions are (after the else block for indeed, before the else block)
        elif board == "wellfound":
            try:
                print(f"Starting Wellfound scraper for {jobs_for_this_board} jobs")
                
                # 🔥 Fetch existing URLs to avoid duplicates (like Indeed does)
                conn = sqlite3.connect(DB)
                c = conn.cursor()
                existing_urls = {
                    row[0] for row in c.execute("SELECT job_url FROM jobs").fetchall()
                }
                conn.close()
                
                jobs = scrape_wellfound_jobs(
                    keyword, 
                    location, 
                    jobs_for_this_board,
                    existing_urls=existing_urls  # Pass existing URLs
                )
                
                # Ensure consistent format
                formatted_jobs = []
                for job in jobs:
                    formatted_jobs.append({
                        "title": job.get("title", "N/A"),
                        "company": job.get("company", "Wellfound"),
                        "location": job.get("location", location),
                        "job_url": job.get("job_url", "#"),
                        "source": "wellfound"
                    })
                jobs = formatted_jobs
                print(f"Wellfound scraped {len(jobs)} new jobs")
            except Exception as e:
                print(f"Error scraping Wellfound: {e}")
                import traceback
                traceback.print_exc()
                jobs = []


        elif board == "indeed":
            try:
                location_lower = location.lower()
                
                # Country Detection
                if any(k in location_lower for k in ["india", "bangalore", "bengaluru", "mumbai", "delhi", "chennai", "kolkata", "hyderabad", "pune", "gurgaon", "noida", "ahmedabad"]):
                    country = "in"
                elif any(k in location_lower for k in ["uk", "london", "england"]):
                    country = "uk"
                elif "canada" in location_lower:
                    country = "ca"
                elif "australia" in location_lower:
                    country = "au"
                else:
                    country = "us"
                
                print(f"🌍 Indeed country selected: {country}")
                
                # Fetch existing URLs to avoid duplicates
                conn = sqlite3.connect(DB)
                c = conn.cursor()
                existing_urls = {
                    row[0] for row in c.execute("SELECT job_url FROM jobs").fetchall()
                }
                conn.close()
                
                # Use HYBRID scraper (JS first, Python fallback)
                from indeed_hybrid import HybridIndeedScraper
                scraper = HybridIndeedScraper(country=country, headless=True)
                
                jobs = scraper.search(
                    keyword=keyword,
                    location=location,
                    results_wanted=jobs_for_this_board,
                    max_pages=3,
                    existing_urls=existing_urls
                )
                
                if not jobs:
                    board_errors.append(f"Indeed: No jobs found for '{keyword}' in '{location}'")
                    print(f"⚠️ {board_errors[-1]}")
                
                print(f"✅ Indeed returned {len(jobs)} jobs")
                
            except Exception as e:
                board_errors.append(f"Indeed: Error - {str(e)}")
                print(f"❌ {board_errors[-1]}")
                jobs = []


        for job in jobs:
            job["source"] = board
            
            inserted = save_job(search_id, job)

            if inserted:
                collected_jobs.append(job)
                new_count += 1
            else:
                print(f"  ⏭️ {board}: Duplicate job skipped - {job.get('title', '')[:50]}")

        # After processing all boards, if we didn't get enough jobs, log it
        if len(collected_jobs) < total_jobs:
            print(f"⚠️ Wanted {total_jobs} jobs but only got {len(collected_jobs)} new jobs")
            print(f"   The remaining {total_jobs - len(collected_jobs)} jobs were duplicates already in database")

    # ---------------- AUTO-COMPENSATION LOGIC ----------------

    # ---------------- AUTO-COMPENSATION LOGIC - DISABLED ----------------
    # Removed compensation jobs as requested - if a board returns no jobs, it returns none
    # No automatic filling from LinkedIn

    remaining = total_jobs - len(collected_jobs)
    if remaining > 0:
        print(f"⚠ {remaining} jobs missing from selected boards. No compensation jobs will be added.")

    # ---------------- FINAL RESPONSE ----------------

    return jsonify({
        "requested": total_jobs,
        "total_returned": len(collected_jobs),
        "new_saved": new_count,
        "jobs": collected_jobs,
        "errors": board_errors  # Add errors to response
    })


# ---------------- HISTORY ----------------
@app.route("/history")
def history():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("SELECT id, keyword, location, created_at FROM searches ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()

    return jsonify([
        {
            "id": r[0],
            "keyword": r[1],
            "location": r[2],
            "created_at": r[3]
        } for r in rows
    ])


@app.route("/history/<int:search_id>")
def history_jobs(search_id):
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
    SELECT title, company, location, job_url, source FROM jobs
    WHERE search_id = ?
    """, (search_id,))

    rows = c.fetchall()
    conn.close()

    return jsonify([
        {
            "title": r[0],
            "company": r[1],
            "location": r[2],
            "job_url": r[3],
            "source": r[4]
        }
        for r in rows
    ])


if __name__ == "__main__":
    init_db()
    app.run(debug=True, use_reloader=False)