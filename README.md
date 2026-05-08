# Multi Job Board Scraper

A professional job aggregation platform that scrapes job listings from multiple job boards and company career portals simultaneously.

## Features

- **Multi-source scraping**: LinkedIn, Naukri, Indeed, Glassdoor, Shine, Internshala, Wellfound, and more
- **Company portals**: Direct scraping from career pages of companies like Mphasis, Quest Global, UST, Zensar, Birlasoft, Brillio, CitiusTech, Encora, EPAM, Hexaware, Coforge, and Kyndryl
- **Time filtering**: Filter jobs by posted time (last 24 hours, 3 days, 7 days, etc.)
- **Duplicate detection**: Automatically avoids saving duplicate job entries
- **Keyword matching**: Intelligent keyword filtering to get relevant results
- **Export capabilities**: Export results to CSV format
- **Search history**: Save and reload previous search results
- **Modern UI**: Clean, responsive web interface

## Tech Stack

- **Backend**: Python 3.10.11, Flask
- **Frontend**: HTML5, CSS3, JavaScript
- **Web Scraping**: Selenium, Playwright, Puppeteer, BeautifulSoup4, Requests
- **Browsers**: Chrome/Chromium

## Prerequisites

- Python 3.10.11
- Node.js (for Puppeteer scrapers)
- Chrome/Chromium browser
- Git

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/multi-job-board-scraper.git
cd multi-job-board-scraper