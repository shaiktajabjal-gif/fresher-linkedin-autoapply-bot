# test_login.py
# Run this FIRST to verify your LinkedIn credentials work before using the app.
# Usage: python test_login.py

import os
from dotenv import load_dotenv
from core.browser import build_driver
from core.linkedin_login import login

load_dotenv()

email    = os.getenv("LINKEDIN_EMAIL", "").strip()
password = os.getenv("LINKEDIN_PASSWORD", "").strip()

if not email or not password:
    print("\n❌ No credentials found in .env")
    print("   Open .env and fill in:")
    print("   LINKEDIN_EMAIL=your@email.com")
    print("   LINKEDIN_PASSWORD=yourpassword\n")
else:
    print(f"\n🔍 Testing login for: {email}")
    print("   Chrome will open — watch it log in...\n")

    driver, wait = build_driver(headless=False)
    try:
        success = login(driver, wait, email, password)
        if success:
            print("✅ Login SUCCESSFUL! Your credentials work.")
            print("   You can now use the app: streamlit run app.py")
        else:
            print("❌ Login FAILED.")
            print("   Check your email and password in .env")
    finally:
        input("\nPress ENTER to close the browser...")
        driver.quit()
