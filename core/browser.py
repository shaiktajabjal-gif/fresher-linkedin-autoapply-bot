# core/browser.py
# Handles Chrome browser setup using undetected-chromedriver to avoid LinkedIn bot detection

import time
import random
import logging
import undetected_chromedriver as uc
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)


def human_delay(min_s: float = 1.0, max_s: float = 3.0):
    """Random sleep to mimic human behaviour."""
    time.sleep(random.uniform(min_s, max_s))


def build_driver(headless: bool = False) -> tuple:
    """
    Creates an undetected Chrome driver that bypasses LinkedIn bot detection.
    Returns (driver, wait).
    """
    options = uc.ChromeOptions()

    if headless:
        options.add_argument("--headless=new")

    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1366,768")
    options.add_argument("--start-maximized")
    options.add_argument("--lang=en-US")
    options.add_argument("--disable-notifications")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )

    driver = uc.Chrome(options=options, use_subprocess=True)
    driver.set_page_load_timeout(30)
    wait = WebDriverWait(driver, 15)

    log.info("Browser launched successfully.")
    return driver, wait
