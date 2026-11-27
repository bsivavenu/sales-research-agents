"""Treg is a middleman: one API key gives us web search, page reading and people search."""
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv()  # read the settings in .env


class Treg:
    def __init__(self):
        max_usd = float(os.getenv("TREG_MAX_USD", "0.20"))
        self.budget = int(max_usd * 1_000_000)  # money is counted in millionths of a dollar
        self.cost = 0         # money spent so far
        self.calls = []       # history of our requests
        self.stopped = False  # True = we may have been charged without knowing, so stop
        self.max_emails = int(os.getenv("TREG_MAX_EMAILS", "5"))  # emails to look up per research
        self.max_calls = 4 + self.max_emails                      # 4 research requests + emails

    # ---------- The things we can ask for ----------

    def search(self, query):
        """Search the web."""
        return self.call("treg.web.search", {"q": query, "limit": 10})

    def scrape(self, url):
        """Read one web page."""
        return self.call("treg.web.extract", {"url": url})

    def company(self, domain):
        """Find information about a company."""
        return self.search(f"{domain} company about headquarters industry products")

    def people(self, domain):
        """Find people who work at a company."""
        return self.call("treg.people.search", {"company_domain": domain, "limit": 10})

    def find_email(self, full_name, domain, profile_url=""):
        """Find one person's work email and check whether it works."""
        body = {"full_name": full_name, "domain": domain}
        if "linkedin.com/in/" in profile_url:  # a LinkedIn link helps the search
            body["linkedin_url"] = profile_url

        return self.call(
            "treg.people.email.find",
            body,
            extra_headers={"X-Treg-Route-Verify": "true"},  # also check the address
            max_usd=0.03,                                   # the most for one person
        )

    # ---------- The one function that talks to treg ----------

    def call(self, tool, body, extra_headers=None, max_usd=None):
        # Step 1: check we are still allowed to spend
        money_left = self.budget - self.cost
        if self.stopped or money_left <= 0 or len(self.calls) >= self.max_calls:
            raise RuntimeError("Research call or budget limit reached")

        # Step 2: prepare the request
        api_key = os.getenv("TREG_API_KEY")
        if not api_key:
            raise RuntimeError("TREG_API_KEY is missing from .env")

        most = money_left
        if max_usd is not None:
            most = min(money_left, int(max_usd * 1_000_000))

        headers = {
            "X-Treg-Token": api_key,                             # who we are
            "X-Treg-Route-Max-Cost": f"{most / 1_000_000:.6f}",  # the most we will pay
            **(extra_headers or {}),
        }
        if tool == "treg.people.search":
            headers["X-Treg-Route-Strict-Filters"] = "1"  # only use providers that apply all our filters

        record = {"tool": tool, "status": "started"}
        self.calls.append(record)

        # Step 3: send it
        try:
            response = requests.post(
                f"https://treg.to/call/{tool}", json=body, headers=headers, timeout=75
            )
        except requests.RequestException:
            self.stopped = True
            record["status"] = "unknown charge; check the treg dashboard"
            raise RuntimeError("Could not get an answer from treg") from None

        # Step 4: write down what it cost
        charge = int(response.headers.get("X-Treg-Cost-Micro", 0))
        self.cost += charge
        record["status"] = response.status_code
        record["cost_micro"] = charge
        record["call_id"] = response.headers.get("X-Treg-Call-Id")

        # Step 5: check the answer
        if response.status_code == 202:  # treg is still working on it
            self.stopped = True
            raise RuntimeError("Treg is still working; check the dashboard before trying again")

        if not response.ok or response.headers.get("X-Treg-Upstream-Failed"):
            print(response.text[:500].replace(api_key, "[hidden]"))  # show the reason
            raise RuntimeError(f"{tool} failed (HTTP {response.status_code})")

        data = response.json()
        details = data.get("_treg", {})  # treg's notes about this request
        if details.get("incomplete"):
            raise RuntimeError("Treg returned incomplete results")

        output = data.get("output", data)
        if "verification" in details:  # the result of the email check
            output["email_check"] = details["verification"].get("verdict")

        return output


# This part runs only when you run this file directly. It makes a real, billed search.
if __name__ == "__main__":
    treg = Treg()
    print(json.dumps(treg.search("Stripe"), indent=2))
    print(f"Spent: ${treg.cost / 1_000_000:.6f}")
