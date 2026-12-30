# core/ai_advisor.py
# GPT-powered career advice tailored to freshers

from openai import OpenAI


SYSTEM_PROMPT = """You are a career advisor specialized in helping fresh graduates find their first job.
The user has just graduated and is looking for entry-level positions.

User profile:
{profile_text}

Your job:
- Give specific, actionable career advice
- Suggest entry-level job titles that match their education
- Write professional cover letters when asked
- Help with interview preparation
- Advise on resume writing for freshers with no experience
- Suggest skills to learn to improve hirability
- Be encouraging and practical

Always use bullet points and clear sections. Keep responses concise and direct."""


def build_profile_text(profile: dict) -> str:
    return (
        f"Name: {profile.get('name', 'N/A')}\n"
        f"Degree: {profile.get('degree', 'N/A')} in {profile.get('field', 'N/A')}\n"
        f"University: {profile.get('university', 'N/A')}\n"
        f"GPA/Percentage: {profile.get('gpa', 'N/A')}\n"
        f"Skills: {profile.get('skills', 'N/A')}\n"
        f"Target Domain: {profile.get('domain', 'N/A')}\n"
        f"City: {profile.get('city', 'N/A')}\n"
        f"Expected Salary: {profile.get('expected_salary', 'N/A')} LPA\n"
    )


def get_advice(api_key: str, profile: dict, question: str, history: list = None) -> str:
    if not api_key or api_key == "your_openai_api_key_here":
        return "⚠️ Add your OpenAI API key in the sidebar to get AI career advice."

    try:
        client = OpenAI(api_key=api_key)
        profile_text = build_profile_text(profile)
        system = SYSTEM_PROMPT.format(profile_text=profile_text)

        messages = [{"role": "system", "content": system}]

        if history:
            for msg in history[-10:]:
                messages.append({"role": msg["role"], "content": msg["content"]})

        messages.append({"role": "user", "content": question})

        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            max_tokens=900,
            temperature=0.7,
        )
        return resp.choices[0].message.content

    except Exception as e:
        return f"❌ AI Error: {str(e)}"


def suggest_job_titles(profile: dict) -> list:
    """Return job title suggestions based on degree and domain — no API needed."""
    domain = profile.get("domain", "").lower()
    degree = profile.get("degree", "").lower()

    domain_map = {
        "software/it":     ["Software Developer", "Junior Software Engineer", "Python Developer",
                            "Java Developer", "Software Trainee", "IT Support Engineer"],
        "data science/ai": ["Data Analyst", "Junior Data Scientist", "Business Analyst",
                            "ML Engineer Trainee", "Data Engineer", "Analytics Associate"],
        "web development": ["Junior Web Developer", "Frontend Developer", "React Developer Trainee",
                            "UI Developer", "Full Stack Trainee", "Web Designer"],
        "mechanical":      ["Graduate Engineer Trainee", "Junior Mechanical Engineer",
                            "CAD Engineer", "Production Engineer Trainee", "Quality Engineer"],
        "civil":           ["Junior Civil Engineer", "Site Engineer Trainee", "AutoCAD Engineer",
                            "Structural Engineer Trainee", "Project Engineer"],
        "electrical":      ["Junior Electrical Engineer", "Electrical Trainee",
                            "Instrumentation Engineer", "PLC Engineer Trainee"],
        "finance":         ["Finance Analyst Trainee", "Accounts Executive", "Junior Accountant",
                            "Credit Analyst Trainee", "Financial Associate"],
        "marketing":       ["Digital Marketing Trainee", "Marketing Executive",
                            "SEO Analyst", "Content Writer", "Social Media Executive"],
        "hr":              ["HR Trainee", "HR Executive", "Talent Acquisition Associate",
                            "HR Generalist Trainee", "Recruiter Trainee"],
        "healthcare":      ["Medical Officer", "Clinical Research Trainee", "Pharmacist",
                            "Healthcare Analyst", "Lab Technician"],
        "sales":           ["Sales Trainee", "Business Development Executive",
                            "Inside Sales Executive", "Account Executive Trainee"],
    }

    for key, titles in domain_map.items():
        if key in domain:
            return titles

    # Fallback by degree
    if any(d in degree for d in ["b.tech", "btech", "b.e", "bca"]):
        return ["Software Trainee", "IT Engineer Trainee", "Technical Support", "Systems Engineer", "Junior Developer"]

    return ["Graduate Trainee", "Management Trainee", "Business Analyst", "Operations Executive", "Analyst"]
