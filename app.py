# app.py  —  Fresher LinkedIn Auto-Apply Bot
# Full Streamlit UI: profile → search → review → auto-apply → history

import streamlit as st
import threading
import time
import os
import json
import random
from pathlib import Path
from dotenv import load_dotenv

from core.browser        import build_driver, human_delay
from core.linkedin_login import login as linkedin_login
from core.job_search     import search_jobs
from core.easy_apply     import apply_to_job, close_modal
from core.ai_advisor     import get_advice, suggest_job_titles
from core.logger         import setup_logger, read_log_file
from core.session        import load_history, add_to_history, export_history_csv

load_dotenv()
log = setup_logger("fresherbot")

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
.stApp{background:#07090f;color:#e2e8f0}
[data-testid="stSidebar"]{background:#0d1117;border-right:1px solid #1e2433}
.brand{font-size:30px;font-weight:900;
  background:linear-gradient(135deg,#0ea5e9,#6366f1);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent}
.tagline{color:#64748b;font-size:13px;margin-bottom:18px}
.sec-head{color:#0ea5e9;font-size:11px;font-weight:700;
  text-transform:uppercase;letter-spacing:1.2px;margin-bottom:8px}
.stat{background:#0d1117;border:1px solid #1e2433;border-radius:14px;
  padding:18px 10px;text-align:center}
.stat-n{font-size:38px;font-weight:900}
.stat-l{color:#64748b;font-size:12px;margin-top:4px}
.c-blue{color:#38bdf8}.c-green{color:#4ade80}
.c-yellow{color:#facc15}.c-red{color:#f87171}
.jcard{background:#0d1117;border:1px solid #1e2433;border-radius:12px;
  padding:14px 16px;margin:8px 0;transition:border-color .2s}
.jcard:hover{border-color:#0ea5e9}
.jcard-title{font-weight:700;font-size:15px;color:#e2e8f0}
.jcard-co{color:#94a3b8;font-size:13px}
.jcard-loc{color:#64748b;font-size:12px}
.badge-ea{background:#0c2a3a;color:#38bdf8;
  padding:2px 9px;border-radius:20px;font-size:11px;font-weight:600}
.logbox{background:#0d1117;border:1px solid #1e2433;border-radius:10px;
  padding:14px;height:360px;overflow-y:auto;
  font-family:monospace;font-size:12px;color:#94a3b8;white-space:pre-wrap}
.stButton>button{background:linear-gradient(135deg,#0ea5e9,#6366f1);
  color:white;border:none;border-radius:9px;font-weight:700;letter-spacing:.3px}
.stButton>button:hover{opacity:.85;color:white}
.stop-btn>button{background:linear-gradient(135deg,#ef4444,#b91c1c)!important}
.stTextInput>div>div>input,
.stTextArea>div>div>textarea,
.stSelectbox>div>div{background:#0d1117!important;
  color:#e2e8f0!important;border:1px solid #1e2433!important;border-radius:8px!important}
.ubub{background:linear-gradient(135deg,#0ea5e9,#6366f1);color:white;
  padding:10px 16px;border-radius:16px 16px 4px 16px;
  max-width:78%;margin-left:auto;font-size:14px;line-height:1.5}
.bbub{background:#0d1117;border:1px solid #1e2433;color:#e2e8f0;
  padding:10px 16px;border-radius:16px 16px 16px 4px;
  max-width:82%;font-size:14px;line-height:1.6}
.lbl{font-size:11px;color:#475569;margin-bottom:3px}
.lbl-r{text-align:right}
hr{border-color:#1e2433}
</style>
""", unsafe_allow_html=True)

# ── Session state ──────────────────────────────────────────────────────────────
DEFAULTS = {
    "profile":        {},
    "profile_saved":  False,
    "jobs":           [],
    "log_lines":      [],
    "running":        False,
    "stop_flag":      False,
    "stats":          {"applied": 0, "skipped": 0, "failed": 0},
    "ai_chat":        [],
    "openai_key":     os.getenv("OPENAI_API_KEY", ""),
    "li_email":       os.getenv("LINKEDIN_EMAIL", ""),
    "li_pass":        os.getenv("LINKEDIN_PASSWORD", ""),
    "resume_path":    "",
    "applied_list":   [],
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

PROFILE_FILE = Path("data/profile.json")


def save_profile_disk(p: dict):
    PROFILE_FILE.parent.mkdir(exist_ok=True)
    PROFILE_FILE.write_text(json.dumps(p, indent=2), encoding="utf-8")


def load_profile_disk() -> dict:
    if PROFILE_FILE.exists():
        try:
            return json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def add_log(msg: str):
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    st.session_state.log_lines.append(line)
    log.info(msg)
    if len(st.session_state.log_lines) > 400:
        st.session_state.log_lines = st.session_state.log_lines[-400:]


# Load saved profile once on first run
if not st.session_state.profile_saved:
    saved = load_profile_disk()
    if saved:
        st.session_state.profile = saved
        st.session_state.profile_saved = True

# Load history once
if not st.session_state.applied_list:
    st.session_state.applied_list = load_history()


# ── Background bot thread ──────────────────────────────────────────────────────
def run_bot(jobs: list, profile: dict, email: str, password: str, resume_path: str):
    st.session_state.running   = True
    st.session_state.stop_flag = False
    st.session_state.stats     = {"applied": 0, "skipped": 0, "failed": 0}
    add_log("🚀 Bot starting...")

    driver = None
    try:
        driver, wait = build_driver(headless=False)
        add_log("🌐 Chrome launched.")

        if not linkedin_login(driver, wait, email, password):
            add_log("❌ Login failed — check credentials in sidebar.")
            return

        add_log(f"✅ Logged in as {email}")
        add_log(f"📋 {len(jobs)} jobs queued.")

        for idx, job in enumerate(jobs, 1):

            # Honour stop request
            if st.session_state.stop_flag:
                add_log("🛑 Stopped by user.")
                break

            add_log(f"[{idx}/{len(jobs)}] Applying: {job['title']} @ {job['company']}")

            result = apply_to_job(
                driver, wait, job, profile,
                resume_path=resume_path or None,
                log_callback=add_log,
            )

            st.session_state.stats[result] += 1
            job["status"] = result

            if result == "applied":
                add_to_history(job)
                st.session_state.applied_list.append(job)
                add_log(f"✅ Applied [{st.session_state.stats['applied']}]: {job['title']} @ {job['company']}")
            elif result == "skipped":
                add_log(f"⏭️  Skipped: {job['title']} @ {job['company']}")
            else:
                add_log(f"❌ Failed:  {job['title']} @ {job['company']}")

            # Human-like pause between applications
            pause = random.uniform(4, 9)
            add_log(f"⏳ Waiting {pause:.1f}s before next application...")
            time.sleep(pause)

        add_log("─" * 40)
        add_log("🏁 Session complete!")
        add_log(f"   ✅ Applied:  {st.session_state.stats['applied']}")
        add_log(f"   ⏭️  Skipped:  {st.session_state.stats['skipped']}")
        add_log(f"   ❌ Failed:   {st.session_state.stats['failed']}")

    except Exception as e:
        add_log(f"❌ Bot crashed: {e}")
        log.exception("Bot crash details:")
    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass
        st.session_state.running   = False
        st.session_state.stop_flag = False
        add_log("🔒 Browser closed.")


# ══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown('<div class="brand">🎓 FresherBot</div>', unsafe_allow_html=True)
    st.markdown('<div class="tagline">LinkedIn Auto-Apply for Fresh Graduates</div>', unsafe_allow_html=True)

    # ── Credentials ──────────────────────────────────────────────────────────
    st.markdown('<div class="sec-head">🔐 LinkedIn Credentials</div>', unsafe_allow_html=True)
    li_email = st.text_input("LinkedIn Email",    value=st.session_state.li_email,
                             placeholder="you@gmail.com")
    li_pass  = st.text_input("LinkedIn Password", value=st.session_state.li_pass,
                             type="password", placeholder="Your LinkedIn password")
    # Always update — even if empty, so user can clear them
    st.session_state.li_email = li_email.strip()
    st.session_state.li_pass  = li_pass.strip()

    # Show credential status
    if st.session_state.li_email and st.session_state.li_pass:
        st.success(f"✅ Credentials set for {st.session_state.li_email}")
    else:
        st.warning("⚠️ Enter your LinkedIn email and password above")

    # ── OpenAI key ────────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<div class="sec-head">🤖 OpenAI Key (AI Advisor)</div>', unsafe_allow_html=True)
    oai_key = st.text_input("OpenAI API Key", value=st.session_state.openai_key,
                            type="password", placeholder="sk-... (optional)")
    st.session_state.openai_key = oai_key.strip()

    st.markdown("---")

    # ── Profile form ──────────────────────────────────────────────────────────
    st.markdown('<div class="sec-head">👤 Your Profile</div>', unsafe_allow_html=True)
    p = st.session_state.profile

    DEGREES = ["Select...", "High School", "Diploma", "B.Tech/B.E.", "BCA", "B.Sc",
               "BBA", "B.Com", "BA", "M.Tech", "MCA", "M.Sc", "MBA", "PhD", "Other"]
    DOMAINS  = ["Select...", "Software/IT", "Data Science/AI", "Web Development",
                "Mechanical", "Civil", "Electrical", "Finance", "Marketing",
                "HR", "Healthcare", "Sales", "Any"]

    def idx(lst, val):
        return lst.index(val) if val in lst else 0

    with st.form("profile_form", clear_on_submit=False):
        name       = st.text_input("Full Name *",         value=p.get("name",""),           placeholder="Rahul Sharma")
        email_p    = st.text_input("Personal Email *",    value=p.get("email",""),          placeholder="rahul@gmail.com")
        phone      = st.text_input("Phone *",             value=p.get("phone",""),          placeholder="+91 9876543210")
        degree     = st.selectbox("Degree *",             DEGREES, index=idx(DEGREES, p.get("degree","Select...")))
        field      = st.text_input("Field / Major *",     value=p.get("field",""),          placeholder="Computer Science")
        university = st.text_input("University *",        value=p.get("university",""),     placeholder="Osmania University")
        YEARS      = ["Select..."] + [str(y) for y in range(2026, 2015, -1)]
        grad_year  = st.selectbox("Graduation Year",      YEARS, index=idx(YEARS, p.get("graduation_year","Select...")))
        gpa        = st.text_input("CGPA / Percentage",   value=p.get("gpa",""),            placeholder="8.5 or 85%")
        skills     = st.text_area("Skills *",             value=p.get("skills",""),
                                  placeholder="Python, SQL, Java, MS Excel, Communication", height=70)
        domain     = st.selectbox("Target Domain *",      DOMAINS, index=idx(DOMAINS, p.get("domain","Select...")))
        city       = st.text_input("Current City *",      value=p.get("city",""),           placeholder="Hyderabad")
        exp_salary = st.text_input("Expected Salary LPA", value=p.get("expected_salary",""),placeholder="4")
        linkedin_u = st.text_input("LinkedIn URL",        value=p.get("linkedin_url",""),   placeholder="linkedin.com/in/yourname")
        portfolio  = st.text_input("GitHub / Portfolio",  value=p.get("portfolio",""),      placeholder="github.com/yourname")

        saved = st.form_submit_button("💾 Save Profile", use_container_width=True)

    if saved:
        if not name or not phone or degree == "Select..." or not field or domain == "Select...":
            st.error("Fill in: Name, Phone, Degree, Field, Domain.")
        else:
            parts = name.strip().split(" ", 1)
            pd = {
                "name": name, "first_name": parts[0],
                "last_name": parts[1] if len(parts) > 1 else "",
                "email": email_p, "phone": phone,
                "degree": degree, "field": field,
                "university": university, "graduation_year": grad_year,
                "gpa": gpa, "percentage": gpa,
                "skills": skills, "domain": domain, "city": city,
                "expected_salary": exp_salary,
                "linkedin_url": linkedin_u, "portfolio": portfolio,
            }
            st.session_state.profile = pd
            st.session_state.profile_saved = True
            save_profile_disk(pd)
            st.success(f"✅ Profile saved for {name}!")

    # ── Resume upload ─────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<div class="sec-head">📄 Resume PDF (optional)</div>', unsafe_allow_html=True)
    resume_file = st.file_uploader("Upload", type=["pdf"], label_visibility="collapsed")
    if resume_file:
        rp = Path("data") / resume_file.name
        rp.parent.mkdir(exist_ok=True)
        rp.write_bytes(resume_file.read())
        st.session_state.resume_path = str(rp.resolve())
        st.success(f"✅ {resume_file.name}")
    if st.session_state.resume_path:
        st.caption(f"📎 {Path(st.session_state.resume_path).name}")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN AREA
# ══════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="brand">🎓 Fresher LinkedIn Auto-Apply Bot</div>', unsafe_allow_html=True)
st.markdown('<div class="tagline">Automatically find & apply to entry-level jobs on LinkedIn based on your education</div>', unsafe_allow_html=True)

# ── Stats row ──────────────────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
total_ever = len(load_history())
with c1:
    st.markdown(f'<div class="stat"><div class="stat-n c-blue">{len(st.session_state.jobs)}</div><div class="stat-l">Jobs Found</div></div>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<div class="stat"><div class="stat-n c-green">{st.session_state.stats["applied"]}</div><div class="stat-l">Applied This Run</div></div>', unsafe_allow_html=True)
with c3:
    st.markdown(f'<div class="stat"><div class="stat-n c-yellow">{st.session_state.stats["skipped"]}</div><div class="stat-l">Skipped</div></div>', unsafe_allow_html=True)
with c4:
    st.markdown(f'<div class="stat"><div class="stat-n c-green">{total_ever}</div><div class="stat-l">Total Applied Ever</div></div>', unsafe_allow_html=True)

st.markdown("---")

# ── Two-column layout ──────────────────────────────────────────────────────────
left_col, right_col = st.columns([1.3, 1], gap="large")

# ══════════════════════════════════════════════════════════════════════════════
# LEFT — Search & Apply
# ══════════════════════════════════════════════════════════════════════════════
with left_col:
    tab1, tab2 = st.tabs(["🔍 Search & Apply", "📋 All Applied Jobs"])

    # ── Search tab ────────────────────────────────────────────────────────────
    with tab1:
        if not st.session_state.profile_saved:
            st.warning("⚠️ Fill in your profile in the sidebar first.")
        else:
            p = st.session_state.profile
            suggested = suggest_job_titles(p)

            st.markdown("### 🔍 Job Search Settings")
            sc1, sc2 = st.columns(2)
            with sc1:
                choice = st.selectbox("Job Title", suggested + ["Custom..."])
                keyword = st.text_input("Custom title", placeholder="e.g. Python Developer") \
                          if choice == "Custom..." else choice
            with sc2:
                location = st.text_input("Location", value=p.get("city", "India"),
                                         placeholder="Hyderabad, India")

            sc3, sc4 = st.columns(2)
            with sc3:
                exp_level = st.selectbox("Experience Level",
                    ["Fresher (0 yrs)", "Entry Level (0-1 yr)", "Both"])
                exp_map = {"Fresher (0 yrs)": "fresher",
                           "Entry Level (0-1 yr)": "entry", "Both": "both"}
                exp_key = exp_map[exp_level]
            with sc4:
                max_jobs = st.slider("Max jobs to find", 5, 25, 10)

            easy_only = st.checkbox("Easy Apply only ✅ (recommended)", value=True)

            # Search button
            if st.button("🔍 Search Jobs on LinkedIn", use_container_width=True,
                         disabled=st.session_state.running):
                email_ok = st.session_state.li_email and "@" in st.session_state.li_email
                pass_ok  = len(st.session_state.li_pass) >= 4
                if not email_ok:
                    st.error("❌ Enter a valid LinkedIn email in the sidebar.")
                elif not pass_ok:
                    st.error("❌ Enter your LinkedIn password in the sidebar.")
                elif not keyword:
                    st.error("❌ Enter a job title.")
                else:
                    with st.spinner(f"Opening Chrome and searching '{keyword}' in '{location}'..."):
                        driver, wait = build_driver(headless=False)
                        try:
                            logged_in = linkedin_login(driver, wait,
                                              st.session_state.li_email,
                                              st.session_state.li_pass)
                            if logged_in:
                                jobs = search_jobs(driver, wait, keyword, location,
                                                   max_jobs=max_jobs,
                                                   experience=exp_key,
                                                   easy_apply=easy_only)
                                st.session_state.jobs = jobs
                                add_log(f"🔍 Search: '{keyword}' in '{location}' → {len(jobs)} jobs found")
                                st.success(f"✅ Found {len(jobs)} jobs!")
                            else:
                                st.error("❌ LinkedIn login failed. Check your email and password in the sidebar.")
                                add_log("❌ Login failed — wrong credentials or LinkedIn blocked login")
                        except Exception as e:
                            st.error(f"❌ Error: {e}")
                            add_log(f"❌ Search error: {e}")
                        finally:
                            try:
                                driver.quit()
                            except Exception:
                                pass

            # ── Job list ──────────────────────────────────────────────────────
            if st.session_state.jobs:
                st.markdown(f"### 📋 {len(st.session_state.jobs)} Jobs Found")
                st.caption("Select the jobs you want to apply to:")

                selected_jobs = []
                for i, job in enumerate(st.session_state.jobs):
                    icon = {"applied":"✅","skipped":"⏭️","failed":"❌","pending":"⬜"}.get(
                               job.get("status","pending"), "⬜")
                    ea   = "🔵 Easy Apply" if job.get("easy_apply") else ""
                    done = job.get("status") in ["applied", "skipped"]

                    chk = st.checkbox(
                        f"{icon} **{job['title']}** — {job['company']} · {job['location']} {ea}",
                        value=not done,
                        key=f"jc_{i}",
                        disabled=done or st.session_state.running,
                    )
                    if chk and not done:
                        selected_jobs.append(job)

                st.caption(f"{len(selected_jobs)} jobs selected")

                # Apply / Stop buttons
                btn_col1, btn_col2 = st.columns(2)
                with btn_col1:
                    apply_clicked = st.button(
                        f"🚀 Auto-Apply to {len(selected_jobs)} Jobs",
                        use_container_width=True,
                        disabled=st.session_state.running or len(selected_jobs) == 0,
                    )
                with btn_col2:
                    st.markdown('<div class="stop-btn">', unsafe_allow_html=True)
                    stop_clicked = st.button(
                        "🛑 Stop Bot",
                        use_container_width=True,
                        disabled=not st.session_state.running,
                    )
                    st.markdown("</div>", unsafe_allow_html=True)

                if stop_clicked:
                    st.session_state.stop_flag = True
                    st.warning("⏸️ Stop signal sent — finishing current application...")

                if apply_clicked and selected_jobs:
                    if not st.session_state.li_email or not st.session_state.li_pass:
                        st.error("❌ Enter LinkedIn credentials in the sidebar.")
                    elif "@" not in st.session_state.li_email:
                        st.error("❌ LinkedIn email looks invalid. Check the sidebar.")
                    else:
                        add_log(f"🚀 Starting auto-apply for {len(selected_jobs)} selected jobs")
                        t = threading.Thread(
                            target=run_bot,
                            args=(selected_jobs, st.session_state.profile,
                                  st.session_state.li_email,
                                  st.session_state.li_pass,
                                  st.session_state.resume_path),
                            daemon=True,
                        )
                        t.start()
                        st.info("🤖 Bot is running! Watch the Live Log →")
                        st.rerun()

    # ── Applied jobs tab ──────────────────────────────────────────────────────
    with tab2:
        history = load_history()
        if not history:
            st.info("No applications yet. Run the bot to start applying!")
        else:
            st.markdown(f"### ✅ {len(history)} Total Applications")

            # Export CSV
            csv_data = export_history_csv()
            st.download_button(
                "📥 Export as CSV",
                data=csv_data,
                file_name="applied_jobs.csv",
                mime="text/csv",
                use_container_width=True,
            )

            st.markdown("---")
            for h in reversed(history):
                status_color = "#4ade80" if h.get("status") == "applied" else "#facc15"
                st.markdown(f"""
<div class="jcard">
  <div class="jcard-title">{h.get('title','')}</div>
  <div class="jcard-co">🏢 {h.get('company','')} &nbsp;|&nbsp; 📍 {h.get('location','')}</div>
  <div class="jcard-loc" style="margin-top:4px">
    🕐 {h.get('applied_at','')} &nbsp;
    <span style="color:{status_color};font-weight:600">{h.get('status','').upper()}</span>
  </div>
</div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# RIGHT — Live Log + AI Advisor
# ══════════════════════════════════════════════════════════════════════════════
with right_col:
    rtab1, rtab2 = st.tabs(["📡 Live Log", "🤖 AI Career Advisor"])

    # ── Live log tab ──────────────────────────────────────────────────────────
    with rtab1:
        is_running = st.session_state.running
        status_txt = "🟢 Bot Running..." if is_running else "⚪ Idle"
        st.markdown(f"**Status:** {status_txt}")

        # Progress bar
        total = sum(st.session_state.stats.values())
        if total > 0:
            applied_n = st.session_state.stats["applied"]
            st.progress(applied_n / total)
            st.caption(f"Applied {applied_n} / {total} attempted")

        # Coloured log
        raw_lines = st.session_state.log_lines[-80:]
        coloured  = []
        for line in raw_lines:
            if "✅" in line:
                coloured.append(f'<span style="color:#4ade80">{line}</span>')
            elif "❌" in line:
                coloured.append(f'<span style="color:#f87171">{line}</span>')
            elif "⏭️" in line or "⏳" in line:
                coloured.append(f'<span style="color:#facc15">{line}</span>')
            elif "🚀" in line or "🌐" in line:
                coloured.append(f'<span style="color:#38bdf8">{line}</span>')
            elif "🛑" in line or "🔒" in line:
                coloured.append(f'<span style="color:#fb923c">{line}</span>')
            else:
                coloured.append(line)

        log_html = "\n".join(coloured) or "Waiting for bot to start..."
        st.markdown(
            f'<div class="logbox">{log_html}</div>',
            unsafe_allow_html=True,
        )

        rc1, rc2 = st.columns(2)
        with rc1:
            if st.button("🔄 Refresh Log", use_container_width=True):
                st.rerun()
        with rc2:
            if st.button("🗑️ Clear Log", use_container_width=True):
                st.session_state.log_lines = []
                st.rerun()

        # Download full log file
        full_log = read_log_file()
        if full_log:
            st.download_button("📥 Download Full Log", full_log,
                               file_name="apply_log.txt", mime="text/plain",
                               use_container_width=True)

    # ── AI Advisor tab ────────────────────────────────────────────────────────
    with rtab2:
        if not st.session_state.profile_saved:
            st.info("💡 Save your profile to unlock AI career advice.")
        else:
            st.markdown("**Ask anything about your fresher job search:**")

            quick = st.selectbox("Quick Questions", [
                "What entry-level jobs best match my profile?",
                "Write a professional cover letter for a software trainee role.",
                "What skills should I learn to get hired faster?",
                "How do I write a fresher resume with no experience?",
                "What salary should I expect as a fresher in my field?",
                "Top 10 interview questions for freshers in my domain + answers.",
                "How do I answer 'Tell me about yourself' as a fresher?",
                "Give me a 6-month plan to land my first job.",
                "Custom question...",
            ])

            user_q = st.text_input("Your question", placeholder="Type here...") \
                     if quick == "Custom question..." else quick

            if st.button("💬 Ask AI Advisor", use_container_width=True):
                if user_q:
                    st.session_state.ai_chat.append({"role": "user", "content": user_q})
                    with st.spinner("AI thinking..."):
                        answer = get_advice(
                            st.session_state.openai_key,
                            st.session_state.profile,
                            user_q,
                            st.session_state.ai_chat,
                        )
                    st.session_state.ai_chat.append({"role": "assistant", "content": answer})

            # Chat display
            for msg in st.session_state.ai_chat[-10:]:
                if msg["role"] == "user":
                    st.markdown(
                        f'<div class="lbl lbl-r">You</div>'
                        f'<div class="ubub">{msg["content"]}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="lbl">🤖 AI Advisor</div>'
                        f'<div class="bbub">{msg["content"]}</div>',
                        unsafe_allow_html=True,
                    )

            if st.session_state.ai_chat:
                if st.button("🗑️ Clear Chat", use_container_width=True):
                    st.session_state.ai_chat = []
                    st.rerun()


# ── Footer ─────────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("""
<div style="text-align:center;color:#334155;font-size:12px;padding:6px 0">
⚠️ Applies only to LinkedIn <b>Easy Apply</b> jobs &nbsp;|&nbsp;
Credentials stored locally only &nbsp;|&nbsp;
Use responsibly — LinkedIn may flag excessive automation
</div>
""", unsafe_allow_html=True)
