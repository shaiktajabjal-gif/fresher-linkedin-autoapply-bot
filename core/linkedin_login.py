# core/linkedin_login.py
# Robust LinkedIn login with stealth typing and checkpoint handling

import logging
import time
import random

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from core.browser import human_delay

log = logging.getLogger(__name__)


def _type_slow(element, text: str):
    """Type each character with a human-like random delay."""
    element.clear()
    time.sleep(0.3)
    for ch in text:
        element.send_keys(ch)
        time.sleep(random.uniform(0.08, 0.18))


def login(driver, wait, email: str, password: str) -> bool:
    """
    Logs into LinkedIn with stealth typing.
    Handles: success, security checkpoint, wrong password.
    Returns True on success.
    """
    try:
        log.info(f"Navigating to LinkedIn login for: {email}")
        driver.get("https://www.linkedin.com/login")
        human_delay(2, 4)

        # ── Fill email ────────────────────────────────────────────────────────
        try:
            email_field = wait.until(
                EC.element_to_be_clickable((By.ID, "username"))
            )
        except TimeoutException:
            log.error("Login page did not load — check internet connection.")
            return False

        email_field.click()
        human_delay(0.4, 0.8)
        _type_slow(email_field, email)
        human_delay(0.5, 1.0)

        # ── Fill password ─────────────────────────────────────────────────────
        try:
            pass_field = driver.find_element(By.ID, "password")
        except NoSuchElementException:
            log.error("Password field not found.")
            return False

        pass_field.click()
        human_delay(0.3, 0.6)
        _type_slow(pass_field, password)
        human_delay(0.5, 1.0)

        # ── Click Sign In ─────────────────────────────────────────────────────
        try:
            sign_in = driver.find_element(
                By.CSS_SELECTOR,
                "button[type='submit'], button[data-litms-control-urn='login-submit']"
            )
            sign_in.click()
        except NoSuchElementException:
            pass_field.send_keys(Keys.RETURN)

        human_delay(5, 7)

        # ── Check result ──────────────────────────────────────────────────────
        return _check_login_result(driver, email)

    except Exception as e:
        log.error(f"Login exception: {e}")
        return False


def _check_login_result(driver, email: str) -> bool:
    """Inspect the page after login attempt and return True if logged in."""
    url = driver.current_url
    log.info(f"Post-login URL: {url}")

    # ── Already on feed / home ────────────────────────────────────────────────
    success_markers = ["feed", "mynetwork", "jobs", "messaging", "notifications"]
    if any(m in url for m in success_markers):
        log.info(f"✅ Logged in successfully as {email}")
        return True

    # ── Security checkpoint ───────────────────────────────────────────────────
    checkpoint_markers = ["checkpoint", "challenge", "verification",
                          "security", "pin", "two-step", "authwall"]
    if any(m in url for m in checkpoint_markers):
        log.warning("LinkedIn security check / 2FA detected.")
        print("\n" + "=" * 60)
        print("⚠️  LinkedIn requires a security check or 2FA code.")
        print("   Complete it in the Chrome window that just opened.")
        print("   Then press ENTER here to continue.")
        print("=" * 60)
        input()
        human_delay(2, 3)
        # Re-check after user action
        url2 = driver.current_url
        if any(m in url2 for m in success_markers):
            log.info("✅ Logged in after security check.")
            return True
        log.error("Still not logged in after security check.")
        return False

    # ── Still on login page — wrong credentials ───────────────────────────────
    if "login" in url or "signin" in url:
        # Try to read the error message
        error_msg = ""
        for sel in [
            "#error-for-password",
            "#error-for-username",
            ".alert-content",
            "[role='alert']",
            ".form__error--visible",
        ]:
            try:
                el = driver.find_element(By.CSS_SELECTOR, sel)
                txt = el.text.strip()
                if txt:
                    error_msg = txt
                    break
            except Exception:
                continue

        if error_msg:
            log.error(f"LinkedIn error: {error_msg}")
        else:
            log.error("Login failed — still on login page. Wrong password or LinkedIn blocked.")
        return False

    # ── Any other LinkedIn page = probably logged in ───────────────────────────
    if "linkedin.com" in url:
        log.info(f"✅ Logged in (landed on: {url})")
        return True

    log.error(f"Unknown post-login state: {url}")
    return False
