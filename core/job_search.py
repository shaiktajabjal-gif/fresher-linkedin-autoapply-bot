# core/job_search.py
# Searches LinkedIn for fresher jobs with Easy Apply filter

import logging
import time
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from core.browser import human_delay
import urllib.parse

log = logging.getLogger(__name__)

# Fresher-specific filters
EXPERIENCE_LEVELS = {
    "fresher":    "1",   # Internship
    "entry":      "2",   # Entry level
    "both":       "1,2", # Internship + Entry level
}


def build_search_url(keyword: str, location: str, experience: str = "both", easy_apply: bool = True) -> str:
    """Build a LinkedIn job search URL with fresher filters."""
    base = "https://www.linkedin.com/jobs/search/?"
    params = {
        "keywords": keyword,
        "location": location,
        "f_E":      EXPERIENCE_LEVELS.get(experience, "1,2"),  # Experience level
        "sortBy":   "DD",  # Date posted (newest first)
    }
    if easy_apply:
        params["f_LF"] = "f_AL"  # Easy Apply only

    return base + urllib.parse.urlencode(params)


def scroll_job_list(driver, scrolls: int = 3):
    """Scroll the job list panel to load more results."""
    try:
        list_panel = driver.find_element(
            By.CSS_SELECTOR,
            ".jobs-search-results-list, .scaffold-layout__list"
        )
        for _ in range(scrolls):
            driver.execute_script("arguments[0].scrollTop += 600;", list_panel)
            human_delay(1.0, 2.0)
    except Exception:
        for _ in range(scrolls):
            driver.execute_script("window.scrollBy(0, 600);")
            human_delay(1.0, 2.0)


def extract_jobs(driver, max_jobs: int = 15) -> list:
    """Extract job cards from LinkedIn search results."""
    jobs = []

    selectors = [
        "li.scaffold-layout__list-item",
        ".jobs-search-results__list-item",
        "li.ember-view.occludable-update",
    ]

    cards = []
    for sel in selectors:
        cards = driver.find_elements(By.CSS_SELECTOR, sel)
        if cards:
            break

    log.info(f"Found {len(cards)} job cards on page.")

    for card in cards[:max_jobs]:
        try:
            job = {}

            # Title
            try:
                title_el = card.find_element(By.CSS_SELECTOR,
                    ".job-card-list__title, .job-card-container__link, a.job-card-list__title--link")
                job["title"]   = title_el.text.strip()
                job["job_url"] = title_el.get_attribute("href") or ""
            except NoSuchElementException:
                job["title"]   = "Unknown Title"
                job["job_url"] = ""

            # Company
            try:
                comp_el = card.find_element(By.CSS_SELECTOR,
                    ".job-card-container__primary-description, "
                    ".artdeco-entity-lockup__subtitle span, "
                    ".job-card-container__company-name")
                job["company"] = comp_el.text.strip()
            except NoSuchElementException:
                job["company"] = "Unknown Company"

            # Location
            try:
                loc_el = card.find_element(By.CSS_SELECTOR,
                    ".job-card-container__metadata-item, "
                    ".artdeco-entity-lockup__caption span, "
                    ".job-card-container__metadata-wrapper li")
                job["location"] = loc_el.text.strip()
            except NoSuchElementException:
                job["location"] = "Not specified"

            # Easy Apply badge
            try:
                card.find_element(By.CSS_SELECTOR,
                    ".job-card-container__apply-method, "
                    "li-icon[type='linkedin-bug']")
                job["easy_apply"] = True
            except NoSuchElementException:
                job["easy_apply"] = False

            job["element"] = card
            job["status"]  = "pending"
            jobs.append(job)

        except Exception as e:
            log.debug(f"Card parse error: {e}")
            continue

    return jobs


def search_jobs(driver, wait, keyword: str, location: str,
                max_jobs: int = 15, experience: str = "both",
                easy_apply: bool = True) -> list:
    """Full job search: navigate, scroll, extract."""
    try:
        url = build_search_url(keyword, location, experience, easy_apply)
        log.info(f"Searching: {keyword} in {location}")
        driver.get(url)
        human_delay(3, 5)

        # Wait for results
        try:
            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR,
                ".jobs-search-results-list, .scaffold-layout__list, "
                ".jobs-search-results__list")))
        except TimeoutException:
            log.warning("Job list slow to load, continuing anyway.")

        human_delay(2, 3)
        scroll_job_list(driver, scrolls=4)

        jobs = extract_jobs(driver, max_jobs=max_jobs)
        log.info(f"Extracted {len(jobs)} jobs.")
        return jobs

    except Exception as e:
        log.error(f"Search error: {e}")
        return []
