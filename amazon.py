# Amazon Jobs Scraper
# Scrapes job listings from amazon.jobs

from selenium import webdriver
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.common.exceptions import ElementClickInterceptedException, TimeoutException, NoSuchElementException
import time
import pandas as pd
import os
from datetime import datetime
import re

class AmazonJobsScraper:
    def __init__(self):
        """Initialize the Amazon Jobs scraper"""
        self.driver = self.setup_driver()
        self.base_url = "https://www.amazon.jobs"
        self.all_jobs = []
        
    def setup_driver(self):
        """Setup Chrome driver with options to avoid detection"""
        options = webdriver.ChromeOptions()
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        options.add_argument('--start-maximized')
        options.add_argument('--disable-notifications')
        
        # Add user agent to appear more like a real browser
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        driver = webdriver.Chrome(options=options)
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return driver
    
    def scroll_to_element(self, element):
        """Scroll element into view"""
        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
        time.sleep(0.5)
    
    def safe_click(self, element, max_attempts=3):
        """Safely click an element with retry mechanism"""
        for attempt in range(max_attempts):
            try:
                self.scroll_to_element(element)
                element.click()
                return True
            except ElementClickInterceptedException:
                if attempt < max_attempts - 1:
                    time.sleep(1)
                    self.driver.execute_script("arguments[0].click();", element)
                    return True
                else:
                    raise
        return False
    
    def wait_for_element(self, by, value, timeout=10):
        """Wait for element to be present"""
        try:
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((by, value))
            )
        except TimeoutException:
            return None
    
    def set_location_with_suggestion(self, location_input, location_text):
        """Helper function to set location value and select from Typeahead suggestions"""
        try:
            # Clear existing value
            location_input.clear()
            time.sleep(0.5)
            
            # Focus and click on the input
            self.driver.execute_script("arguments[0].focus();", location_input)
            location_input.click()
            time.sleep(0.5)
            
            # Set value character by character to trigger Typeahead
            for char in location_text:
                location_input.send_keys(char)
                time.sleep(0.05)  # Small delay between keystrokes
            
            time.sleep(1.5)  # Wait for Typeahead suggestions to appear
            
            # Find and select the Typeahead suggestion
            suggestion_selected = self.driver.execute_script(f"""
                const locationText = arguments[0].toLowerCase();
                
                // Find Typeahead suggestions (Amazon uses Twitter Typeahead)
                const suggestions = document.querySelectorAll('.tt-suggestion.tt-selectable, .tt-suggestion[role="option"]');
                
                console.log('Found suggestions:', suggestions.length);
                
                for (let el of suggestions) {{
                    const text = (el.innerText || el.textContent || "").toLowerCase();
                    console.log('Suggestion text:', text);
                    
                    // Check if suggestion matches the location (full match or starts with)
                    if (text.includes(locationText) || locationText.includes(text.split(',')[0].trim())) {{
                        console.log('Selecting suggestion:', text);
                        
                        // Trigger events to simulate real user interaction
                        el.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true }}));
                        el.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true }}));
                        el.click();
                        
                        // Also trigger selection event for Typeahead
                        const event = new CustomEvent('typeahead:select', {{ bubbles: true }});
                        el.dispatchEvent(event);
                        
                        return true;
                    }}
                }}
                
                // If no exact match, try first suggestion
                if (suggestions.length > 0) {{
                    console.log('No exact match, selecting first suggestion');
                    const firstSuggestion = suggestions[0];
                    firstSuggestion.dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true }}));
                    firstSuggestion.dispatchEvent(new MouseEvent('mouseup', {{ bubbles: true }}));
                    firstSuggestion.click();
                    return true;
                }}
                
                return false;
            """, location_text)
            
            if suggestion_selected:
                print(f"✓ Selected suggestion for: {location_text}")
                time.sleep(1)
                return True
            else:
                print(f"⚠ No suggestion found for: {location_text}")
                return False
                
        except Exception as e:
            print(f"Error setting location: {e}")
            return False
    
    def search_jobs(self, keyword="", location="", category=""):
        """Search jobs with proper location handling using Typeahead"""
        print("\nSearching Amazon Jobs...")
        
        # Navigate to the main search page
        self.driver.get("https://www.amazon.jobs/en/search")
        time.sleep(3)
        
        try:
            # Find keyword input (using the correct ID from the console output)
            if keyword:
                keyword_input = self.wait_for_element(By.ID, "search_typeahead-navigation")
                if not keyword_input:
                    keyword_input = self.wait_for_element(By.NAME, "base_query")
                
                if keyword_input:
                    keyword_input.clear()
                    keyword_input.send_keys(keyword)
                    print(f"✓ Entered keyword: {keyword}")
                    time.sleep(0.5)
            
            # Find location input (using the correct ID from console output)
            if location:
                location_input = self.wait_for_element(By.ID, "location-typeahead-navigation")
                if not location_input:
                    location_input = self.wait_for_element(By.NAME, "loc_query")
                
                if location_input:
                    success = self.set_location_with_suggestion(location_input, location)
                    if not success:
                        # Fallback: just set the value
                        location_input.clear()
                        location_input.send_keys(location)
                        print(f"⚠ Set location without suggestion: {location}")
                        time.sleep(1)
            
            # Click search button - find by type or class
            search_btn = self.wait_for_element(By.XPATH, "//button[@type='submit'] | //button[contains(@class, 'search-button')]")
            if search_btn:
                self.safe_click(search_btn)
                print("✓ Clicked search button")
                time.sleep(3)
            else:
                # Try pressing Enter on keyword input
                if keyword_input:
                    keyword_input.send_keys(Keys.RETURN)
                    print("✓ Pressed Enter to search")
                    time.sleep(3)
                
        except Exception as e:
            print(f"Error during search: {e}")
            # Fallback to URL method
            query = keyword.replace(" ", "+") if keyword else ""
            loc = location.replace(" ", "+") if location else ""
            fallback_url = f"https://www.amazon.jobs/en/search?base_query={query}&loc_query={loc}"
            print(f"Falling back to URL: {fallback_url}")
            self.driver.get(fallback_url)
            time.sleep(3)
    
    def scrape_job_listings(self, max_jobs=50, keyword="", original_location=""):
        """Scrape job listings with fallback location support"""
        
        print(f"\nScraping up to {max_jobs} Amazon jobs...")
        
        # Try primary location first
        jobs_found = self._scrape_jobs_from_current_page(max_jobs)
        
        # If not enough jobs and we have a fallback location
        if len(jobs_found) < max_jobs and original_location:
            # Check if we need to try fallback
            location_lower = original_location.lower()
            fallback_location = None
            
            # Define fallback mappings
            fallback_map = {
                'bangalore': 'Bengaluru',
                'bengaluru': 'Bangalore',
                'mumbai': 'Bombay',
                'calcutta': 'Kolkata',
                'madras': 'Chennai',
                'hyderabad': 'Hyderabad',
                'delhi': 'New Delhi'
            }
            
            # Check if current location has a fallback
            for key, value in fallback_map.items():
                if key in location_lower and value != original_location:
                    fallback_location = value
                    break
            
            if fallback_location and len(jobs_found) < max_jobs:
                print(f"\n⚠ Only found {len(jobs_found)} jobs for '{original_location}'. Trying fallback location: '{fallback_location}'...")
                
                # Re-search with fallback location
                self.search_jobs(keyword, fallback_location, "")
                time.sleep(3)
                
                # Scrape more jobs
                additional_jobs = self._scrape_jobs_from_current_page(max_jobs - len(jobs_found))
                jobs_found.extend(additional_jobs)
                
                print(f"✓ Total after fallback: {len(jobs_found)} jobs")
        
        self.all_jobs = jobs_found
        print(f"\nTotal jobs scraped: {len(self.all_jobs)}")
        return self.all_jobs
    
    def _scrape_jobs_from_current_page(self, max_jobs):
        """Internal method to scrape jobs from current page"""
        jobs = []
        offset = 0
        result_limit = 10
        
        while len(jobs) < max_jobs:
            # Handle pagination
            if offset > 0:
                paginated_url = self.driver.current_url.split("&offset=")[0]
                paginated_url += f"&offset={offset}"
                print(f"Loading page with offset: {offset}")
                self.driver.get(paginated_url)
                time.sleep(3)
            
            # Find job cards - Amazon uses job-tile class
            job_cards = self.driver.find_elements(By.CLASS_NAME, "job-tile")
            
            if not job_cards:
                # Try alternative selectors
                job_cards = self.driver.find_elements(By.CSS_SELECTOR, "[data-job-id], .job-card")
            
            if not job_cards:
                print("No more jobs found.")
                break
            
            print(f"Found {len(job_cards)} job cards on this page")
            
            for card in job_cards:
                if len(jobs) >= max_jobs:
                    break
                
                job = self.extract_job_details(card)
                if job and job.get('title') != 'N/A':
                    jobs.append(job)
                    if len(jobs) % 10 == 0:
                        print(f"Scraped {len(jobs)} jobs so far...")
            
            offset += result_limit
            
            # Check if we've reached the end
            if len(job_cards) < result_limit:
                print("Reached last page")
                break
        
        return jobs
    
    def extract_job_details(self, job_element):
        """
        Extract detailed information from a job card
        """
        job = {}
        
        try:
            # Extract Job Title
            try:
                title_elem = job_element.find_element(By.CSS_SELECTOR, "h3, h2, .job-title")
                job['title'] = title_elem.text.strip() if title_elem.text.strip() else 'N/A'
            except:
                job['title'] = 'N/A'
            
            # Extract Job ID
            try:
                job_id_elem = job_element.find_element(By.CSS_SELECTOR, "[data-job-id], .job-id")
                job_id_text = job_id_elem.get_attribute('data-job-id') or job_id_elem.text
                job_id_match = re.search(r'(\d+)', job_id_text)
                job['job_id'] = job_id_match.group(1) if job_id_match else 'N/A'
            except:
                job['job_id'] = 'N/A'
            
            # Extract Location
            # Extract Location (Amazon Updated UI Fix)
            try:
                location = "N/A"

                selectors = [
                    ".location-and-id",
                    ".job-location",
                    ".location",
                    "[data-test-id='job-location']",
                    "ul li",
                    "p"
                ]

                for sel in selectors:
                    elems = job_element.find_elements(By.CSS_SELECTOR, sel)

                    for el in elems:
                        txt = el.text.strip()

                        if txt and len(txt) < 80:
                            if "," in txt or "India" in txt or "USA" in txt or "Remote" in txt:
                                location = txt
                                break

                    if location != "N/A":
                        break

                job["location"] = location

            except Exception as e:
                job["location"] = "N/A"
            
            # Extract Job Category
            try:
                category_elem = job_element.find_element(By.CSS_SELECTOR, ".category, .job-family")
                job['category'] = category_elem.text.strip() if category_elem.text.strip() else 'N/A'
            except:
                job['category'] = 'N/A'
            
            # Extract Job Description/Skills (snippet)
            try:
                desc_elem = job_element.find_element(By.CSS_SELECTOR, ".description, .job-description")
                desc_text = desc_elem.text.strip()
                job['description'] = desc_text[:200] + '...' if len(desc_text) > 200 else desc_text
            except:
                job['description'] = 'N/A'
            
            # Extract Job Link
            try:
                link_elem = job_element.find_element(By.TAG_NAME, "a")
                href = link_elem.get_attribute('href')
                if href:
                    job['link'] = href if href.startswith('http') else self.base_url + href
                else:
                    job['link'] = 'N/A'
            except:
                job['link'] = 'N/A'
            
            # Extract Posted Date
            try:
                date_elem = job_element.find_element(By.CSS_SELECTOR, ".posting-date, time")
                job['posted_date'] = date_elem.text.strip() if date_elem.text.strip() else 'N/A'
            except:
                job['posted_date'] = 'N/A'
            
            # Add source and timestamp
            job['source'] = 'Amazon Jobs'
            job['scraped_date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            return job
            
        except Exception as e:
            print(f"Error in extract_job_details: {e}")
            return None
    
    def filter_jobs(self, keyword=None, location=None, category=None):
        """Filter jobs based on criteria"""
        filtered = self.all_jobs.copy()

        if keyword:
            keyword = keyword.lower()
            filtered = [job for job in filtered
                        if keyword in job.get('title', '').lower()]

        if location:
            location = location.lower()
            filtered = [job for job in filtered
                        if location in job.get('location', '').lower()]

        return filtered
    
    def save_to_csv(self, jobs_data=None, filename=None):
        """Save scraped data to CSV"""
        if jobs_data is None:
            jobs_data = self.all_jobs
        
        if not jobs_data:
            print("No data to save")
            return None
        
        # Create DataFrame
        df = pd.DataFrame(jobs_data)
        
        # Reorder columns for better readability
        preferred_columns = ['title', 'job_id', 'location', 'category', 'posted_date', 'description', 'link', 'source', 'scraped_date']
        available_columns = [col for col in preferred_columns if col in df.columns]
        other_columns = [col for col in df.columns if col not in preferred_columns]
        df = df[available_columns + other_columns]
        
        # Generate filename if not provided
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            keyword = getattr(self, 'search_keyword', 'jobs')
            filename = f"amazon_jobs_{keyword}_{timestamp}.csv"
        
        # Save to CSV
        df.to_csv(filename, index=False)
        print(f"\n✅ Data saved to {filename}")
        
        # Print summary statistics
        self.print_summary(df)
        
        return df
    
    def print_summary(self, df):
        """Print summary statistics of scraped data"""
        print("\n" + "="*60)
        print("📊 AMAZON JOBS SCRAPING SUMMARY")
        print("="*60)
        print(f"📌 Total jobs scraped: {len(df)}")
        
        if 'location' in df.columns:
            print(f"\n📍 Top Locations:")
            location_counts = df['location'].value_counts().head(10)
            for loc, count in location_counts.items():
                print(f"   {loc}: {count}")
        
        if 'category' in df.columns:
            print(f"\n📂 Top Categories:")
            category_counts = df['category'].value_counts().head(10)
            for cat, count in category_counts.items():
                print(f"   {cat}: {count}")
        
        print("\n" + "="*60)
    
    def close(self):
        """Close the browser"""
        self.driver.quit()
        print("\n🔒 Browser closed")

def main():
    """Main function to run the Amazon Jobs scraper"""
    
    print("\n" + "="*60)
    print("🚀 AMAZON JOBS SCRAPER")
    print("="*60)
    
    # Get search criteria from user
    print("\n📝 Enter search criteria (press Enter to skip):")
    keyword = input("Job title/keyword (e.g., 'software engineer', 'data scientist'): ").strip()
    location = input("Location (e.g., 'India', 'USA', 'Bangalore'): ").strip()
    category = input("Job category (e.g., 'Software Development', 'Operations'): ").strip()
    
    # Get number of jobs to scrape
    try:
        max_jobs = int(input("\n📄 Number of jobs to scrape (default: 20): ") or "20")
    except ValueError:
        max_jobs = 20
    
    # Initialize scraper
    scraper = AmazonJobsScraper()
    
    try:
        # Perform search
        scraper.search_jobs(keyword, location, category)
        
        # Scrape job listings with fallback support
        jobs = scraper.scrape_job_listings(max_jobs, keyword, location)
        
        # Apply filters
        if keyword or location or category:
            filtered_jobs = scraper.filter_jobs(keyword, location, category)
            print(f"\n🎯 After filtering: {len(filtered_jobs)} jobs match your criteria")
        else:
            filtered_jobs = jobs
        
        # Save to CSV
        if filtered_jobs:
            # Store search keyword for filename
            scraper.search_keyword = keyword if keyword else 'all'
            
            df = scraper.save_to_csv(filtered_jobs)
            
            # Display first few jobs
            print("\n📋 First 5 jobs scraped:")
            print(df[['title', 'location', 'job_id']].head().to_string())
        else:
            print("\n❌ No jobs found matching your criteria.")
    
    except KeyboardInterrupt:
        print("\n\n⚠️ Scraping interrupted by user")
    except Exception as e:
        print(f"\n❌ An error occurred: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Always close the browser
        scraper.close()

if __name__ == "__main__":
    main()