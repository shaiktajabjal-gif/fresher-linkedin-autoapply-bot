# 🎓 Fresher LinkedIn Auto-Apply Bot

An AI-powered bot that automatically searches LinkedIn for **entry-level / fresher jobs** and applies to them using **Easy Apply** — all based on your education and skills.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔍 Smart Search | Searches LinkedIn with fresher & entry-level filters |
| 🤖 Auto-Apply | Opens Chrome, logs in, and applies to selected jobs automatically |
| 📄 Resume Upload | Uploads your PDF resume during applications |
| 📡 Live Log | Real-time log of every step the bot takes |
| 🤖 AI Advisor | GPT-4o powered career advisor for freshers |
| 📋 Applied Tracker | Tracks all jobs applied and exports the list |
| 💾 Profile Save | Your profile is saved locally for next session |

---

## 🚀 Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Add credentials to `.env`
```
LINKEDIN_EMAIL=your@email.com
LINKEDIN_PASSWORD=yourpassword
OPENAI_API_KEY=sk-...        # optional — for AI advisor
```

### 3. Run
```bash
streamlit run app.py
```
App opens at **http://localhost:8501**

---

## 📖 How to Use

1. **Fill your profile** in the sidebar — name, degree, field, skills, city, phone
2. **Upload your resume PDF** (optional but recommended)
3. **Enter LinkedIn credentials** in the sidebar
4. On the main page → Select a **job title** and **location**
5. Click **Search Jobs** — Chrome opens and searches LinkedIn
6. **Check** which jobs to apply to from the list
7. Click **Auto-Apply** — bot fills forms and submits applications
8. Watch the **Live Log** tab for real-time updates
9. Check **Applied Jobs** tab for the full list of successful applications

---

## 📁 Project Structure

```
Fresher_JobBot/
├── app.py                  ← Main Streamlit UI
├── core/
│   ├── browser.py          ← Chrome setup (undetected)
│   ├── linkedin_login.py   ← LinkedIn login handler
│   ├── job_search.py       ← Job search & extraction
│   ├── easy_apply.py       ← Easy Apply form automation
│   └── ai_advisor.py       ← GPT career advisor
├── data/
│   ├── profile.json        ← Saved profile (auto-generated)
│   └── resume.pdf          ← Your uploaded resume
├── .env                    ← Credentials (never commit)
├── requirements.txt
└── README.md
```

---

## ⚠️ Notes

- Chrome must be installed on your machine
- Works only with **LinkedIn Easy Apply** jobs
- If LinkedIn shows a **captcha or security check**, solve it manually — the bot waits
- Do not apply to hundreds of jobs at once — LinkedIn may temporarily limit your account
