# """
# Glassdoor Hybrid Scraper - JS first, then Python fallback
# """

# import subprocess
# import json
# import os

# class HybridGlassdoorScraper:
#     def __init__(self, api_key=None, headless=True):
#         self.api_key = api_key
#         self.headless = headless
#         self.js_scraper_path = os.path.join(os.path.dirname(__file__), "glassdoor_puppeteer.js")
        
#     def _run_js_scraper(self, keyword, location, results_wanted):
#         """Run JavaScript scraper and return jobs"""
#         try:
#             cmd = [
#                 "node", 
#                 self.js_scraper_path, 
#                 keyword, 
#                 location, 
#                 str(results_wanted)
#             ]
            
#             result = subprocess.run(
#                 cmd, 
#                 capture_output=True, 
#                 text=True, 
#                 timeout=60,
#                 cwd=os.path.dirname(__file__),
#                 encoding='utf-8',
#                 errors='replace'
#             )
            
#             if result.returncode == 0 and result.stdout:
#                 output = json.loads(result.stdout)
#                 if output.get("success"):
#                     return output.get("jobs", [])
#             else:
#                 print(f"⚠️ Glassdoor JS scraper return code: {result.returncode}")
#                 if result.stderr:
#                     print(f"⚠️ Glassdoor JS stderr: {result.stderr[:200]}")
                        
#         except subprocess.TimeoutExpired:
#             print("⚠️ Glassdoor JS scraper timeout after 60 seconds")
#         except json.JSONDecodeError as e:
#             print(f"⚠️ Glassdoor JS JSON error: {e}")
#         except Exception as e:
#             print(f"⚠️ Glassdoor JS error: {e}")
            
#         return None
    
#     def search_jobs(self, keyword, location, max_jobs=10, existing_urls=None):
#         print(f"\n{'='*70}")
#         print(f"🔍 GLASSDOOR HYBRID SCRAPER")
#         print(f"   Keyword: {keyword}")
#         print(f"   Location: {location}")
#         print(f"   Target: {max_jobs} jobs")
#         print(f"   Strategy: JS Scraper → Python Scraper (BrightData)")
#         print(f"{'='*70}")
        
#         # Try JS scraper first
#         print("\n🚀 Attempting JavaScript scraper...")
#         js_jobs = self._run_js_scraper(keyword, location, max_jobs)
        
#         if js_jobs is not None and len(js_jobs) > 0:
#             print(f"✅ Glassdoor JS scraper found {len(js_jobs)} jobs")
#             if existing_urls:
#                 js_jobs = [
#                     job for job in js_jobs
#                     if job.get("job_url") not in existing_urls
#                 ]

#             return js_jobs
        
#         # Fallback to Python scraper (BrightData API)
#         print("\n⚠️ JS scraper failed or returned no jobs")
#         print("🔄 Falling back to Python scraper (BrightData API)...")
        
#         try:
#             from glassdoor import GlassdoorScraper as PythonGlassdoorScraper
#             python_scraper = PythonGlassdoorScraper(api_key=self.api_key, headless=self.headless)
#             python_jobs = python_scraper.search_jobs(keyword, location, max_jobs=max_jobs)
#             print(f"✅ Python scraper returned {len(python_jobs)} jobs")
#             return python_jobs
#         except Exception as e:
#             print(f"❌ Python scraper also failed: {e}")
#             return []

# # For compatibility with app.py
# GlassdoorScraper = HybridGlassdoorScraper


"""
Glassdoor Hybrid Scraper - JS first, then Python fallback
"""

import subprocess
import json
import os
import sys

class HybridGlassdoorScraper:
    def __init__(self, api_key=None, headless=True):
        self.api_key = api_key
        self.headless = headless
        self.js_scraper_path = os.path.join(os.path.dirname(__file__), "glassdoor_puppeteer.js")
        
    def _run_js_scraper(self, keyword, location, results_wanted):
        """Run JavaScript scraper and return jobs"""
        try:
            cmd = [
                "node", 
                self.js_scraper_path, 
                keyword, 
                location, 
                str(results_wanted)
            ]
            
            # Run with stderr captured separately
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=120,  # Increased timeout
                cwd=os.path.dirname(__file__),
                encoding='utf-8',
                errors='replace'
            )
            
            # Log stderr (debug info) for troubleshooting
            if result.stderr:
                print(f"Glassdoor JS debug: {result.stderr[:500]}")
            
            # Try to parse stdout as JSON
            if result.returncode == 0 and result.stdout:
                # Clean the output - remove any non-JSON prefixes
                stdout = result.stdout.strip()
                
                # Find the first { or [ character (start of JSON)
                json_start = -1
                for i, char in enumerate(stdout):
                    if char in '{[':
                        json_start = i
                        break
                
                if json_start != -1:
                    stdout = stdout[json_start:]
                
                try:
                    output = json.loads(stdout)
                    if output.get("success"):
                        jobs = output.get("jobs", [])
                        print(f"✅ Glassdoor JS scraper found {len(jobs)} jobs")
                        return jobs
                    else:
                        print(f"⚠️ Glassdoor JS reported error: {output.get('error', 'Unknown')}")
                        return None
                except json.JSONDecodeError as e:
                    print(f"⚠️ Glassdoor JS JSON error: {e}")
                    print(f"   Output preview: {stdout[:200]}")
                    return None
            else:
                print(f"⚠️ Glassdoor JS scraper return code: {result.returncode}")
                return None
                        
        except subprocess.TimeoutExpired:
            print("⚠️ Glassdoor JS scraper timeout after 120 seconds")
        except FileNotFoundError:
            print("⚠️ Node.js not found! Make sure Node.js is installed and in PATH")
        except Exception as e:
            print(f"⚠️ Glassdoor JS error: {e}")
            
        return None
    
    def search_jobs(self, keyword, location, max_jobs=10, existing_urls=None):
        print(f"\n{'='*70}")
        print(f"🔍 GLASSDOOR HYBRID SCRAPER")
        print(f"   Keyword: {keyword}")
        print(f"   Location: {location}")
        print(f"   Target: {max_jobs} jobs")
        print(f"   Strategy: JS Scraper → Python Scraper (BrightData)")
        print(f"{'='*70}")
        
        # Try JS scraper first
        print("\n🚀 Attempting JavaScript scraper...")
        js_jobs = self._run_js_scraper(keyword, location, max_jobs)
        
        if js_jobs is not None and len(js_jobs) > 0:
            print(f"✅ Glassdoor JS scraper found {len(js_jobs)} jobs")
            if existing_urls:
                original_count = len(js_jobs)
                js_jobs = [
                    job for job in js_jobs
                    if job.get("job_url") not in existing_urls
                ]
                print(f"   Filtered out {original_count - len(js_jobs)} duplicates")
            
            print(f"   Returning {len(js_jobs)} jobs")
            return js_jobs
        
        # Fallback to Python scraper (BrightData API)
        print("\n⚠️ JS scraper failed or returned no jobs")
        print("🔄 Falling back to Python scraper (BrightData API)...")
        
        try:
            from glassdoor import GlassdoorScraper as PythonGlassdoorScraper
            python_scraper = PythonGlassdoorScraper(api_key=self.api_key, headless=self.headless)
            python_jobs = python_scraper.search_jobs(keyword, location, max_jobs=max_jobs)
            print(f"✅ Python scraper returned {len(python_jobs)} jobs")
            return python_jobs
        except Exception as e:
            print(f"❌ Python scraper also failed: {e}")
            import traceback
            traceback.print_exc()
            return []

# For compatibility with app.py
GlassdoorScraper = HybridGlassdoorScraper