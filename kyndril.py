# ====================== kyndril.py ======================
import requests
import csv
import time
from datetime import datetime, timedelta
import re

BASE_URL = "https://kyndryl.wd5.myworkdayjobs.com"
CAREER_PATH = "/en-US/KyndrylProfessionalCareers"
SEARCH_API = f"{BASE_URL}/wday/cxs/kyndryl/KyndrylProfessionalCareers/jobs"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


# ---------------------------------------------------------
# PARSE POSTED DATE FROM KYNDRYL
# ---------------------------------------------------------
def parse_posted_date(date_text):
    """
    Parse Kyndryl date strings like:
    - "Today"
    - "Posted Today"
    - "Posted 1 Day Ago"
    - "Posted 2 Days Ago"
    - "Posted 30+ Days Ago" (treat as >30 days)
    - "Posted 30+ Days Ago" (plus sign means older)
    - "1 day ago"
    - "2 days ago"
    - "30+ days ago"
    - "1 week ago"
    - "2 weeks ago"
    - "1 month ago"
    """
    if not date_text:
        return None
    
    date_text = date_text.lower().strip()
    
    # Remove "posted" prefix if present
    date_text = re.sub(r'^posted\s*', '', date_text)
    
    now = datetime.now()
    
    # Check for "Today"
    if 'today' in date_text:
        return now
    
    # Check for "30+ Days Ago" or similar (plus sign means older than the number)
    plus_match = re.search(r'(\d+)\+\s+days?\s+ago', date_text)
    if plus_match:
        value = int(plus_match.group(1))
        # For "30+ Days Ago", return a date older than the filter (so it gets filtered out)
        # Return a date that is definitely older than any reasonable filter
        return now - timedelta(days=value + 1)
    
    # Handle weeks
    week_match = re.search(r'(\d+)\s+weeks?\s+ago', date_text)
    if week_match:
        value = int(week_match.group(1))
        return now - timedelta(days=value * 7)
    
    # Handle months (approximate as 30 days)
    month_match = re.search(r'(\d+)\s+months?\s+ago', date_text)
    if month_match:
        value = int(month_match.group(1))
        return now - timedelta(days=value * 30)
    
    # Patterns for days, hours, minutes
    patterns = [
        (r'(\d+)\s+days?\s+ago', 'day'),
        (r'(\d+)\s+day\s+ago', 'day'),
        (r'(\d+)\s+hours?\s+ago', 'hour'),
        (r'(\d+)\s+hour\s+ago', 'hour'),
        (r'(\d+)\s+minutes?\s+ago', 'minute'),
        (r'(\d+)\s+minute\s+ago', 'minute'),
    ]
    
    for pattern, unit in patterns:
        match = re.search(pattern, date_text)
        if match:
            value = int(match.group(1))
            if unit == 'day':
                return now - timedelta(days=value)
            elif unit == 'hour':
                return now - timedelta(hours=value)
            elif unit == 'minute':
                return now - timedelta(minutes=value)
    
    return None


def get_days_from_date_string(date_text):
    """
    Extract number of days from Kyndryl date string
    Returns number of days, or None if can't parse
    """
    if not date_text:
        return None
    
    date_text = date_text.lower().strip()
    date_text = re.sub(r'^posted\s*', '', date_text)
    
    # Check for "Today"
    if 'today' in date_text:
        return 0
    
    # Check for "30+ Days Ago"
    plus_match = re.search(r'(\d+)\+\s+days?\s+ago', date_text)
    if plus_match:
        return int(plus_match.group(1))
    
    # Check for "X Days Ago"
    days_match = re.search(r'(\d+)\s+days?\s+ago', date_text)
    if days_match:
        return int(days_match.group(1))
    
    # Check for "X Weeks Ago"
    weeks_match = re.search(r'(\d+)\s+weeks?\s+ago', date_text)
    if weeks_match:
        return int(weeks_match.group(1)) * 7
    
    # Check for "X Months Ago"
    months_match = re.search(r'(\d+)\s+months?\s+ago', date_text)
    if months_match:
        return int(months_match.group(1)) * 30
    
    return None


def is_within_time_filter(posted_date_str, hours_old):
    """Check if job posting is within the time filter"""
    if not hours_old or hours_old <= 0:
        return True
    
    # Get the number of days from the date string
    days_old = get_days_from_date_string(posted_date_str)
    
    if days_old is not None:
        days_filter = hours_old / 24
        
        # FIX: If days_old is exact (like 10 days), and filter is 7 days, 
        # the 10-day job should be filtered out. But Kyndryl's "Posted X Days Ago"
        # might be approximate. Let's make it more lenient:
        # Allow jobs up to 30% beyond the filter
        allowed_days = days_filter * 1.3  # 30% buffer
        
        if days_old > allowed_days:
            print(f"  ⏰ Kyndryl Filtered: '{posted_date_str}' ({days_old} days old) > {days_filter:.1f} days filter")
            return False
        else:
            print(f"  ✅ Kyndryl Kept: '{posted_date_str}' ({days_old} days old) within {allowed_days:.1f} days (buffer applied)")
            return True
    ...
    
    # Fallback to datetime parsing
    posted_datetime = parse_posted_date(posted_date_str)
    if not posted_datetime:
        # If we can't parse the date, it might be old (like "30+ Days Ago")
        # Check if it contains plus sign or large number
        if '+' in posted_date_str or re.search(r'[3-9][0-9]\s*days?', posted_date_str):
            print(f"  ⏰ Kyndryl Filtered: '{posted_date_str}' (appears old)")
            return False
        # For other unparseable dates, include as fallback
        print(f"  ⚠️ Kyndryl Could not parse: '{posted_date_str}' - including to be safe")
        return True
    
    cutoff_time = datetime.now() - timedelta(hours=hours_old)
    is_recent = posted_datetime >= cutoff_time
    
    if not is_recent:
        print(f"  ⏰ Kyndryl Filtered: '{posted_date_str}' (older than {hours_old} hours)")
    else:
        print(f"  ✅ Kyndryl Kept: '{posted_date_str}' (within {hours_old} hours)")
    
    return is_recent


# ---------------------------------------------------------
# STEP 1: GET ALL LOCATION TOKENS FROM WORKDAY FACETS
# ---------------------------------------------------------
def fetch_location_tokens():
    payload = {
        "appliedFacets": {},
        "searchText": "",
        "limit": 20,
        "offset": 0
    }

    r = requests.post(SEARCH_API, headers=HEADERS, json=payload, timeout=30)
    r.raise_for_status()

    data = r.json()
    facets = data.get("facets", [])

    token_map = {}

    for facet in facets:
        if facet.get("facetParameter") == "locationMainGroup":
            for group in facet.get("values", []):
                if group.get("facetParameter") == "locations":
                    for loc in group.get("values", []):
                        name = loc.get("descriptor", "").strip()
                        token = loc.get("id", "").strip()

                        if name and token:
                            token_map[name.lower()] = token

    return token_map


# ---------------------------------------------------------
# STEP 2: RESOLVE USER LOCATION
# ---------------------------------------------------------
def resolve_location_token(user_location, token_map):
    if not user_location:
        return None

    q = user_location.lower().strip()

    # exact match
    if q in token_map:
        return token_map[q]

    # partial match
    for name, token in token_map.items():
        if q in name:
            return token

    return None


# ---------------------------------------------------------
# STEP 3: EXTRACT JOB WITH DATE PARSING
# ---------------------------------------------------------
def extract_job(job, keyword=None, hours_old=None):
    """
    Extract job details and check time filter AND keyword match
    """
    # Extract job title
    job_title = job.get("title", "")
    
    # CRITICAL: Apply keyword filtering FIRST
    if keyword and job_title:
        keyword_lower = keyword.lower().strip()
        job_title_lower = job_title.lower().strip()
        
        # Split keyword into words (e.g., "Software Engineer" -> ["software", "engineer"])
        keyword_words = keyword_lower.split()
        
        # For "Software Engineer" - require BOTH words
        if keyword_lower == "software engineer":
            if not ("software" in job_title_lower and "engineer" in job_title_lower):
                return None
        # For single word keywords (e.g., "DevOps", "Python")
        elif len(keyword_words) == 1:
            import re
            if not re.search(r'\b' + re.escape(keyword_words[0]) + r'\b', job_title_lower):
                return None
        # For other multi-word keywords, require ALL words to be present
        else:
            if not all(word in job_title_lower for word in keyword_words):
                return None
    
    # Extract posted date
    posted_date_str = ""
    if "postedOn" in job and job["postedOn"]:
        posted_date_str = job["postedOn"]
    elif "datePosted" in job and job["datePosted"]:
        posted_date_str = job["datePosted"]
    elif "postedDate" in job and job["postedDate"]:
        posted_date_str = job["postedDate"]
    
    # Apply time filter
    if hours_old and hours_old > 0:
        if not is_within_time_filter(posted_date_str, hours_old):
            return None
    
    ext = job.get("externalPath", "")
    
    return {
        "title": job_title,
        "company": "Kyndryl",
        "location": job.get("locationsText", ""),
        "posted_date": posted_date_str,
        "job_url": f"{BASE_URL}{CAREER_PATH}{ext}",
        "source": "kyndryl"
    }


# ---------------------------------------------------------
# STEP 4: MAIN SCRAPER WITH TIME FILTER
# ---------------------------------------------------------
def scrape_kyndryl_jobs(keyword="devops", location=None, limit=50, hours_old=None):
    """
    Scrape Kyndryl jobs with time filtering
    
    Args:
        keyword: Job title/search term
        location: City/location to filter
        limit: Maximum number of jobs to return
        hours_old: Filter jobs posted within this many hours (None = no filter)
    """
    all_jobs = []
    offset = 0
    page_size = 20
    max_pages = 10  # Limit to avoid infinite loops

    # Get latest tokens dynamically
    token_map = fetch_location_tokens()

    applied_facets = {}

    # If location entered
    if location:
        token = resolve_location_token(location, token_map)

        if token:
            applied_facets["locations"] = [token]
            print(f"✅ Kyndryl: Using location token for {location}: {token}")
        else:
            print(f"⚠️ Kyndryl: Location not found: {location}")

    print(f"🔍 Kyndryl: Searching for '{keyword}' jobs")
    if hours_old and hours_old > 0:
        print(f"⏰ Kyndryl: Filtering jobs within last {hours_old} hours")
    else:
        print(f"⏰ Kyndryl: No time filter applied")

    pages_checked = 0
    while len(all_jobs) < limit and pages_checked < max_pages:
        payload = {
            "appliedFacets": applied_facets,
            "searchText": keyword,
            "limit": page_size,
            "offset": offset
        }

        try:
            r = requests.post(SEARCH_API, headers=HEADERS, json=payload, timeout=30)

            if r.status_code != 200:
                print(f"❌ Kyndryl API failed: {r.status_code}")
                break

            data = r.json()
            jobs = data.get("jobPostings", [])

            if not jobs:
                print(f"📄 Kyndryl: No more jobs at offset {offset}")
                break

            page_jobs = 0
            page_filtered = 0
            
            for job in jobs:
                if len(all_jobs) >= limit:
                    break
                
                extracted = extract_job(job, keyword=keyword, hours_old=hours_old)
                if extracted:
                    all_jobs.append(extracted)
                    page_jobs += 1
                else:
                    page_filtered += 1
                    # Debug: print why job was filtered
                    if keyword and job.get("title"):
                        job_title = job.get("title", "").lower()
                        keyword_lower = keyword.lower()
                        if keyword_lower == "software engineer":
                            if not ("software" in job_title and "engineer" in job_title):
                                print(f"    🔍 Filtered: '{job.get('title')}' - missing 'software' or 'engineer'")

            print(f"📄 Kyndryl Page {pages_checked + 1}: Found {page_jobs} jobs (filtered out {page_filtered} by time) - Total: {len(all_jobs)}/{limit}")

            offset += page_size
            pages_checked += 1
            time.sleep(1)  # Delay to be respectful

        except Exception as e:
            print(f"❌ Kyndryl scraper error: {e}")
            break
    
    # Final summary
    if len(all_jobs) == 0:
        print(f"\n❌ Kyndryl: No jobs found within the last {hours_old} hours for '{keyword}' in {location}")
    else:
        print(f"\n✅ Kyndryl: Returning {len(all_jobs)} jobs within the last {hours_old} hours")

    return all_jobs[:limit]


# ---------------------------------------------------------
# SAVE CSV
# ---------------------------------------------------------
def save_csv(jobs):
    if not jobs:
        print("⚠️ No jobs found")
        return

    file = f"kyndryl_jobs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=jobs[0].keys())
        writer.writeheader()
        writer.writerows(jobs)

    print(f"✅ Saved {len(jobs)} jobs → {file}")


# ---------------------------------------------------------
# RUN
# ---------------------------------------------------------
if __name__ == "__main__":
    print("🚀 Kyndryl Dynamic Location Scraper with Time Filter")
    
    # Example: search for devops jobs in Bangalore from last 24 hours
    jobs = scrape_kyndryl_jobs(
        keyword="devops",
        location="bangalore",
        limit=20,
        hours_old=24  # Last 24 hours
    )
    
    print(f"\n✅ Found {len(jobs)} jobs")
    for job in jobs[:5]:
        print(f"  - {job['title'][:50]} | {job['location']} | {job.get('posted_date', '?')}")
    
    save_csv(jobs)