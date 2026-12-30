# app.py  —  Fresher LinkedIn Auto-Apply Bot
# Streamlit UI that orchestrates login → search → review → apply

import streamlit as st
import threading
import time
import os
import json
import random
from pathlib import Path
from dotenv import load_dotenv

from core.browser      import build_driver, human_delay
from core.linkedin_login import login as linkedin_login
from core.job_search   import search_jobs
from core.easy_apply   import apply_to_job, close_modal
from core.ai_advisor   import get_advice, suggest_job_titles

load_dotenv()

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Fresher Job Bot | LinkedIn Auto-Apply",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Background */
.stApp { background:#07090f; color:#e2e8f0; }
[data-testid="stSidebar"] { background:#0d1117; border-right:1px solid #1e2433; }

/* Typography */
.brand { font-size:30px; font-weight:900;
    background:linear-gradient(135deg,#0ea5e9,#6366f1);
    -webkit-background-clip:text; -webkit-text-fill-color:transparent; }
.tagline { color:#64748b; font-size:13px; margin-bottom:18px; }
.sec-head { color:#0ea5e9; font-size:11px; font-weight:700;
    text-transform:uppercase; letter-spacing:1.2px; margin-bottom:8px; }

/* Stat cards */
.stat { background:#0d1117; border:1px solid #1e2433; border-radius:14px;
    padding:18px 10px; text-align:center; }
.stat-n { font-size:38px; font-weight:900; }
.stat-l { color:#64748b; font-size:12px; margin-top:4px; }
.c-blue   { color:#38bdf8; }
.c-green  { color:#4ade80; }
.c-yellow { color:#facc15; }
.c-red    { color:#f87171; }

/* Job cards */
.jcard { background:#0d1117; border:1px solid #1e2433; border-radius:12px;
    padding:14px 16px; margin:8px 0; transition:border-color .2s; }
.jcard:hover { border-color:#0ea5e9; }
.jcard-title { font-weight:700; font-size:15px; color:#e2e8f0; }
.jcard-co    { color:#94a3b8; font-size:13px; }
.jcard-loc   { color:#64748b; font-size:12px; }
.badge-ea    { background:#0c2a3a; color:#38bdf8;
    padding:2px 9px; border-radius:20px; font-size:11px; font-weight:600; }

/* Log box */
.logbox { background:#0d1117; border:1px solid #1e2433; border-radius:10px;
    padding:14px; height:340px; overflow-y:auto;
    font-family:monospace; font-size:12px; color:#94a3b8; }

/* Buttons */
.stButton>button { background:linear-gradient(135deg,#0ea5e9,#6366f1);
    color:white; border:none; border-radius:9px;
    font-weight:700; letter-spacing:.3px; }
.stButton>button:hover { opacity:.85; color:white; }

/* Inputs */
.stTextInput>div>div>input,
.stTextArea>div>div>textarea,
.stSelectbox>div>div { background:#0d1117!important;
    color:#e2e8f0!important; border:1px solid #1e2433!important;
    border-radius:8px!important; }

/* Chat bubbles */
.ubub { background:linear-gradient(135deg,#0ea5e9,#6366f1);
    color:white; padding:10px 16px; border-radius:16px 16px 4px 16px;
    max-width:78%; margin-left:auto; font-size:14px; line-height:1.5; }
.bbub { background:#0d1117; border:1px solid #1e2433;
    color:#e2e8f0; padding:10px 16px; border-radius:16px 16px 16px 4px;
    max-width:82%; font-size:14px; line-height:1.6; }
.lbl  { font-size:11px; color:#475569; margin-bottom:3px; }
.lbl-r{ text-align:right; }

hr { border-color:#1e2433; }
</style>
""", unsafe_allow_html=True)

# ── Session state ──────────────────────────────────────────────────────────────
DEFAULTS = {
    "profile":       {},
    "profile_saved": False,
    "jobs":          [],       # found jobs
    "log_lines":     [],
    "running":       False,
    "stats":         {"applied":0, "skipped":0, "failed":0},
    "ai_chat":       [],
    "openai_key":    os.getenv("OPENAI_API_KEY", ""),
    "li_email":      os.getenv("LINKEDIN_EMAIL", ""),
    "li_pass":       os.getenv("LINKEDIN_PASSWORD", ""),
    "resume_path":   "",
    "applied_list":  [],
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

PROFILE_FILE = Path("data/profile.json")


def save_profile_disk(profile: dict):
    PROFILE_FILE.parent.mkdir(exist_ok=True)
    PROFILE_FILE.write_text(json.dumps(profile, indent=2), encoding="utf-8")


def load_profile_disk() -> dict:
    if PROFILE_FILE.exists():
        return json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
    return {}


def add_log(msg: str):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    st.session_state.log_lines.append(line)
    if len(st.session_state.log_lines) > 300:
        st.session_state.log_lines = st.session_state.log_lines[-300:]


# Load saved profile on first run
if not st.session_state.profile_saved:
    saved = load_profile_disk()
    if saved:
        st.session_state.profile = saved
        st.session_state.profile_saved = True


# ── Background bot thread ──────────────────────────────────────────────────────
def run_bot(jobs: list, profile: dict, email: str, password: str, resume_path: str):
    st.session_state.running = True
    st.session_state.stats   = {"applied": 0, "skipped": 0, "failed": 0}
    add_log("🚀 Bot starting...")

    driver = None
    try:
        driver, wait = build_driver(headless=False)
        add_log("🌐 Chrome launched.")

        if not linkedin_login(driver, wait, email, password):
            add_log("❌ Login failed — check credentials.")
            return

        add_log(f"✅ Logged in as {email}")

        for job in jobs:
            add_log(f"📋 Trying: {job['title']} @ {job['company']}")

            result = apply_to_job(
                driver, wait, job, profile,
                resume_path=resume_path if resume_path else None,
                log_callback=add_log,
            )

            st.session_state.stats[result] += 1
            job["status"] = result

            if result == "applied":
                st.session_state.applied_list.append(job)

            # Human-like delay between applications
            time.sleep(random.uniform(4, 8))

        add_log("🏁 All done!")
        add_log(f"   ✅ Applied:  {st.session_state.stats['applied']}")
        add_log(f"   ⏭️  Skipped:  {st.session_state.stats['skipped']}")
        add_log(f"   ❌ Failed:   {st.session_state.stats['failed']}")

    except Exception as e:
        add_log(f"❌ Bot crashed: {e}")
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
        st.session_state.running = False
        add_log("🔒 Browser closed.")


# ── SIDEBAR ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="brand">🎓 FresherBot</div>', unsafe_allow_html=True)
    st.markdown('<div class="tagline">LinkedIn Auto-Apply for Fresh Graduates</div>', unsafe_allow_html=True)

    # ── Credentials ──
    st.markdown('<div class="sec-head">🔐 LinkedIn Credentials</div>', unsafe_allow_html=True)
    li_email = st.text_input("LinkedIn Email", value=st.session_state.li_email,
                              placeholder="you@gmail.com", label_visibility="collapsed")
    li_pass  = st.text_input("LinkedIn Password", value=st.session_state.li_pass,
                              type="password", placeholder="Password", label_visibility="collapsed")
    if li_email: st.session_state.li_email = li_email
    if li_pass:  st.session_state.li_pass  = li_pass

    st.markdown("---")

    # ── API Key ──
    st.markdown('<div class="sec-head">🤖 OpenAI Key (for AI Advisor)</div>', unsafe_allow_html=True)
    oai_key = st.text_input("OpenAI Key", value=st.session_state.openai_key,
                             type="password", placeholder="sk-...", label_visibility="collapsed")
    if oai_key: st.session_state.openai_key = oai_key

    st.markdown("---")

    # ── Profile ──
    st.markdown('<div class="sec-head">👤 Your Profile</div>', unsafe_allow_html=True)

    p = st.session_state.profile  # shorthand

    with st.form("profile_form", clear_on_submit=False):
        name       = st.text_input("Full Name *",      value=p.get("name",""),       placeholder="e.g. Rahul Sharma")
        email_p    = st.text_input("Personal Email *", value=p.get("email",""),      placeholder="rahul@gmail.com")
        phone      = st.text_input("Phone *",          value=p.get("phone",""),      placeholder="+91 9876543210")
        degree     = st.selectbox("Degree *", ["Select...", "High School", "Diploma",
                        "B.Tech/B.E.", "BCA", "B.Sc", "BBA", "B.Com", "BA",
                        "M.Tech", "MCA", "M.Sc", "MBA", "PhD", "Other"],
                        index=max(0, ["Select...","High School","Diploma","B.Tech/B.E.","BCA","B.Sc",
                                      "BBA","B.Com","BA","M.Tech","MCA","M.Sc","MBA","PhD","Other"
                                     ].index(p.get("degree","Select...")) if p.get("degree") in
                                     ["Select...","High School","Diploma","B.Tech/B.E.","BCA","B.Sc",
                                      "BBA","B.Com","BA","M.Tech","MCA","M.Sc","MBA","PhD","Other"] else 0))
        field      = st.text_input("Field/Major *",    value=p.get("field",""),      placeholder="Computer Science")
        university = st.text_input("University *",     value=p.get("university",""), placeholder="e.g. Osmania University")
        grad_year  = st.selectbox("Graduation Year", ["Select..."]+[str(y) for y in range(2026,2015,-1)],
                        index=max(0, ["Select..."]+[str(y) for y in range(2026,2015,-1)
                                     ].index(p.get("graduation_year","Select..."))
                                 if p.get("graduation_year") in [str(y) for y in range(2026,2015,-1)] else 0))
        gpa        = st.text_input("CGPA / Percentage", value=p.get("gpa",""),       placeholder="8.5 or 85%")
        skills     = st.text_area("Skills *",          value=p.get("skills",""),
                        placeholder="Python, SQL, Java, MS Excel, Communication", height=70)
        domain     = st.selectbox("Target Domain *", ["Select...", "Software/IT",
                        "Data Science/AI", "Web Development", "Mechanical", "Civil",
                        "Electrical", "Finance", "Marketing", "HR", "Healthcare", "Sales", "Any"],
                        index=max(0,["Select...","Software/IT","Data Science/AI","Web Development",
                                     "Mechanical","Civil","Electrical","Finance","Marketing","HR",
                                     "Healthcare","Sales","Any"].index(p.get("domain","Select..."))
                                 if p.get("domain") in ["Select...","Software/IT","Data Science/AI",
                                     "Web Development","Mechanical","Civil","Electrical","Finance",
                                     "Marketing","HR","Healthcare","Sales","Any"] else 0))
        city         = st.text_input("Current City *",    value=p.get("city",""),           placeholder="Hyderabad")
        exp_salary   = st.text_input("Expected Salary (LPA)", value=p.get("expected_salary",""), placeholder="4")
        linkedin_url = st.text_input("LinkedIn Profile URL", value=p.get("linkedin_url",""),  placeholder="linkedin.com/in/yourname")
        portfolio    = st.text_input("Portfolio/GitHub URL",  value=p.get("portfolio",""),     placeholder="github.com/yourname")

        saved = st.form_submit_button("💾 Save Profile", use_container_width=True)

    if saved:
        if not name or not phone or degree == "Select..." or not field or domain == "Select...":
            st.error("Fill in: Name, Phone, Degree, Field, Domain.")
        else:
            parts = name.strip().split(" ", 1)
            profile_data = {
                "name": name, "first_name": parts[0],
                "last_name": parts[1] if len(parts) > 1 else "",
                "email": email_p, "phone": phone,
                "degree": degree, "field": field, "university": university,
                "graduation_year": grad_year, "gpa": gpa,
                "skills": skills, "domain": domain, "city": city,
                "expected_salary": exp_salary,
                "linkedin_url": linkedin_url, "portfolio": portfolio,
                "percentage": gpa,
            }
            st.session_state.profile = profile_data
            st.session_state.profile_saved = True
            save_profile_disk(profile_data)
            st.success(f"✅ Profile saved!")

    # Resume upload
    st.markdown("---")
    st.markdown('<div class="sec-head">📄 Resume (optional)</div>', unsafe_allow_html=True)
    resume_file = st.file_uploader("Upload PDF Resume", type=["pdf"], label_visibility="collapsed")
    if resume_file:
        resume_save_path = Path("data") / resume_file.name
        resume_save_path.parent.mkdir(exist_ok=True)
        resume_save_path.write_bytes(resume_file.read())
        st.session_state.resume_path = str(resume_save_path.resolve())
        st.success(f"✅ Resume saved: {resume_file.name}")


# ── MAIN AREA ──────────────────────────────────────────────────────────────────
st.markdown('<div class="brand">🎓 Fresher LinkedIn Auto-Apply Bot</div>', unsafe_allow_html=True)
st.markdown('<div class="tagline">Automatically search and apply to entry-level jobs on LinkedIn based on your education</div>', unsafe_allow_html=True)

# Stats row
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f'<div class="stat"><div class="stat-n c-blue">{len(st.session_state.jobs)}</div><div class="stat-l">Jobs Found</div></div>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<div class="stat"><div class="stat-n c-green">{st.session_state.stats["applied"]}</div><div class="stat-l">Applied</div></div>', unsafe_allow_html=True)
with c3:
    st.markdown(f'<div class="stat"><div class="stat-n c-yellow">{st.session_state.stats["skipped"]}</div><div class="stat-l">Skipped</div></div>', unsafe_allow_html=True)
with c4:
    st.markdown(f'<div class="stat"><div class="stat-n c-red">{st.session_state.stats["failed"]}</div><div class="stat-l">Failed</div></div>', unsafe_allow_html=True)

st.markdown("---")

# Two-column layout
left_col, right_col = st.columns([1.3, 1], gap="large")

# ── LEFT: Search + Apply ───────────────────────────────────────────────────────
with left_col:
    tab1, tab2 = st.tabs(["🔍 Search & Apply", "📋 Applied Jobs"])

    with tab1:
        if not st.session_state.profile_saved:
            st.warning("⚠️ Please fill in your profile in the sidebar first.")
        else:
            p = st.session_state.profile
            suggested_titles = suggest_job_titles(p)

            st.markdown("### 🔍 Job Search Settings")

            sc1, sc2 = st.columns(2)
            with sc1:
                title_choice = st.selectbox("Job Title", suggested_titles + ["Custom..."])
                if title_choice == "Custom...":
                    job_keyword = st.text_input("Custom job title", placeholder="e.g. Python Developer")
                else:
                    job_keyword = title_choice

            with sc2:
                location = st.text_input("Location", value=p.get("city", "India"),
                                          placeholder="Hyderabad, India")

            sc3, sc4 = st.columns(2)
            with sc3:
                exp_level = st.selectbox("Experience Level", ["Fresher (0 yrs)", "Entry Level (0-1 yr)", "Both"])
                exp_map   = {"Fresher (0 yrs)": "fresher", "Entry Level (0-1 yr)": "entry", "Both": "both"}
                exp_key   = exp_map[exp_level]

            with sc4:
                max_jobs = st.slider("Max jobs to find", 5, 25, 10)

            easy_only = st.checkbox("Easy Apply only ✅ (recommended)", value=True)

            search_btn = st.button("🔍 Search Jobs on LinkedIn", use_container_width=True,
                                    disabled=st.session_state.running)

            if search_btn:
                if not st.session_state.li_email or not st.session_state.li_pass:
                    st.error("❌ Enter your LinkedIn credentials in the sidebar.")
                elif not job_keyword:
                    st.error("❌ Enter a job title.")
                else:
                    with st.spinner(f"Opening LinkedIn and searching for '{job_keyword}' in '{location}'..."):
                        driver, wait = build_driver(headless=False)
                        try:
                            if linkedin_login(driver, wait, st.session_state.li_email, st.session_state.li_pass):
                                jobs = search_jobs(driver, wait, job_keyword, location,
                                                   max_jobs=max_jobs, experience=exp_key,
                                                   easy_apply=easy_only)
                                st.session_state.jobs = jobs
                                st.success(f"✅ Found {len(jobs)} jobs!")
                                add_log(f"Search complete: {len(jobs)} jobs found for '{job_keyword}' in '{location}'")
                            else:
                                st.error("❌ LinkedIn login failed.")
                        finally:
                            driver.quit()

            # Job list
            if st.session_state.jobs:
                st.markdown(f"### 📋 Found {len(st.session_state.jobs)} Jobs")
                st.markdown("*Select jobs to apply to, then click Auto-Apply:*")

                selected_jobs = []
                for i, job in enumerate(st.session_state.jobs):
                    status_icon = {"applied": "✅", "skipped": "⏭️", "failed": "❌", "pending": "⬜"}.get(job.get("status","pending"), "⬜")
                    ea_badge = '<span class="badge-ea">Easy Apply</span>' if job.get("easy_apply") else ""

                    checked = st.checkbox(
                        f"{status_icon} **{job['title']}** — {job['company']} • {job['location']} {ea_badge}",
                        value=(job.get("status","pending") == "pending"),
                        key=f"jcheck_{i}",
                        disabled=(job.get("status") in ["applied","skipped"])
                    )
                    if checked and job.get("status","pending") == "pending":
                        selected_jobs.append(job)

                st.markdown(f"*{len(selected_jobs)} jobs selected*")

                apply_btn = st.button(
                    f"🚀 Auto-Apply to {len(selected_jobs)} Jobs on LinkedIn",
                    use_container_width=True,
                    disabled=st.session_state.running or len(selected_jobs) == 0
                )

                if apply_btn and selected_jobs:
                    if not st.session_state.li_email or not st.session_state.li_pass:
                        st.error("❌ Enter LinkedIn credentials.")
                    else:
                        add_log(f"🚀 Starting auto-apply for {len(selected_jobs)} jobs...")
                        t = threading.Thread(
                            target=run_bot,
                            args=(
                                selected_jobs,
                                st.session_state.profile,
                                st.session_state.li_email,
                                st.session_state.li_pass,
                                st.session_state.resume_path,
                            ),
                            daemon=True
                        )
                        t.start()
                        st.info("🤖 Bot is running! Watch the Live Log →")
                        st.rerun()

    with tab2:
        if not st.session_state.applied_list:
            st.info("No applications submitted yet. Run the bot to start applying!")
        else:
            st.markdown(f"### ✅ {len(st.session_state.applied_list)} Jobs Applied")
            for job in st.session_state.applied_list:
                st.markdown(f"""
<div class="jcard">
  <div class="jcard-title">✅ {job['title']}</div>
  <div class="jcard-co">🏢 {job['company']}</div>
  <div class="jcard-loc">📍 {job['location']}</div>
</div>""", unsafe_allow_html=True)

            # Export as text
            if st.button("📥 Export Applied Jobs List"):
                lines = [f"{j['title']} | {j['company']} | {j['location']}" for j in st.session_state.applied_list]
                st.download_button("⬇️ Download .txt", "\n".join(lines),
                                   file_name="applied_jobs.txt", mime="text/plain")


# ── RIGHT: Live Log + AI Advisor ──────────────────────────────────────────────
with right_col:
    rtab1, rtab2 = st.tabs(["📡 Live Log", "🤖 AI Career Advisor"])

    with rtab1:
        status_txt = "🟢 Bot Running..." if st.session_state.running else "⚪ Bot Idle"
        st.markdown(f"**Status:** {status_txt}")

        log_html = "\n".join(st.session_state.log_lines[-60:]) or "Bot hasn't started yet."
        # Colour-code log lines
        log_html = log_html.replace("✅", '<span style="color:#4ade80">✅</span>')
        log_html = log_html.replace("❌", '<span style="color:#f87171">❌</span>')
        log_html = log_html.replace("⏭️", '<span style="color:#facc15">⏭️</span>')
        log_html = log_html.replace("🚀", '<span style="color:#38bdf8">🚀</span>')

        st.markdown(f'<div class="logbox"><pre>{log_html}</pre></div>', unsafe_allow_html=True)

        rc1, rc2 = st.columns(2)
        with rc1:
            if st.session_state.running and st.button("🔄 Refresh", use_container_width=True):
                st.rerun()
        with rc2:
            if st.button("🗑️ Clear Log", use_container_width=True):
                st.session_state.log_lines = []
                st.rerun()

        # Progress bar
        total = sum(st.session_state.stats.values())
        if total > 0:
            applied = st.session_state.stats["applied"]
            st.markdown(f"**Progress:** {applied}/{total} applied")
            st.progress(applied / total if total > 0 else 0)

    with rtab2:
        if not st.session_state.profile_saved:
            st.info("💡 Save your profile to unlock AI career advice.")
        else:
            st.markdown("**Ask anything about your job search:**")

            quick = st.selectbox("Quick Questions", [
                "What entry-level jobs match my profile?",
                "Write a cover letter for a software trainee role.",
                "What skills should I learn to get hired faster?",
                "How do I write a fresher resume with no experience?",
                "What salary should a fresher expect in my field?",
                "Top 10 interview questions for freshers in my domain.",
                "How do I answer 'Tell me about yourself' as a fresher?",
                "Custom question...",
            ])

            if quick == "Custom question...":
                user_q = st.text_input("Your question", placeholder="Type here...")
            else:
                user_q = quick

            ask_btn = st.button("💬 Ask AI Advisor", use_container_width=True)

            if ask_btn and user_q:
                st.session_state.ai_chat.append({"role": "user", "content": user_q})
                with st.spinner("AI thinking..."):
                    answer = get_advice(
                        st.session_state.openai_key,
                        st.session_state.profile,
                        user_q,
                        st.session_state.ai_chat,
                    )
                st.session_state.ai_chat.append({"role": "assistant", "content": answer})

            # Display chat history
            if st.session_state.ai_chat:
                for msg in st.session_state.ai_chat[-8:]:
                    if msg["role"] == "user":
                        st.markdown(f'<div class="lbl lbl-r">You</div><div class="ubub">{msg["content"]}</div>', unsafe_allow_html=True)
                    else:
                        st.markdown(f'<div class="lbl">🤖 AI Advisor</div><div class="bbub">{msg["content"]}</div>', unsafe_allow_html=True)

                if st.button("🗑️ Clear Chat", use_container_width=True):
                    st.session_state.ai_chat = []
                    st.rerun()

# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("""
<div style="text-align:center;color:#334155;font-size:12px;padding:6px 0;">
⚠️ This bot applies only to LinkedIn <b>Easy Apply</b> jobs &nbsp;|&nbsp;
Your credentials are stored locally only and never transmitted &nbsp;|&nbsp;
Use responsibly — LinkedIn may flag excessive automation
</div>
""", unsafe_allow_html=True)
