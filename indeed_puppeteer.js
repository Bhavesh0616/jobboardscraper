// Redirect all console.log to stderr so stdout is clean for JSON
const originalLog = console.log;
console.log = function(...args) {
    process.stderr.write(args.join(' ') + '\n');
};
console.error = function(...args) {
    process.stderr.write(args.join(' ') + '\n');
};

const puppeteer = require('puppeteer-extra');
const StealthPlugin = require('puppeteer-extra-plugin-stealth');
const fs = require('fs');

puppeteer.use(StealthPlugin());

// ============================================
// HUMAN-LIKE DELAYS
// ============================================
function randomDelay(min = 2000, max = 5000) {
    return new Promise(res => setTimeout(res, Math.random() * (max - min) + min));
}

function humanDelay(minSec = 4, maxSec = 12) {
    const delay = (Math.random() * (maxSec - minSec) + minSec) * 1000;
    console.log(`    ⏰ Natural pause: ${(delay/1000).toFixed(1)}s`);
    return new Promise(res => setTimeout(res, delay));
}

// ============================================
// METHOD 1: BASIC INDEED SCRAPER (FIXED)
// ============================================
class BasicIndeedScraper {
    constructor(country = 'in', headless = false) {
        this.country = country;
        this.headless = headless;
        
        this.domainMap = {
            'us': 'www.indeed.com',
            'uk': 'www.indeed.co.uk',
            'in': 'in.indeed.com',
            'ca': 'ca.indeed.com',
            'au': 'au.indeed.com'
        };
        this.baseDomain = this.domainMap[country] || 'in.indeed.com';
        this.baseUrl = `https://${this.baseDomain}`;
    }

    async search(keyword, location, resultsWanted = 10, maxPages = 2, existingUrls = new Set()) {
        console.log(`\n🚀 METHOD 1: BasicIndeedScraper`);
        
        const browser = await puppeteer.launch({
            headless: this.headless,
            args: [
                '--no-sandbox',
                '--window-size=1920,1080',
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage'
            ]
        });
        
        const page = await browser.newPage();
        
        // Random user agent
        const userAgents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ];
        await page.setUserAgent(userAgents[Math.floor(Math.random() * userAgents.length)]);
        await page.setViewport({ width: 1920, height: 1080 });
        
        await page.setExtraHTTPHeaders({
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8'
        });
        
        const jobsCollected = [];
        const seenUrls = new Set();
        
        try {
            // Go directly to search URL
            const searchUrl = `${this.baseUrl}/jobs?q=${encodeURIComponent(keyword)}&l=${encodeURIComponent(location)}`;
            console.log(`    🌐 Opening: ${searchUrl}`);
            
            await page.goto(searchUrl, { waitUntil: 'networkidle2', timeout: 60000 });
            await humanDelay(5, 8);
            
            // Wait for job cards
            await page.waitForSelector('div.job_seen_beacon', { timeout: 20000 });
            
            for (let pageNum = 0; pageNum < maxPages; pageNum++) {
                if (jobsCollected.length >= resultsWanted) break;
                
                console.log(`    📄 Processing page ${pageNum + 1}`);
                
                // Get job cards
                const jobCards = await page.$$('div.job_seen_beacon');
                console.log(`    Found ${jobCards.length} job cards`);
                
                for (const jobCard of jobCards) {
                    if (jobsCollected.length >= resultsWanted) break;
                    
                    try {
                        // FIXED: Extract jk from href using a[href*="jk="]
                        const jkLink = await jobCard.$('a[href*="jk="]');
                        if (!jkLink) continue;
                        
                        const href = await jkLink.evaluate(el => el.getAttribute('href'));
                        const jkMatch = href.match(/jk=([a-zA-Z0-9]+)/);
                        
                        if (!jkMatch) continue;
                        
                        const jkValue = jkMatch[1];
                        const jobUrl = `https://${this.baseDomain}/viewjob?jk=${jkValue}`;
                        
                        if (seenUrls.has(jobUrl) || existingUrls.has(jobUrl)) continue;
                        seenUrls.add(jobUrl);
                        
                        // Extract title
                        let title = '';
                        const titleElem = await jobCard.$('h2.jobTitle span, a[data-testid="sl-job-card-jobtitle"]');
                        if (titleElem) {
                            title = await titleElem.evaluate(el => el.textContent.trim());
                        }
                        
                        if (!title) continue;
                        
                        // Extract company
                        let company = 'Unknown';
                        const companyElem = await jobCard.$('span[data-testid="company-name"], span.companyName');
                        if (companyElem) {
                            company = await companyElem.evaluate(el => el.textContent.trim());
                        }
                        
                        // Extract location
                        let jobLocation = location;
                        const locElem = await jobCard.$('div[data-testid="text-location"], div.companyLocation');
                        if (locElem) {
                            jobLocation = await locElem.evaluate(el => el.textContent.trim());
                        }
                        
                        // Extract salary
                        let salary = 'Not specified';
                        const salaryElem = await jobCard.$('div[data-testid="attribute_salary"], div.salary-snippet');
                        if (salaryElem) {
                            salary = await salaryElem.evaluate(el => el.textContent.trim());
                        }
                        
                        jobsCollected.push({
                            title: title.substring(0, 150),
                            company: company.substring(0, 100),
                            location: jobLocation.substring(0, 100),
                            salary: salary,
                            job_url: jobUrl,
                            source: 'indeed'
                        });
                        
                        console.log(`      ✅ ${title.substring(0, 50)} - ${company.substring(0, 30)}`);
                        await randomDelay(1000, 2000);
                        
                    } catch(e) {
                        continue;
                    }
                }
                
                // Try next page
                if (jobsCollected.length < resultsWanted && pageNum < maxPages - 1) {
                    const nextButton = await page.$('a[data-testid="pagination-next"], a[aria-label="Next"]');
                    if (nextButton) {
                        await nextButton.click();
                        await humanDelay(5, 8);
                    } else {
                        break;
                    }
                }
            }
            
            console.log(`    📊 Basic scraper found ${jobsCollected.length} jobs`);
            return jobsCollected;
            
        } catch(error) {
            console.log(`    ❌ Basic scraper error: ${error.message}`);
            return jobsCollected;
        } finally {
            await browser.close();
        }
    }
}

// ============================================
// METHOD 2: ADVANCED INDEED SCRAPER (FIXED URL)
// ============================================
class AdvancedIndeedScraper {
    constructor(country = 'in', headless = false) {
        this.country = country;
        this.headless = headless;
        
        this.domainMap = {
            'us': 'www.indeed.com',
            'uk': 'www.indeed.co.uk',
            'in': 'in.indeed.com',
            'ca': 'ca.indeed.com',
            'au': 'au.indeed.com'
        };
        this.baseDomain = this.domainMap[country] || 'in.indeed.com';
        this.baseUrl = `https://${this.baseDomain}`;
        
        this.userAgents = [
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
        ];
    }

    async _humanLikeScroll(page, maxScrolls = 3) {
        for (let i = 0; i < maxScrolls; i++) {
            await page.evaluate(() => window.scrollBy(0, Math.random() * 400 + 200));
            await randomDelay(500, 1000);
        }
    }

    async search(keyword, location, resultsWanted = 10, maxPages = 2, existingUrls = new Set()) {
        console.log(`\n🚀 METHOD 2: AdvancedIndeedScraper`);
        
        const browser = await puppeteer.launch({
            headless: this.headless,
            args: [
                '--no-sandbox',
                '--window-size=1920,1080',
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage'
            ]
        });
        
        const page = await browser.newPage();
        
        const userAgent = this.userAgents[Math.floor(Math.random() * this.userAgents.length)];
        await page.setUserAgent(userAgent);
        await page.setViewport({ width: 1920, height: 1080 });
        
        await page.setExtraHTTPHeaders({
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Referer': 'https://www.google.com/'
        });
        
        const allJobs = [];
        
        try {
            console.log("    🌐 Establishing session...");
            await page.goto(this.baseUrl, { waitUntil: 'networkidle2', timeout: 60000 });
            await humanDelay(3, 5);
            
            const searchUrl = `${this.baseUrl}/jobs?q=${encodeURIComponent(keyword)}&l=${encodeURIComponent(location)}`;
            console.log(`    🌐 Opening: ${searchUrl}`);
            await page.goto(searchUrl, { waitUntil: 'networkidle2', timeout: 60000 });
            await humanDelay(5, 8);
            await this._humanLikeScroll(page);
            
            let currentPage = 0;
            
            while (allJobs.length < resultsWanted && currentPage < maxPages) {
                console.log(`    📄 Page ${currentPage + 1}`);
                
                const jobCards = await page.$$('div.job_seen_beacon');
                console.log(`    Found ${jobCards.length} job cards`);
                
                for (const jobCard of jobCards) {
                    if (allJobs.length >= resultsWanted) break;
                    
                    try {
                        // FIXED: Extract jk from href
                        const jkLink = await jobCard.$('a[href*="jk="]');
                        if (!jkLink) continue;
                        
                        const href = await jkLink.evaluate(el => el.getAttribute('href'));
                        const jkMatch = href.match(/jk=([a-zA-Z0-9]+)/);
                        
                        if (!jkMatch) continue;
                        
                        const jkValue = jkMatch[1];
                        const jobUrl = `https://${this.baseDomain}/viewjob?jk=${jkValue}`;
                        
                        if (existingUrls.has(jobUrl)) continue;
                        
                        // Extract title
                        let title = '';
                        const titleElem = await jobCard.$('h2.jobTitle span, a[data-testid="sl-job-card-jobtitle"]');
                        if (titleElem) {
                            title = await titleElem.evaluate(el => el.textContent.trim());
                        }
                        
                        if (!title) continue;
                        
                        // Extract company
                        let company = 'Unknown';
                        const companyElem = await jobCard.$('span[data-testid="company-name"], span.companyName');
                        if (companyElem) {
                            company = await companyElem.evaluate(el => el.textContent.trim());
                        }
                        
                        // Extract location
                        let jobLocation = location;
                        const locElem = await jobCard.$('div[data-testid="text-location"], div.companyLocation');
                        if (locElem) {
                            jobLocation = await locElem.evaluate(el => el.textContent.trim());
                        }
                        
                        // Extract salary
                        let salary = 'Not specified';
                        const salaryElem = await jobCard.$('div[data-testid="attribute_salary"], div.salary-snippet');
                        if (salaryElem) {
                            salary = await salaryElem.evaluate(el => el.textContent.trim());
                        }
                        
                        allJobs.push({
                            title: title.substring(0, 150),
                            company: company.substring(0, 100),
                            location: jobLocation.substring(0, 100),
                            salary: salary,
                            job_url: jobUrl,
                            source: 'indeed'
                        });
                        
                        console.log(`      ✅ ${title.substring(0, 50)} - ${company.substring(0, 30)}`);
                        existingUrls.add(jobUrl);
                        await randomDelay(1000, 2000);
                        
                    } catch(e) {
                        continue;
                    }
                }
                
                console.log(`    📊 Collected ${allJobs.length}/${resultsWanted} jobs`);
                
                // Try next page
                if (allJobs.length < resultsWanted && currentPage < maxPages - 1) {
                    const nextButton = await page.$('a[data-testid="pagination-next"], a[aria-label="Next"]');
                    if (nextButton) {
                        await nextButton.click();
                        await humanDelay(5, 8);
                        await this._humanLikeScroll(page);
                    } else {
                        break;
                    }
                }
                
                currentPage++;
            }
            
            console.log(`    📊 Advanced scraper found ${allJobs.length} jobs`);
            return allJobs;
            
        } catch(error) {
            console.log(`    ❌ Advanced scraper error: ${error.message}`);
            return allJobs;
        } finally {
            await browser.close();
        }
    }
}

// ============================================
// MASTER SCRAPER
// ============================================
class IndeedScraper {
    constructor(country = 'in', headless = false) {
        this.country = country;
        this.headless = headless;
        this.basicScraper = new BasicIndeedScraper(country, headless);
        this.advancedScraper = new AdvancedIndeedScraper(country, headless);
        this.allJobs = [];
        this.usedMethods = [];
    }

    async _longDelayBetweenMethods(methodName) {
        const delay = Math.random() * 20 + 20;
        console.log(`\n⏰ Switching from ${methodName}. Waiting ${delay.toFixed(1)} seconds...`);
        await new Promise(res => setTimeout(res, delay * 1000));
    }

    async search(keyword, location, resultsWanted = 10, maxPages = 2, existingUrls = new Set()) {
        console.log(`\n${'='.repeat(70)}`);
        console.log(`🔍 INDEED SCRAPER`);
        console.log(`   Keyword: ${keyword}`);
        console.log(`   Location: ${location}`);
        console.log(`   Target: ${resultsWanted} jobs`);
        console.log(`${'='.repeat(70)}`);
        
        // Use the passed existingUrls parameter directly - DON'T redeclare it
        
        // Try Basic scraper
        let jobs = await this.basicScraper.search(keyword, location, resultsWanted, maxPages, existingUrls);
        this.allJobs.push(...jobs);
        this.usedMethods.push("Basic Scraper");
        
        jobs.forEach(job => existingUrls.add(job.jobUrl));
        
        if (this.allJobs.length >= resultsWanted) {
            console.log(`\n✅ Found ${this.allJobs.length} jobs using Basic Scraper`);
            return this.allJobs.slice(0, resultsWanted);
        }
        
        await this._longDelayBetweenMethods("Basic Scraper");
        
        // Try Advanced scraper
        jobs = await this.advancedScraper.search(
            keyword, location, 
            resultsWanted - this.allJobs.length, 
            maxPages, 
            existingUrls
        );
        this.allJobs.push(...jobs);
        this.usedMethods.push("Advanced Scraper");
        
        console.log(`\n${'='.repeat(70)}`);
        console.log(`📊 FINAL RESULTS: ${this.allJobs.length} jobs found`);
        console.log(`   Methods used: ${this.usedMethods.join(' → ')}`);
        console.log(`${'='.repeat(70)}`);
        
        return this.allJobs.slice(0, resultsWanted);
    }
    
    saveToFile(jobs, filename = 'indeed_jobs.json') {
        const output = {
            scraped_at: new Date().toISOString(),
            total_jobs: jobs.length,
            jobs: jobs
        };
        fs.writeFileSync(filename, JSON.stringify(output, null, 2));
        console.log(`💾 Saved to ${filename}`);
    }
}

// ============================================
// CLI INTERFACE FOR PYTHON INTEGRATION
// ============================================

if (require.main === module) {
    const args = process.argv.slice(2);
    const keyword = args[0] || "python developer";
    const location = args[1] || "Bangalore";
    const maxJobs = parseInt(args[2]) || 10;
    const headless = args[3] !== 'false';
    const existingUrlsStr = args[4] || "";
    
    const existingUrls = new Set(existingUrlsStr ? existingUrlsStr.split(',') : []);
    
    (async () => {
        try {
            const scraper = new IndeedScraper('in', headless);
            const jobs = await scraper.search(keyword, location, maxJobs, 2, existingUrls);
            
            // Only JSON goes to stdout (console.log is already redirected to stderr)
            process.stdout.write(JSON.stringify({
                success: true,
                method_used: scraper.usedMethods[scraper.usedMethods.length - 1],
                total_jobs: jobs.length,
                jobs: jobs
            }));
            
            process.exit(0);
        } catch (error) {
            process.stdout.write(JSON.stringify({
                success: false,
                error: error.message,
                jobs: []
            }));
            process.exit(1);
        }
    })();
}