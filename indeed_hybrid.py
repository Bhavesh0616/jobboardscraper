"""
Hybrid Indeed Scraper - JS first, then Python fallback
"""

import subprocess
import json
import sys
import os
from indeed import IndeedScraper as PythonIndeedScraper

class HybridIndeedScraper:
    def __init__(self, country="in", headless=True):
        self.country = country
        self.headless = headless
        self.js_scraper_path = os.path.join(os.path.dirname(__file__), "indeed_puppeteer.js")
        
    def _run_js_scraper(self, keyword, location, results_wanted, existing_urls=None):
        """Run JavaScript scraper and return jobs"""
        try:
            url_list = []
            if existing_urls:
                for url in existing_urls:
                    if url and isinstance(url, str):
                        url_list.append(url)
            
            existing_urls_str = ",".join(url_list[:1000]) if url_list else ""
            
            cmd = [
                "node", 
                self.js_scraper_path, 
                keyword, 
                location, 
                str(results_wanted),
                str(self.headless),
                existing_urls_str
            ]
            
            print(f"🔧 Running command: node {self.js_scraper_path} {keyword} {location} {results_wanted} {self.headless}")
            
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=300,
                cwd=os.path.dirname(__file__),
                encoding='utf-8',
                errors='replace'
            )
            
            # Debug: Print what we received
            print(f"📡 Return code: {result.returncode}")
            print(f"📡 Stdout length: {len(result.stdout)}")
            print(f"📡 Stderr length: {len(result.stderr)}")
            if result.stdout:
                print(f"📡 Stdout first 200 chars: {result.stdout[:200]}")
            
            if result.returncode == 0 and result.stdout:
                output = json.loads(result.stdout)
                if output.get("success"):
                    return output.get("jobs", [])
            else:
                print(f"⚠️ JS scraper return code: {result.returncode}")
                if result.stderr:
                    print(f"⚠️ JS scraper stderr: {result.stderr[:500]}")
                        
        except subprocess.TimeoutExpired:
            print("⚠️ JS scraper timeout after 60 seconds")
        except json.JSONDecodeError as e:
            print(f"⚠️ JS scraper JSON error: {e}")
            if result.stdout:
                print(f"   Raw output: {result.stdout[:500]}")
        except Exception as e:
            print(f"⚠️ JS scraper error: {e}")
            
        return None
    
    def search(self, keyword, location, results_wanted=10, max_pages=3, existing_urls=None):
        print(f"\n{'='*70}")
        print(f"🔍 HYBRID INDEED SCRAPER")
        print(f"   Keyword: {keyword}")
        print(f"   Location: {location}")
        print(f"   Target: {results_wanted} jobs")
        print(f"   Strategy: JS Scraper → Python Scraper")
        print(f"{'='*70}")
        
        # Clean existing_urls - remove None values
        clean_urls = None
        if existing_urls:
            clean_urls = {url for url in existing_urls if url and isinstance(url, str)}
            print(f"   Existing URLs after cleaning: {len(clean_urls)}")
        
        # Try JS scraper first - PASS cleaned URLs
        print("\n🚀 Attempting JavaScript scraper...")
        js_jobs = self._run_js_scraper(keyword, location, results_wanted, clean_urls)
        
        if js_jobs is not None and len(js_jobs) > 0:
            print(f"✅ JS scraper found {len(js_jobs)} jobs")
            return js_jobs
        
        # Fallback to Python scraper
        print("\n⚠️ JS scraper failed or returned no jobs")
        print("🔄 Falling back to Python multi-fallback scraper...")
        
        python_scraper = PythonIndeedScraper(country=self.country, headless=self.headless)
        python_jobs = python_scraper.search(
            keyword=keyword,
            location=location,
            results_wanted=results_wanted,
            max_pages=max_pages,
            existing_urls=clean_urls  # Pass cleaned URLs
        )
        
        return python_jobs

# For compatibility with app.py
SimpleIndeedScraper = HybridIndeedScraper