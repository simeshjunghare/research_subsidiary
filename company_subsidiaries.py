from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from urllib.parse import quote_plus
import time
import tempfile
import os
import shutil
from typing import Dict, List, Set
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# Suppress webdriver-manager logs
os.environ['WDM_LOG_LEVEL'] = '0'

# Chrome binary path - auto-detected or you can specify manually
CHROME_BINARY = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

def clear_webdriver_cache():
    """Clear the webdriver-manager cache to fix corrupted ChromeDriver"""
    try:
        # Get the cache directory
        cache_dir = os.path.expanduser("~/.wdm")
        if os.path.exists(cache_dir):
            shutil.rmtree(cache_dir)
            print("Cleared webdriver-manager cache")
    except Exception as e:
        print(f"Warning: Could not clear cache: {e}")

def create_chrome_driver():
    """Create a new Chrome driver instance with anti-detection settings"""
    import random
    
    # Rotate user agents to avoid detection
    user_agents = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.7204.49 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.6834.110 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.6874.92 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.7204.49 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.7204.49 Safari/537.36"
    ]
    
    chrome_opts = Options()
    # Run headless but mask automation
    chrome_opts.add_argument("--headless=new")  # newer headless mode is less detectable
    chrome_opts.add_argument("--disable-gpu")
    chrome_opts.add_argument("--no-sandbox")
    chrome_opts.add_argument("--disable-blink-features=AutomationControlled")
    chrome_opts.binary_location = CHROME_BINARY
    
    # Use random user agent
    chrome_opts.add_argument(f"user-agent={random.choice(user_agents)}")
    
    # Additional anti-detection measures
    chrome_opts.add_argument("--disable-web-security")
    chrome_opts.add_argument("--allow-running-insecure-content")
    chrome_opts.add_argument("--ignore-certificate-errors")
    chrome_opts.add_argument("--ignore-ssl-errors")
    chrome_opts.add_argument("--ignore-certificate-errors-spki-list")
    chrome_opts.add_argument("--disable-features=VizDisplayCompositor")
    
    # Randomize window size slightly
    width = random.randint(1200, 1400)
    height = random.randint(800, 1000)
    chrome_opts.add_argument(f"--window-size={width},{height}")

    # Suppress warnings and logs
    chrome_opts.add_argument("--disable-logging")
    chrome_opts.add_argument("--disable-dev-shm-usage")
    chrome_opts.add_argument("--disable-extensions")
    chrome_opts.add_argument("--disable-plugins")
    chrome_opts.add_argument("--disable-images")
    chrome_opts.add_argument("--disable-notifications")
    chrome_opts.add_argument("--disable-popup-blocking")
    chrome_opts.add_argument("--disable-translate")
    chrome_opts.add_argument("--disable-background-timer-throttling")
    chrome_opts.add_argument("--disable-renderer-backgrounding")
    chrome_opts.add_argument("--disable-backgrounding-occluded-windows")
    chrome_opts.add_argument("--disable-client-side-phishing-detection")
    chrome_opts.add_argument("--disable-sync")
    chrome_opts.add_argument("--disable-default-apps")
    chrome_opts.add_argument("--mute-audio")
    chrome_opts.add_argument("--no-first-run")
    chrome_opts.add_argument("--no-default-browser-check")
    chrome_opts.add_argument("--log-level=3")  # Suppress INFO, WARNING, and ERROR
    chrome_opts.add_argument("--silent")
    chrome_opts.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    chrome_opts.add_experimental_option('useAutomationExtension', False)

    # Use a new temporary directory for each driver instance
    chrome_opts.add_argument(f"--user-data-dir={tempfile.mkdtemp()}")

    # Try to create the driver with error handling
    max_retries = 3
    for attempt in range(max_retries):
        try:
            # Auto-download and manage ChromeDriver
            service = Service(ChromeDriverManager().install(), log_output=os.devnull)
            service.creation_flags = 0x08000000  # Suppress console window on Windows
            
            driver = webdriver.Chrome(service=service, options=chrome_opts)
            
            # Execute script to remove webdriver property
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            return driver
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {str(e)}")
            if "is not a valid Win32 application" in str(e) or "WinError 193" in str(e):
                print("Detected corrupted ChromeDriver, clearing cache...")
                clear_webdriver_cache()
                time.sleep(2)  # Wait a bit before retrying
            elif attempt == max_retries - 1:
                print("All attempts failed. Please try the following:")
                print("1. Update Chrome to the latest version")
                print("2. Restart your terminal/command prompt")
                print("3. Run: pip install --upgrade selenium webdriver-manager")
                raise e
            else:
                time.sleep(2)  # Wait before retry

def get_subsidiaries_single_search(company_name: str) -> List[str]:
    """Get subsidiaries for a single company using a new driver instance"""
    query = quote_plus(f"{company_name} Subsidiary")
    url = f"https://www.google.com/search?q={query}"
    
    driver = None
    try:
        driver = create_chrome_driver()
        driver.get(url)
        # 1) Wait for the main results to show up
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "search"))
        )
        # 2) Give Google a moment to inject dynamic panels
        time.sleep(2)

        # 3) Now collect any <a data-entityname>
        elems = driver.find_elements(By.CSS_SELECTOR, "a[data-entityname]")
        names = [e.get_attribute("data-entityname").strip()
                 for e in elems if e.get_attribute("data-entityname").strip()]

        return list(dict.fromkeys(names))  # dedupe
    except Exception as e:
        print(f"Error searching for {company_name}: {str(e)}")
        return []
    finally:
        if driver:
            try:
                driver.quit()
            except:
                pass

def get_subsidiaries_hierarchy(company_name: str, max_depth: int = 10, delay_between_searches: float = 3.0, max_workers: int = 2) -> Dict:
    """
    Get hierarchical subsidiaries for a company using multithreading with consistent parallelism
    
    Args:
        company_name: The root company name
        max_depth: Maximum depth to search (default: 10 levels)
        delay_between_searches: Delay between searches in seconds (default: 3.0)
        max_workers: Maximum number of concurrent threads (default: 2)
    
    Returns:
        Dictionary containing the hierarchical structure
    """
    print(f"Starting hierarchical subsidiary research for: {company_name}")
    print(f"Maximum depth: {max_depth} levels")
    print(f"Delay: {delay_between_searches} seconds, workers: {max_workers}")
    print("-" * 60)
    
    # Track all companies we've already searched to avoid duplicates
    searched_companies: Set[str] = set()
    searched_lock = threading.Lock()
    
    # Result structure
    hierarchy = {
        "company": company_name,
        "subsidiaries": {},
        "total_companies_found": 0
    }
    
    def search_single_company(company: str, current_depth: int) -> tuple:
        """Search for subsidiaries of a single company (thread-safe)"""
        import random
        
        # Check if already searched (thread-safe)
        with searched_lock:
            company_lower = company.lower().strip()
            if company_lower in searched_companies:
                return company, [], True  # company, subsidiaries, already_searched
            searched_companies.add(company_lower)
        
        # Display current search
        indent = "  " * (current_depth - 1)
        print(f"{indent}Level {current_depth}: Searching for subsidiaries of '{company}'...")
        
        # Use consistent delay across all levels
        base_delay = delay_between_searches
        
        # Add randomization to make traffic patterns more natural
        variation = random.uniform(0.5, 1.5)  # Random multiplier between 0.5 and 1.5
        search_delay = base_delay * variation
        
        # Add delay before search to avoid bot detection
        if search_delay > 0:
            time.sleep(search_delay)
        
        # Search for subsidiaries
        subsidiaries = get_subsidiaries_single_search(company)
        
        if subsidiaries:
            print(f"{indent}  Found {len(subsidiaries)} subsidiaries: {', '.join(subsidiaries)}")
        else:
            print(f"{indent}  No subsidiaries found for '{company}'")
        
        return company, subsidiaries, False
    
    def search_level(companies_to_search: List[str], current_depth: int) -> Dict:
        """Search for subsidiaries at each level using thread pool with consistent parallelism"""
        if current_depth > max_depth or not companies_to_search:
            return {}
        
        level_results = {}
        
        # Use consistent worker count across all levels
        level_max_workers = max_workers
        print(f"Level {current_depth}: Using {level_max_workers} workers")
        
        # Use thread pool for parallel processing
        with ThreadPoolExecutor(max_workers=level_max_workers) as executor:
            # Submit all search tasks
            future_to_company = {
                executor.submit(search_single_company, company, current_depth): company
                for company in companies_to_search
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_company):
                try:
                    company, subsidiaries, already_searched = future.result()
                    
                    if already_searched:
                        continue
                    
                    level_results[company] = {"subsidiaries": {}}
                    
                    if subsidiaries:
                        # Don't update total count here, we'll count at the end to avoid duplicates
                        
                        # If not at max depth, recursively search subsidiaries
                        if current_depth < max_depth:
                            next_level_results = search_level(subsidiaries, current_depth + 1)
                            level_results[company]["subsidiaries"] = next_level_results
                        else:
                            # At max depth, store subsidiaries but don't search further
                            for subsidiary in subsidiaries:
                                level_results[company]["subsidiaries"][subsidiary] = {"subsidiaries": {}}
                    
                except Exception as e:
                    company = future_to_company[future]
                    print(f"Error searching for {company}: {str(e)}")
                    level_results[company] = {"subsidiaries": {}}
        
        return level_results
    
    # Start the recursive search
    hierarchy["subsidiaries"] = search_level([company_name], 1)
    
    # Count all unique companies in the hierarchy
    def count_companies(node):
        count = 1  # count the current company
        for company, data in node.get("subsidiaries", {}).items():
            count += count_companies(data)
        return count
    
    # Update the total count with the accurate number
    if hierarchy["subsidiaries"]:
        hierarchy["total_companies_found"] = count_companies({"subsidiaries": hierarchy["subsidiaries"]}) - 1  # subtract 1 to exclude the root company
    
    return hierarchy

def print_hierarchy(hierarchy: Dict, indent: int = 0):
    """Print the hierarchy in a readable format"""
    prefix = "  " * indent
    
    if indent == 0:
        print(f"\n{'='*60}")
        print(f"SUBSIDIARY HIERARCHY FOR: {hierarchy['company']}")
        print(f"Total companies found: {hierarchy['total_companies_found']}")
        print(f"{'='*60}")
    
    for company, data in hierarchy["subsidiaries"].items():
        print(f"{prefix}├── {company}")
        if data["subsidiaries"]:
            print_hierarchy(data, indent + 1)

def save_hierarchy_to_file(hierarchy: Dict, filename: str = None):
    """Save the hierarchy to a text file"""
    if filename is None:
        filename = f"{hierarchy['company']}_subsidiary_hierarchy.txt"
    
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(f"SUBSIDIARY HIERARCHY FOR: {hierarchy['company']}\n")
        f.write(f"Total companies found: {hierarchy['total_companies_found']}\n")
        f.write(f"Generated on: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("="*60 + "\n\n")
        
        def write_level(data, indent=0):
            prefix = "  " * indent
            for company, info in data["subsidiaries"].items():
                f.write(f"{prefix}├── {company}\n")
                if info["subsidiaries"]:
                    write_level(info, indent + 1)
        
        write_level(hierarchy)
    
    print(f"\nHierarchy saved to: {filename}")

if __name__ == "__main__":
    print("Company Subsidiary Hierarchy Research Tool")
    print("=" * 50)
    
    # Test driver creation first
    print("Testing Chrome driver setup...")
    try:
        test_driver = create_chrome_driver()
        test_driver.quit()
        print("✓ Chrome driver setup successful!")
    except Exception as e:
        print(f"✗ Chrome driver setup failed: {e}")
        print("\nTroubleshooting steps:")
        print("1. Make sure Google Chrome is installed and up to date")
        print("2. Try running: pip install --upgrade selenium webdriver-manager")
        print("3. Restart your terminal and try again")
        exit(1)
    
    company = input("Enter Company Name: ").strip()
    
    # Get user preferences
    try:
        max_depth = int(input("Enter maximum depth to search (default: 10): ") or "10")
    except ValueError:
        max_depth = 10
    
    try:
        delay = float(input("Enter delay between searches for Level 1 in seconds (default: 3.0): ") or "3.0")
    except ValueError:
        delay = 3.0
    
    try:
        max_workers = int(input("Enter max concurrent workers for Level 1 (default: 2): ") or "2")
        # Cap max workers to avoid bot detection at level 1
        max_workers = min(max_workers, 4)
    except ValueError:
        max_workers = 2
    
    print(f"\nStrategy:")
    print(f"- All levels: {max_workers} workers, {delay}s delay (consistent)")
    print("- Each company gets its own driver for parallel processing")
    
    save_to_file = input("Save results to file? (y/n, default: y): ").lower().strip()
    save_to_file = save_to_file != 'n'
    
    # Perform hierarchical search
    hierarchy = get_subsidiaries_hierarchy(company, max_depth, delay, max_workers)
    
    # Display results
    print_hierarchy(hierarchy)
    
    # Save to file if requested
    if save_to_file:
        save_hierarchy_to_file(hierarchy)
    
    print(f"\nSearch completed! Found {hierarchy['total_companies_found']} companies across all levels.") 