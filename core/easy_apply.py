# core/easy_apply.py
# Handles the full LinkedIn Easy Apply multi-step form flow

import logging
import time
import random
from core.logger import setup_logger
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait
from selenium.common.exceptions import (
    NoSuchElementException, TimeoutException,
    ElementClickInterceptedException, StaleElementReferenceException
)
from core.browser import human_delay

log = setup_logger("fresherbot")

# ── Helpers ────────────────────────────────────────────────────────────────────

def safe_click(driver, element):
    """Click with JS fallback."""
    try:
        element.click()
    except ElementClickInterceptedException:
        driver.execute_script("arguments[0].click();", element)


def type_human(element, text: str):
    """Type text with human-like delays."""
    element.clear()
    for ch in str(text):
        element.send_keys(ch)
        time.sleep(random.uniform(0.03, 0.09))


def get_label_text(driver, element) -> str:
    """Get the label text associated with an input field."""
    try:
        field_id = element.get_attribute("id")
        if field_id:
            label = driver.find_element(By.CSS_SELECTOR, f"label[for='{field_id}']")
            return label.text.lower().strip()
    except Exception:
        pass
    try:
        return element.get_attribute("placeholder").lower().strip()
    except Exception:
        pass
    try:
        return element.get_attribute("aria-label").lower().strip()
    except Exception:
        pass
    return ""


# ── Form Filler ────────────────────────────────────────────────────────────────

def fill_text_fields(driver, profile: dict):
    """Fill all visible text/number inputs based on the user's profile."""
    p = profile

    # Map of keywords → values
    field_data = {
        "phone":           p.get("phone", ""),
        "mobile":          p.get("phone", ""),
        "contact":         p.get("phone", ""),
        "first name":      p.get("first_name", ""),
        "last name":       p.get("last_name", ""),
        "name":            p.get("name", ""),
        "email":           p.get("email", ""),
        "city":            p.get("city", ""),
        "location":        p.get("city", ""),
        "address":         p.get("city", ""),
        "linkedin":        p.get("linkedin_url", ""),
        "website":         p.get("portfolio", ""),
        "portfolio":       p.get("portfolio", ""),
        "github":          p.get("portfolio", ""),
        "gpa":             p.get("gpa", ""),
        "cgpa":            p.get("gpa", ""),
        "percentage":      p.get("percentage", ""),
        "experience":      "0",
        "years":           "0",
        "salary":          p.get("expected_salary", ""),
        "ctc":             p.get("expected_salary", ""),
        "notice":          "0",
        "current ctc":     "0",
        "expected ctc":    p.get("expected_salary", ""),
    }

    try:
        inputs = driver.find_elements(By.CSS_SELECTOR,
            "input[type='text'], input[type='tel'], "
            "input[type='number'], input[type='email'], "
            "input[type='url']")

        for inp in inputs:
            try:
                if not inp.is_displayed() or not inp.is_enabled():
                    continue
                current_val = inp.get_attribute("value") or ""
                if current_val.strip():
                    continue  # Already filled

                label = get_label_text(driver, inp)

                for keyword, value in field_data.items():
                    if keyword in label and value:
                        type_human(inp, value)
                        human_delay(0.2, 0.5)
                        break
            except StaleElementReferenceException:
                continue
            except Exception:
                continue
    except Exception as e:
        log.debug(f"Text field fill error: {e}")


def fill_textareas(driver, profile: dict):
    """Fill textarea fields (cover letter, summary, etc.)."""
    cover = (
        f"Dear Hiring Manager,\n\n"
        f"I am {profile.get('name','')}, a fresh graduate with a {profile.get('degree','')} "
        f"in {profile.get('field','')} from {profile.get('university','')}. "
        f"I am excited to apply for this opportunity and confident that my skills in "
        f"{profile.get('skills','')} make me a strong candidate.\n\n"
        f"I am a quick learner, highly motivated, and eager to contribute to your team. "
        f"I would welcome the opportunity to discuss how my background aligns with your needs.\n\n"
        f"Thank you for your consideration.\n\nSincerely,\n{profile.get('name','')}"
    )

    try:
        areas = driver.find_elements(By.CSS_SELECTOR, "textarea")
        for area in areas:
            try:
                if not area.is_displayed() or not area.is_enabled():
                    continue
                if area.get_attribute("value") or area.text.strip():
                    continue
                type_human(area, cover)
                human_delay(0.3, 0.6)
            except Exception:
                continue
    except Exception as e:
        log.debug(f"Textarea fill error: {e}")


def handle_radio_buttons(driver):
    """Select 'Yes' for yes/no questions, first option otherwise."""
    try:
        radios = driver.find_elements(By.CSS_SELECTOR, "input[type='radio']")
        for radio in radios:
            try:
                if not radio.is_displayed() or radio.is_selected():
                    continue
                val = (radio.get_attribute("value") or "").lower()
                label = get_label_text(driver, radio)

                # Prefer yes
                if val in ["yes", "true", "1"] or "yes" in label:
                    safe_click(driver, radio)
                    human_delay(0.2, 0.4)
            except Exception:
                continue
    except Exception as e:
        log.debug(f"Radio error: {e}")


def handle_checkboxes(driver):
    """Check required checkboxes (e.g. agree to terms)."""
    try:
        boxes = driver.find_elements(By.CSS_SELECTOR, "input[type='checkbox']")
        for box in boxes:
            try:
                if not box.is_displayed() or box.is_selected():
                    continue
                label = get_label_text(driver, box)
                # Check privacy/terms boxes
                if any(w in label for w in ["agree", "terms", "policy", "confirm", "authorize"]):
                    safe_click(driver, box)
                    human_delay(0.2, 0.4)
            except Exception:
                continue
    except Exception as e:
        log.debug(f"Checkbox error: {e}")


def handle_dropdowns(driver, profile: dict):
    """Select appropriate options in dropdowns."""
    degree_map = {
        "b.tech": "Bachelor's", "btech": "Bachelor's", "b.e": "Bachelor's",
        "bca": "Bachelor's", "b.sc": "Bachelor's", "bsc": "Bachelor's",
        "bba": "Bachelor's", "b.com": "Bachelor's", "ba": "Bachelor's",
        "m.tech": "Master's", "mca": "Master's", "mba": "Master's", "m.sc": "Master's",
        "phd": "Doctorate", "diploma": "Associate",
    }

    degree_key = profile.get("degree", "").lower().replace("/", "").replace(" ", "")
    degree_val = "Bachelor's"
    for k, v in degree_map.items():
        if k in degree_key:
            degree_val = v
            break

    answer_map = {
        "experience":       "0",
        "notice period":    "0",
        "gender":           "Male",
        "highest education":"Bachelor's",
        "degree":            degree_val,
        "work authorization": "Yes",
        "sponsorship":        "No",
        "legally authorized": "Yes",
        "disability":         "No",
        "veteran":            "No",
        "us citizen":         "No",
    }

    try:
        selects = driver.find_elements(By.TAG_NAME, "select")
        for sel_el in selects:
            try:
                if not sel_el.is_displayed():
                    continue
                sel = Select(sel_el)
                current = sel.first_selected_option.text.strip()
                if current not in ["Select an option", "Please select", "", "-- Select --"]:
                    continue

                label = get_label_text(driver, sel_el)

                filled = False
                for keyword, value in answer_map.items():
                    if keyword in label:
                        for opt in sel.options:
                            if value.lower() in opt.text.lower():
                                sel.select_by_visible_text(opt.text)
                                human_delay(0.2, 0.4)
                                filled = True
                                break
                        if filled:
                            break

                # If still unset, pick first non-empty option
                if not filled:
                    for opt in sel.options:
                        if opt.get_attribute("value") and opt.text.strip() not in ["", "Select an option"]:
                            sel.select_by_visible_text(opt.text)
                            human_delay(0.2, 0.4)
                            break
            except Exception:
                continue
    except Exception as e:
        log.debug(f"Dropdown error: {e}")


def fill_all_fields(driver, profile: dict):
    """Master function — fills every field type on the current modal page."""
    fill_text_fields(driver, profile)
    fill_textareas(driver, profile)
    handle_radio_buttons(driver)
    handle_checkboxes(driver)
    handle_dropdowns(driver, profile)


# ── Button Finders ─────────────────────────────────────────────────────────────

def find_button(driver, keywords: list):
    """Find a visible button whose text contains any of the keywords."""
    try:
        buttons = driver.find_elements(By.CSS_SELECTOR,
            "button.artdeco-button--primary, "
            "button[type='submit'], "
            "footer button")
        for btn in buttons:
            try:
                if not btn.is_displayed():
                    continue
                text = btn.text.strip().lower()
                if any(kw in text for kw in keywords):
                    return btn
            except Exception:
                continue
    except Exception:
        pass
    return None


def close_modal(driver):
    """Dismiss any open modal / discard confirmation."""
    for sel in [
        "button[aria-label='Dismiss']",
        "button[data-test-modal-close-btn]",
        ".artdeco-modal__dismiss",
        "button[aria-label='Cancel']",
    ]:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn.is_displayed():
                safe_click(driver, btn)
                human_delay(0.5, 1.0)
                break
        except Exception:
            continue

    # Confirm discard if prompted
    for sel in [
        "button[data-test-dialog-primary-btn]",
        "button[aria-label='Discard']",
    ]:
        try:
            btn = driver.find_element(By.CSS_SELECTOR, sel)
            if btn.is_displayed():
                safe_click(driver, btn)
                human_delay(0.5, 1.0)
                break
        except Exception:
            continue


# ── Main Apply Function ────────────────────────────────────────────────────────

def apply_to_job(driver, wait, job: dict, profile: dict,
                 resume_path: str = None,
                 log_callback=None) -> str:
    """
    Attempt Easy Apply for a single job.
    Returns: 'applied' | 'skipped' | 'failed'
    """

    def _log(msg):
        log.info(msg)
        if log_callback:
            log_callback(msg)

    try:
        # Click the job card to load job details
        try:
            safe_click(driver, job["element"])
            human_delay(2, 3)
        except Exception:
            if job.get("job_url"):
                driver.get(job["job_url"])
                human_delay(3, 4)

        # Find Easy Apply button in the detail panel
        try:
            easy_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR,
                "button.jobs-apply-button, "
                ".jobs-s-apply button, "
                "button[aria-label*='Easy Apply']"
            )))
            btn_text = easy_btn.text.strip().lower()

            if "easy apply" not in btn_text and "apply" not in btn_text:
                _log(f"⏭️ No Easy Apply: {job['title']} @ {job['company']}")
                return "skipped"

            safe_click(driver, easy_btn)
            human_delay(2, 3)

        except TimeoutException:
            _log(f"⏭️ Easy Apply button not found: {job['title']}")
            return "skipped"

        # ── Multi-step form loop ──
        max_steps = 10
        step = 0

        while step < max_steps:
            human_delay(1.5, 2.5)

            # Check if modal is open
            try:
                driver.find_element(By.CSS_SELECTOR,
                    ".jobs-easy-apply-modal, "
                    "[data-test-modal-id='easy-apply-modal'], "
                    ".artdeco-modal")
            except NoSuchElementException:
                # Modal closed — likely submitted or dismissed
                _log(f"✅ Applied: {job['title']} @ {job['company']}")
                return "applied"

            # Fill all fields on this page
            fill_all_fields(driver, profile)

            # Upload resume if on upload step
            if resume_path:
                try:
                    file_inp = driver.find_element(By.CSS_SELECTOR,
                        "input[type='file'][name='file'], "
                        "input[type='file']")
                    if file_inp.is_displayed() or True:
                        file_inp.send_keys(resume_path)
                        human_delay(1.5, 2.5)
                        _log("📎 Resume uploaded.")
                except NoSuchElementException:
                    pass

            human_delay(0.8, 1.5)

            # Look for Submit
            submit_btn = find_button(driver, ["submit application", "submit"])
            if submit_btn:
                safe_click(driver, submit_btn)
                human_delay(2, 3)
                _log(f"✅ Applied: {job['title']} @ {job['company']}")
                close_modal(driver)
                return "applied"

            # Look for Next / Review / Continue
            next_btn = find_button(driver, ["next", "continue", "review"])
            if next_btn:
                safe_click(driver, next_btn)
                step += 1
                continue

            # Already applied?
            try:
                driver.find_element(By.CSS_SELECTOR,
                    "[data-test-applied-badge], .jobs-applied-badge")
                _log(f"⏭️ Already applied: {job['title']} @ {job['company']}")
                close_modal(driver)
                return "skipped"
            except NoSuchElementException:
                pass

            step += 1

        _log(f"❌ Could not complete: {job['title']} @ {job['company']}")
        close_modal(driver)
        return "failed"

    except Exception as e:
        _log(f"❌ Error on {job.get('title','?')}: {e}")
        close_modal(driver)
        return "failed"
