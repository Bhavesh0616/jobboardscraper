import requests
from bs4 import BeautifulSoup
import csv
import re
import time

BASE_URL = "https://careers.brillio.com/job-listing/"

def build_url(search_title, country="", workplace="", page=1):
    search_title = search_title.replace(" ", "+")
    country = country.replace(" ", "+")
    workplace = workplace.lower()

    query = f"?job_title={search_title}&country={country}&workplace={workplace}"

    if page == 1:
        return BASE_URL + query
    else:
        return BASE_URL + f"page/{page}/" + query


def title_matches_keyword(title, keyword):
    """
    Check if title contains the keyword as a whole word.
    """
    if not keyword:
        return True
    
    title_lower = title.lower()
    keyword_lower = keyword.lower()
    
    # Use regex to match whole word
    pattern = r'\b' + re.escape(keyword_lower) + r'\b'
    
    if re.search(pattern, title_lower):
        return True
    
    # Check hyphenated or concatenated words
    if keyword_lower in title_lower.replace('-', ' ').replace('_', ' ').split():
        return True
    
    return False


def location_matches_city(location_text, target_city):
    """
    Check if job location contains the target city.
    Examples:
    - "Bangalore, India" contains "bangalore" ✓
    - "Gurgaon, India" does NOT contain "bangalore" ✗
    """
    if not target_city:
        return True
    
    location_lower = location_text.lower()
    target_lower = target_city.lower()
    
    # Check if city appears in location string
    return target_lower in location_lower


def get_country_from_city(city_name):
    """
    Map city names to their countries for Brillio's API.
    """
    city_lower = city_name.lower()
    
    # India cities
    india_cities = ["bangalore", "bengaluru", "mumbai", "delhi", "pune", "chennai", 
                   "hyderabad", "kolkata", "gurgaon", "noida", "ahmedabad", 
                   "jaipur", "lucknow", "coimbatore", "indore"]
    
    # USA cities
    usa_cities = ["new york", "san francisco", "chicago", "los angeles", "seattle",
                 "austin", "boston", "dallas", "houston", "atlanta", "denver",
                 "portland", "miami", "phoenix", "san diego"]
    
    # UK cities
    uk_cities = ["london", "manchester", "birmingham", "edinburgh", "glasgow",
                "bristol", "liverpool", "leeds"]
    
    # Canada cities
    canada_cities = ["toronto", "vancouver", "montreal", "calgary", "ottawa",
                    "edmonton", "winnipeg"]
    
    # Australia cities
    australia_cities = ["sydney", "melbourne", "brisbane", "perth", "adelaide",
                       "canberra"]
    
    if any(city in city_lower for city in india_cities) or "india" in city_lower:
        return "India"
    elif any(city in city_lower for city in usa_cities) or "usa" in city_lower or "united states" in city_lower:
        return "United States"
    elif any(city in city_lower for city in uk_cities) or "uk" in city_lower or "united kingdom" in city_lower:
        return "United Kingdom"
    elif any(city in city_lower for city in canada_cities) or "canada" in city_lower:
        return "Canada"
    elif any(city in city_lower for city in australia_cities) or "australia" in city_lower:
        return "Australia"
    else:
        # Default to India if unknown (most common for this client)
        return "India"


def scrape_brillio(search_title, target_city, limit, max_pages=50):
    """
    Scrape Brillio jobs with strict keyword and city-level filtering.
    
    Args:
        search_title: Job keyword (e.g., "devops")
        target_city: City name (e.g., "Bangalore") - will map to country for API
        limit: Number of city-specific jobs to return
        max_pages: Maximum pages to scrape (safety limit)
    
    Returns:
        List of jobs matching both keyword and city
    """
    # Convert city to country for API
    country = get_country_from_city(target_city)
    
    headers = {"User-Agent": "Mozilla/5.0"}
    jobs_data = []
    page = 1
    seen_urls = set()
    pages_scraped = 0
    
    print(f"\n🔍 Searching for jobs with keyword: '{search_title}'")
    print(f"📍 Target city: '{target_city}' (using country '{country}' for API)")
    print(f"🎯 Need {limit} jobs matching both keyword and city")
    print(f"📄 Will scrape up to {max_pages} pages if needed\n")
    
    while len(jobs_data) < limit and pages_scraped < max_pages:
        url = build_url(search_title, country, "", page)
        print(f"🌐 Scraping Page {page}: {url}")

        try:
            response = requests.get(url, headers=headers, timeout=30)
        except requests.exceptions.RequestException as e:
            print(f"❌ Request failed: {e}")
            break

        if response.status_code != 200:
            print(f"❌ Failed to load page (Status: {response.status_code})")
            break

        soup = BeautifulSoup(response.text, "html.parser")
        job_cards = soup.select("div.job-list-wrap.job_list")

        if not job_cards:
            print("⚠ No more jobs found.")
            break

        page_jobs_found = 0
        
        for job in job_cards:
            if len(jobs_data) >= limit:
                break

            title_tag = job.select_one("h4")
            link_tag = job.select_one("a[href]")
            location_tag = job.select_one("p.infoline span")

            if title_tag and link_tag and location_tag:
                title_text = title_tag.get_text(strip=True)
                job_url = link_tag["href"]
                location = location_tag.get_text(strip=True)
                
                # Check for duplicate URLs
                if job_url in seen_urls:
                    continue
                
                # STRICT KEYWORD MATCHING
                if search_title and not title_matches_keyword(title_text, search_title):
                    print(f"  ⏭️ Skip (keyword): '{title_text}'")
                    continue
                
                # CITY FILTERING (important!)
                if not location_matches_city(location, target_city):
                    print(f"  ⏭️ Skip (city): '{title_text}' - Location '{location}' doesn't contain '{target_city}'")
                    continue
                
                # If we get here, job matches both criteria
                seen_urls.add(job_url)
                jobs_data.append([title_text, location, job_url])
                page_jobs_found += 1
                print(f"  ✅ MATCH #{len(jobs_data)}: {title_text} - {location}")

        print(f"📊 Page {page}: Found {page_jobs_found} matching jobs (Total: {len(jobs_data)}/{limit})\n")
        
        page += 1
        pages_scraped += 1
        
        # Be nice to the server
        time.sleep(1)
    
    if len(jobs_data) < limit:
        print(f"⚠️ Only found {len(jobs_data)} jobs matching '{search_title}' in '{target_city}' after {pages_scraped} pages.")
    
    return jobs_data


def save_to_csv(data, filename="brillio_jobs.csv"):
    if not data:
        print("No data to save.")
        return

    with open(filename, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Job Title", "Location", "Job URL"])
        writer.writerows(data)

    print(f"\n📁 Saved {len(data)} jobs to {filename}")


if __name__ == "__main__":
    print("\n📍 Brillio Scraper - City & Keyword Filtering")
    print("   - Enter city name (e.g., Bangalore, Mumbai, Pune)")
    print("   - Will map city to country for API")
    print("   - Then filters results to only your specified city\n")

    search_title = input("Enter Job Title (keyword): ").strip()
    target_city = input("Enter City (e.g., Bangalore, Mumbai, Pune): ").strip()
    limit = int(input("How many jobs to scrape?: "))
    max_pages = int(input("Max pages to scrape (default 30, press Enter for 30): ") or 30)

    if not search_title:
        print("⚠️ Warning: No keyword provided. All jobs will be scraped (no keyword filtering).")

    jobs = scrape_brillio(search_title, target_city, limit, max_pages)

    if jobs:
        save_to_csv(jobs)
        print(f"\n📊 Summary: Found {len(jobs)} jobs matching '{search_title}' in '{target_city}'")
    else:
        print(f"\n❌ No jobs found matching '{search_title}' in '{target_city}'")