/**
 * Glassdoor Job Scraper using Puppeteer with Stealth - FIXED
 * Run: node glassdoor_puppeteer.js
 */

const puppeteer = require('puppeteer-extra');
const StealthPlugin = require('puppeteer-extra-plugin-stealth');
const fs = require('fs');

puppeteer.use(StealthPlugin());

// Human-like random delay
function randomDelay(min = 2000, max = 5000) {
    const delay = Math.random() * (max - min) + min;
    return new Promise(resolve => setTimeout(resolve, delay));
}

// Type text like a human
async function humanType(page, text) {
    for (let char of text) {
        await page.keyboard.type(char, { delay: Math.random() * 100 + 50 });
        await randomDelay(50, 100);
    }
}

// Extract jobs
async function extractJobs(page, maxJobs, targetLocation, postedFilter) {
    return await page.evaluate((maxJobs, targetLocation, postedFilter) => {
        const jobs = [];
        const seenUrls = new Set();
        
        // Updated selectors for Glassdoor
        const jobCards = document.querySelectorAll(
            'li[data-test*="jobListing"]'
        );
        
        for (const card of jobCards) {
            if (jobs.length >= maxJobs) break;
            
            try {
                // Title
                let title =
                    card.querySelector('a[href*="/job-listing/"]')?.innerText?.trim() ||
                    'N/A';
                if (title === 'N/A' || title.length < 3) continue;
                
                // URL
                let partnerLink =
                    card.querySelector('a[href*="/partner/jobListing.htm"]');

                let listingLink =
                    card.querySelector('a[href*="/job-listing/"]');

                let jobUrl = '';

                if (listingLink?.href) {
                    jobUrl = listingLink.href;
                }
                else if (partnerLink?.href) {
                    jobUrl = partnerLink.href;
                }
                
                if (!jobUrl || seenUrls.has(jobUrl)) continue;
                seenUrls.add(jobUrl);
                
                // Company
                let company =
                    card.querySelector('[class*="employer"]')
                        ?.innerText
                        ?.split('\n')[0]
                        ?.trim() || 'Unknown';
                
                // Location
                let location =
                    card.querySelector('[class*="location"]')
                        ?.innerText
                        ?.trim() || targetLocation;
                
                let posted =
                    card.querySelector('[data-test="job-age"]')
                        ?.innerText
                        ?.trim() || '';

                        const normalizedPosted = posted.toLowerCase();

                        if (postedFilter && postedFilter !== 'all') {

                            // Convert posted time into numeric days
                            let daysOld = 999;

                            if (normalizedPosted.includes('24h')) {
                                daysOld = 1;
                            }
                            else if (normalizedPosted.includes('30d+')) {
                                daysOld = 30;
                            }
                            else {
                                const parsed = parseInt(normalizedPosted);

                                if (!isNaN(parsed)) {
                                    daysOld = parsed;
                                }
                            }

                            // FILTERS
                            if (postedFilter === '24h' && daysOld > 1) {
                                continue;
                            }

                            if (postedFilter === '3d' && daysOld > 3) {
                                continue;
                            }

                            if (postedFilter === '7d' && daysOld > 7) {
                                continue;
                            }

                            if (postedFilter === '15d' && daysOld > 15) {
                                continue;
                            }

                            if (postedFilter === '30d' && daysOld > 30) {
                                continue;
                            }
                        }

                const normalizedLocation = location.toLowerCase();

                const target = targetLocation.toLowerCase();

                if (
                    !normalizedLocation.includes(target) &&
                    !normalizedLocation.includes('bengaluru') &&
                    !normalizedLocation.includes('bangalore')
                ) {
                    continue;
                }

                jobs.push({
                    title,
                    company,
                    location,
                    posted,
                    job_url: jobUrl,
                    source: 'glassdoor'
                });
                console.log(`      ✅ ${title.substring(0, 50)} - ${company.substring(0, 30)}`);
            } catch(e) {}
        }
        return jobs;
    }, maxJobs, targetLocation);
}

async function scrapeGlassdoorJobs(
    keyword,
    location,
    maxJobs = 5,
    postedFilter = 'all'
) {
    // Use stderr for logs so stdout remains pure JSON
    const log = (msg) => console.error(msg);
    
    log(`🎯 GLASSDOOR SCRAPER`);
    log('\n' + '='.repeat(60));
    log(`   Keyword: ${keyword}`);
    log(`   Location: ${location}`);
    log(`   Posted: ${postedFilter}`);
    log('='.repeat(60));
    
    let browser = null;
    
    try {
        browser = await puppeteer.launch({
            headless: false,  // Set to true for background
            args: ['--no-sandbox', '--disable-setuid-sandbox', '--window-size=1920,1080']
        });
        
        const page = await browser.newPage();
        await page.setViewport({ width: 1920, height: 1080 });
        
        const searchUrl = `https://www.glassdoor.com/Job/jobs.htm?sc.keyword=${encodeURIComponent(keyword)}&sc.location=${encodeURIComponent(location)}`;
        
        log(`    🌐 Going to: ${searchUrl}`);
        await page.goto(searchUrl, { waitUntil: 'networkidle2', timeout: 60000 });
        await randomDelay(3000, 5000);
        
        // Handle popups
        try {
            await page.click('button[aria-label="Close"]').catch(() => {});
            await page.click('button:has-text("Accept")').catch(() => {});
        } catch(e) {}
        
        // Scroll
        for (let i = 0; i < 3; i++) {
            await page.evaluate(`window.scrollBy(0, ${Math.random() * 400 + 300})`);
            await randomDelay(500, 1000);
        }
        
        log(`    📋 Extracting jobs...`);
        const jobs = await extractJobs(
            page,
            maxJobs,
            location,
            postedFilter
        );
        
        // Create output
        const finalData = {
            success: true,
            keyword,
            location,
            total_jobs: jobs.length,
            jobs,
            scraped_at: new Date().toISOString()
        };

        // Save to file (optional, for debugging)
        fs.writeFileSync(
            'glassdoor_jobs.json',
            JSON.stringify(finalData, null, 2)
        );

        // IMPORTANT: Output ONLY JSON to stdout, no other text
        // This is what Flask will read
        console.log(JSON.stringify(finalData));

        return jobs;
        
    } catch (error) {
        log(`❌ Error: ${error.message}`);
        // Output error as JSON so Flask can handle it
        const errorData = {
            success: false,
            error: error.message,
            jobs: []
        };
        console.log(JSON.stringify(errorData));
        return [];
    } finally {
        if (browser) await browser.close();
    }
}

// Run
// Run - MODIFIED to output ONLY JSON when run as module
if (require.main === module) {
    const args = process.argv.slice(2);

    const keyword = args[0] || 'python developer';
    const location = args[1] || 'Bangalore';
    const maxJobs = parseInt(args[2]) || 5;
    const postedFilter = args[3] || 'all';

    scrapeGlassdoorJobs(keyword, location, maxJobs, postedFilter);
} else {
    // When imported as module, export the function
    module.exports = scrapeGlassdoorJobs;
}



// this is a working glassdoor scraper of js with location issue
