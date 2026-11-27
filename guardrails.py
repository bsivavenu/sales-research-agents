"""Safety checks. Nothing here uses the internet or costs money."""
import re
from urllib.parse import urlsplit

# Fields whose name contains one of these words are removed
PRIVATE_WORDS = ("email", "phone", "mobile", "address", "contact", "password", "token")

# What an email address looks like
EMAIL_PATTERN = r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"


# ---------- 1. Check what the user typed ----------

def valid_company(name):
    """Give back the clean company name, or raise an error."""
    name = name.strip()  # remove spaces at both ends

    right_length = 2 <= len(name) <= 100
    allowed_characters = re.fullmatch(r"[\w .,&'()\-+]+", name)

    if not right_length or not allowed_characters:
        raise ValueError("Enter a company name (2–100 characters).")

    return name


# ---------- 2. Check a web address ----------

def safe_url(url):
    """Return True only for a normal public https web address."""
    try:
        parts = urlsplit(url)        # split the address into pieces
        host = parts.hostname or ""  # for example "stripe.com"
        port = parts.port
    except (ValueError, TypeError):  # the address is broken
        return False

    if parts.scheme != "https":          # must be secure
        return False
    if "." not in host:                  # must look like "name.com"
        return False
    if parts.username or parts.password:  # no login details in the address
        return False
    if re.fullmatch(r"[\d.]+", host):    # no number addresses like 192.168.0.1
        return False
    if host.endswith((".local", ".internal", ".localhost")):  # no private networks
        return False

    return port in (None, 443)  # only the normal https port


# ---------- 3. Clean data before the AI sees it ----------

def public_data(value):
    """Remove contact details from search results."""
    # A dictionary: drop private fields, then clean the rest
    if isinstance(value, dict):
        clean = {}
        for key, item in value.items():
            if not any(word in key.lower() for word in PRIVATE_WORDS):
                clean[key] = public_data(item)
        return clean

    # A list: keep the first 15 items and clean each one
    if isinstance(value, list):
        return [public_data(item) for item in value[:15]]

    # Text: hide email addresses and cut very long text
    if isinstance(value, str):
        return re.sub(EMAIL_PATTERN, "[redacted]", value)[:10000]

    # Numbers, True/False and None stay as they are
    return value
