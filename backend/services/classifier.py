"""Rule-based triage. Predictable, free, testable, and it cannot be prompt-injected into new actions."""
import re

CATEGORIES = {
    "Application outages": r"\b(outage|is down|are down|unavailable|crash\w*|503|502|not loading for (everyone|all))\b",
    "Database issues": r"\b(database|db|sql|postgres\w*|query|deadlock|connection pool)\b",
    "Network issues": r"\b(vpn|wi-?fi|network|internet|dns|proxy|lan|firewall)\b",
    "IAM and access management": r"\b(password|log ?in|account|access|permission\w*|mfa|otp|locked|onboard\w*|offboard\w*|sso)\b",
    "Hardware issues": r"\b(laptop|monitor|keyboard|mouse|printer|battery|screen|charger|headset|docking)\b",
    "Software issues": r"\b(install\w*|software|licen[cs]e|update|upgrade|outlook|excel|teams|application|app)\b",
}

TEAMS = {
    "Application outages": "Site Reliability",
    "Database issues": "Database Administration",
    "Network issues": "Network Operations",
    "IAM and access management": "Identity and Access",
    "Hardware issues": "Desktop Support",
    "Software issues": "Application Support",
    "General IT support": "Service Desk",
}

# action name -> pattern. Anything here needs an admin to approve.
SENSITIVE = {
    "reset_password": r"\breset\b.{0,40}\bpassword\b",
    "unlock_account": r"\bunlock\b.{0,40}\baccount\b",
    "grant_access": r"\b(grant|give|provide|need|request)\b.{0,40}\b(access|permission|admin rights)\b",
    "disable_account": r"\b(disable|deactivate|delete|remove|revoke|offboard)\b.{0,40}\b(account|access|user|employee)\b",
    "restart_service": r"\b(restart|reboot|shut ?down)\b.{0,30}\b(server|service|database)\b",
}

HOW_TO = re.compile(r"^\s*(how|what|why|where|when|which|is there|explain)\b", re.I)


def categorize(text: str) -> str:
    scores = {name: len(re.findall(pattern, text, re.I)) for name, pattern in CATEGORIES.items()}
    # outage words are a much stronger signal than the others
    scores["Application outages"] *= 3
    best = max(scores, key=scores.get)
    return best if scores[best] else "General IT support"


def prioritize(text: str) -> str:
    lower = text.lower()
    if re.search(r"\b(outage|production|everyone|all users|breach|hacked|ransomware|data loss)\b", lower):
        return "Critical"
    if re.search(r"\b(urgent|asap|cannot work|can't work|blocked|deadline|whole team|locked out)\b", lower):
        return "High"
    if re.search(r"\b(how do|how can|whenever|when you can|minor|question|documentation)\b", lower):
        return "Low"
    return "Medium"


def sensitive_action(text: str) -> str | None:
    if HOW_TO.search(text):  # asking how is fine, asking us to do it is not
        return None
    return next((name for name, pattern in SENSITIVE.items() if re.search(pattern, text, re.I)), None)
