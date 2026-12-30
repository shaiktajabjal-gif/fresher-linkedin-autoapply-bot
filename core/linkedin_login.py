# core/linkedin_login.py
# Handles LinkedIn login with security-check detection

import logging
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from core.browser import human_delay

log = logging.getLogger(__name__)


def login(driver, wait, email: str, password: str) -> bool:
    """
    Logs into LinkedIn. Waits for user to solve captcha/checkpoint if triggered.
    Returns True on success, False on failure.
    """
    try:
        driver.get("https://www.linkedin.com/login")
        human_delay(2, 3)

        # Fill email
        email_field = wait.until(EC.presence_of_element_located((By.ID, "username")))
        email_field.clear()
        for ch in email:
            email_field.send_keys(ch)
            human_delay(0.05, 0.12)

        human_delay(0.5, 1.0)

        # Fill password
        pass_field = driver.find_element(By.ID, "password")
        pass_field.clear()
        for ch in password:
            pass_field.send_keys(ch)
            human_delay(0.04, 0.10)

        human_delay(0.5, 1.0)
        pass_field.send_keys(Keys.RETURN)
        human_delay(4, 6)

        url = driver.current_url

        # Success
        if any(p in url for p in ["feed", "mynetwork", "jobs", "messaging"]):
            log.info("Login successful.")
            return True

        # Security checkpoint
        if any(p in url for p in ["checkpoint", "challenge", "verification", "pin"]):
            log.warning("LinkedIn security check detected.")
            print("\n" + "="*60)
            print("⚠️  LinkedIn requires verification.")
            print("   Please complete the check in the browser window.")
            print("   Press ENTER here once you're logged in.")
            print("="*60)
            input()
            human_delay(2, 3)
            return True

        # Wrong credentials
        try:
            error = driver.find_element(By.CSS_SELECTOR, "#error-for-password, .alert-error, [role='alert']")
            log.error(f"Login error: {error.text.strip()}")
        except Exception:
            pass

        log.error("Login failed — unknown reason.")
        return False

    except TimeoutException:
        log.error("Login page did not load in time.")
        return False
    except Exception as e:
        log.error(f"Login exception: {e}")
        return False
