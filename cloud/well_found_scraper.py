# well_found_scraper.py
import asyncio
import random
import re
from playwright.async_api import async_playwright

def get_wellfound_role_slug(keyword):
    kw = keyword.strip().lower()

    role_map = {
        "devops": "devops-engineer",
        "devops engineer": "devops-engineer",
        "software engineer": "software-engineer",
        "backend": "backend-engineer",
        "backend engineer": "backend-engineer",
        "frontend": "frontend-engineer",
        "frontend engineer": "frontend-engineer",
        "full stack": "full-stack-engineer",
        "qa": "qa-engineer",
        "tester": "qa-engineer",
        "sre": "site-reliability-engineer",
        "cloud engineer": "cloud-engineer",
        "data engineer": "data-engineer",
        "product manager": "product-manager",
    }

    if kw in role_map:
        return role_map[kw]

    return kw.replace(" ", "-")

async def extract_company_name_from_job_card(card, page):
    """
    Extract company name from a job card on Wellfound search results page
    """
    try:
        # Find all company links within the card
        company_links = await card.query_selector_all('a[href*="/company/"]')
        
        for company_link in company_links:
            company_text = await company_link.inner_text()
            company_text = company_text.strip()
            
            # Filter out navigation/action texts
            if company_text and len(company_text) < 50:
                skip_texts = ['Learn more', 'Funding', 'Perks', 'View', 'Explore', 'Founders', 'Team']
                should_skip = any(skip.lower() in company_text.lower() for skip in skip_texts)
                
                if not should_skip and not company_text.startswith('http'):
                    # Clean up the company name
                    company_text = company_text.replace(' ', ' ').strip()
                    if company_text and len(company_text) > 1:
                        return company_text
        
        # Alternative: Look for specific data attributes
        company_elem = await card.query_selector('[data-preview="company_name"]')
        if company_elem:
            company = await company_elem.inner_text()
            if company and company.strip():
                return company.strip()
        
        return None
        
    except Exception as e:
        print(f"Error extracting company name from card: {e}")
        return None


async def extract_company_from_detail_page(page):
    """
    Extract company name from a job detail page on Wellfound
    """
    try:
        # Method 1: Look for company link in the header/sidebar
        company_selectors = [
            'a[href*="/company/"]:not([href*="/company/"])',  # Direct company link
            '.css-1miy6ii',  # Common Wellfound class
            '[data-preview="company_name"]',
            '.company-name',
            '.employer-name'
        ]
        
        for selector in company_selectors:
            company_elem = await page.query_selector(selector)
            if company_elem:
                company = await company_elem.inner_text()
                if company and company.strip() and len(company.strip()) < 100:
                    # Clean up
                    company = company.strip()
                    # Remove any "Actively Hiring" text
                    company = re.sub(r'\s+Actively\s+Hiring.*$', '', company, flags=re.IGNORECASE)
                    if company and not any(x in company.lower() for x in ['learn', 'funding', 'perks']):
                        return company
        
        # Method 2: Look for company in the page title
        page_title = await page.title()
        if page_title and ' at ' in page_title:
            # Title format: "Job Title at Company Name | Wellfound"
            match = re.search(r' at ([A-Z][A-Za-z0-9\s&.\-]+?)(?:\s*\||$)', page_title)
            if match:
                company = match.group(1).strip()
                if company:
                    return company
        
        # Method 3: Look for structured data
        ld_json = await page.query_selector('script[type="application/ld+json"]')
        if ld_json:
            try:
                import json
                script_content = await ld_json.inner_text()
                data = json.loads(script_content)
                if isinstance(data, dict):
                    if 'hiringOrganization' in data:
                        return data['hiringOrganization'].get('name', '')
                    elif 'itemListElement' in data:
                        for item in data['itemListElement']:
                            if 'hiringOrganization' in item:
                                return item['hiringOrganization'].get('name', '')
            except:
                pass
        
        return None
        
    except Exception as e:
        print(f"Error extracting company from detail page: {e}")
        return None

# async def extract_company_name_from_job_card(card, page):
#     """
#     Extract company name from a job card on Wellfound
#     Uses multiple strategies to find the company name
#     """
#     try:
#         # Strategy 1: Look for company link
#         company_link = await card.query_selector('a[href*="/company/"]')
#         if company_link:
#             company = await company_link.inner_text()
#             if company and company.strip():
#                 return company.strip()
        
#         # Strategy 2: Look for company in any link with company-like href
#         company_links = await card.query_selector_all('a[href*="/companies/"], a[href*="/company/"]')
#         for link in company_links:
#             company = await link.inner_text()
#             if company and company.strip():
#                 return company.strip()
        
#         # Strategy 3: Get all text from card and look for company name pattern
#         card_text = await card.inner_text()
        
#         # Look for "Company Name Actively Hiring" pattern
#         actively_match = re.search(r'([A-Z][A-Za-z0-9&.\-\s]{2,50})\s+Actively Hiring', card_text, re.IGNORECASE)
#         if actively_match:
#             return actively_match.group(1).strip()
        
#         # Look for company name after "at" or "with"
#         at_match = re.search(r'(?:at|with)\s+([A-Z][A-Za-z0-9&.\-\s]{2,50})(?:\s|$)', card_text, re.IGNORECASE)
#         if at_match:
#             return at_match.group(1).strip()
        
#         # Look for common company suffixes
#         suffix_match = re.search(r'([A-Z][A-Za-z0-9&.\-\s]{2,50})\s+(?:Inc|Ltd|LLC|Corp|Technologies|Solutions|Services)', card_text, re.IGNORECASE)
#         if suffix_match:
#             return suffix_match.group(1).strip() + " " + suffix_match.group(2)
        
#         # Strategy 4: Look for image alt text with "Avatar for CompanyName"
#         img = await card.query_selector('img[alt*="Avatar for"]')
#         if img:
#             alt_text = await img.get_attribute("alt")
#             if alt_text:
#                 company = re.sub(r'^Avatar for\s*', '', alt_text, flags=re.IGNORECASE)
#                 if company:
#                     return company.strip()
        
#         return None
        
#     except Exception as e:
#         print(f"Error extracting company name: {e}")
#         return None

# async def extract_company_from_detail_page(page):
#     """
#     If on a job detail page, extract company name directly
#     """
#     try:
#         # Look for company link on detail page
#         company_link = await page.query_selector('a[href*="/company/"]')
#         if company_link:
#             company = await company_link.inner_text()
#             if company and company.strip():
#                 return company.strip()
        
#         # Look for company name in the page text
#         page_text = await page.inner_text('body')
        
#         # Pattern: "Company Name Actively Hiring"
#         actively_match = re.search(r'([A-Z][A-Za-z0-9&.\-\s]{2,50})\s+Actively Hiring', page_text, re.IGNORECASE)
#         if actively_match:
#             return actively_match.group(1).strip()
        
#         return None
#     except Exception as e:
#         print(f"Error extracting company from detail page: {e}")
#         return None

def scrape_wellfound_jobs(keyword, location, limit=10, existing_urls=None):
    """
    Scrape jobs from Wellfound (AngelList) with proper company name extraction
    existing_urls: set of URLs already in database to avoid duplicates
    """
    if existing_urls is None:
        existing_urls = set()
    
    async def _scrape():
        # Format slugs
        role_slug = get_wellfound_role_slug(keyword)
        location_slug = location.lower().replace(" ", "-")

        url = f"https://wellfound.com/role/l/{role_slug}/{location_slug}"
        
        print(f"🔗 Scraping Wellfound URL: {url}")
        
        jobs = []
        seen_links = set()
        processed_urls = set()

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,
                args=["--disable-blink-features=AutomationControlled"]
            )

            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                           "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                viewport={'width': random.randint(1200, 1920), 'height': random.randint(800, 1080)}
            )

            page = await context.new_page()

            try:
                # Go to page
                await page.goto(url, timeout=60000)

                # Wait + behave like human
                await page.wait_for_timeout(random.randint(3000, 5000))
                await page.mouse.move(random.randint(100, 500), random.randint(100, 500))

                # Wait for jobs to appear
                await page.wait_for_selector("a[href*='/jobs/']", timeout=20000)

                last_height = 0
                scroll_attempts = 0
                max_scroll_attempts = 20

                while len(jobs) < limit and scroll_attempts < max_scroll_attempts:
                    # Get all job links on the page

                    # Instead of using 'a[href*="/jobs/"]' directly, find actual job cards
                    cards = await page.query_selector_all('[data-preview="role_card"], .role-card, [class*="JobCard"]')

                    if not cards:
                        # Fallback to job links
                        cards = await page.query_selector_all("a[href*='/jobs/']")

                    print(f"Found {len(cards)} job cards on page")

                    for card in cards:
                        if len(jobs) >= limit:
                            break
                        
                        try:
                            # Get job URL - handle both direct links and containers
                            job_link = None
                            if await card.get_attribute('href') and '/jobs/' in await card.get_attribute('href'):
                                job_link = card
                            else:
                                job_link = await card.query_selector('a[href*="/jobs/"]')
                            
                            if not job_link:
                                continue
                            
                            link = await job_link.get_attribute("href")
                            if not link or "/jobs/" not in link:
                                continue
                            
                            job_url = "https://wellfound.com" + link
                            
                            # Skip duplicates
                            if job_url in processed_urls or job_url in seen_links or job_url in existing_urls:
                                if job_url in existing_urls:
                                    print(f"⏭️ Skipping duplicate Wellfound job: {job_url}")
                                continue
                            
                            # Extract title - try multiple approaches
                            title = await job_link.inner_text()
                            title = title.strip()
                            # Clean up title (remove extra whitespace and newlines)
                            title = ' '.join(title.split())
                            
                            # Extract company name
                            company = await extract_company_name_from_job_card(card, page)
                            
                            # If company not found, try detail page
                            if not company or company == "Wellfound" or len(company) < 2:
                                try:
                                    new_page = await context.new_page()
                                    await new_page.goto(job_url, timeout=30000, wait_until='domcontentloaded')
                                    await new_page.wait_for_timeout(3000)
                                    
                                    company = await extract_company_from_detail_page(new_page)
                                    await new_page.close()
                                except Exception as e:
                                    print(f"Error fetching detail page for company: {e}")
                            
                            # Final fallback - try to extract from URL
                            if not company or company == "Wellfound" or len(company) < 2:
                                url_match = re.search(r'/jobs/(\d+)-(.+?)(?:$|\?)', job_url)
                                if url_match:
                                    possible_company = url_match.group(2).replace('-', ' ').title()
                                    if len(possible_company) > 2 and possible_company not in title:
                                        company = possible_company
                            
                            if not company:
                                company = "Not specified"
                            
                            # Clean up company name
                            company = company.replace(' ', ' ').strip()
                            # Remove any navigation text that might have been included
                            company = re.sub(r'\s+(Learn more|Funding|Perks|View|Explore|Founders).*$', '', company, flags=re.IGNORECASE)
                            
                            jobs.append({
                                "title": title,
                                "company": company,
                                "location": location,
                                "job_url": job_url,
                                "source": "wellfound"
                            })
                            
                            processed_urls.add(job_url)
                            seen_links.add(job_url)
                            print(f"✅ Wellfound: {title[:50]}... @ {company}")
                            
                        except Exception as e:
                            print(f"Error parsing Wellfound job: {e}")
                            continue

                    # cards = await page.query_selector_all("a[href*='/jobs/']")
                    
                    # print(f"Found {len(cards)} job links on page, processed {len(processed_urls)} so far")

                    # for card in cards:
                    #     if len(jobs) >= limit:
                    #         break
                        
                    #     try:
                    #         link = await card.get_attribute("href")
                    #         if not link or "/jobs/" not in link:
                    #             continue
                            
                    #         job_url = "https://wellfound.com" + link
                            
                    #         # Skip if already processed or in database
                    #         if job_url in processed_urls or job_url in seen_links:
                    #             continue
                            
                    #         if job_url in existing_urls:
                    #             print(f"⏭️ Skipping duplicate Wellfound job: {job_url}")
                    #             processed_urls.add(job_url)
                    #             continue
                            
                    #         # Extract title from the card
                    #         title = await card.inner_text()
                    #         title = title.strip()
                            
                    #         # Extract company name from the card
                    #         company = await extract_company_name_from_job_card(card, page)
                            
                    #         # If company not found in card, try to get from the job detail page
                    #         if not company or company == "Wellfound":
                    #             # Open job detail page in a new tab to get company name
                    #             try:
                    #                 new_page = await context.new_page()
                    #                 await new_page.goto(job_url, timeout=30000)
                    #                 await new_page.wait_for_timeout(2000)
                                    
                    #                 company = await extract_company_from_detail_page(new_page)
                                    
                    #                 await new_page.close()
                    #             except Exception as e:
                    #                 print(f"Error fetching detail page for company: {e}")
                            
                    #         # Final fallback - if still no company, try to extract from URL or title
                    #         if not company or company == "Wellfound":
                    #             # Try to extract from job URL
                    #             url_match = re.search(r'/jobs/([^/?]+)', job_url)
                    #             if url_match:
                    #                 possible_company = url_match.group(1).replace('-', ' ').title()
                    #                 if len(possible_company) > 2:
                    #                     company = possible_company
                            
                    #         # If still no company, mark as "Not specified"
                    #         if not company:
                    #             company = "Not specified"
                            
                    #         # Clean up company name
                    #         company = company.replace(' ', ' ').strip()
                            
                    #         jobs.append({
                    #             "title": title,
                    #             "company": company,
                    #             "location": location,
                    #             "job_url": job_url,
                    #             "source": "wellfound"
                    #         })
                            
                    #         processed_urls.add(job_url)
                    #         seen_links.add(job_url)
                    #         print(f"✅ Wellfound: {title[:50]}... @ {company}")

                    #     except Exception as e:
                    #         print(f"Error parsing Wellfound job: {e}")
                    #         continue

                    # Scroll slowly (human-like)
                    scroll_amount = random.randint(800, 1500)
                    await page.mouse.wheel(0, scroll_amount)
                    await page.wait_for_timeout(random.randint(2000, 4000))

                    # Stop if page not loading more
                    new_height = await page.evaluate("document.body.scrollHeight")
                    if new_height == last_height:
                        scroll_attempts += 1
                        print(f"⚠️ No more new jobs loading from Wellfound (attempt {scroll_attempts}/{max_scroll_attempts})")
                        if scroll_attempts >= 3:
                            break
                    else:
                        scroll_attempts = 0
                        last_height = new_height

            except Exception as e:
                print(f"Error scraping Wellfound: {e}")
                import traceback
                traceback.print_exc()
            
            finally:
                await browser.close()

        return jobs

    try:
        # Run the async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        results = loop.run_until_complete(_scrape())
        loop.close()
        
        # Deduplicate by URL before returning
        unique_jobs = {}
        for job in results:
            if job.get("job_url") not in unique_jobs:
                unique_jobs[job["job_url"]] = job
        
        return list(unique_jobs.values())[:limit]
        
    except Exception as e:
        print(f"Wellfound scraper error: {e}")
        import traceback
        traceback.print_exc()
        return []