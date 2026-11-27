"""The web server: connects the web page to the research workers."""
import os
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from graph import run_research

load_dotenv()

BASE = Path(__file__).resolve().parent  # the project folder

app = FastAPI(title="SalesIntel AI")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")  # CSS and JavaScript
templates = Jinja2Templates(directory=BASE / "templates")                    # HTML pages


class ResearchRequest(BaseModel):
    """What the web page must send us."""
    company_name: str = Field(min_length=2, max_length=100)
    product: str = Field(default="", max_length=300)  # what the user sells (optional)


def is_demo():
    """Demo mode is on unless .env says DEMO_MODE=false."""
    return os.getenv("DEMO_MODE", "true").lower() == "true"


# Shows the web page
@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")


# Tells the page that the server is running, and in which mode
@app.get("/health")
def health():
    return {"status": "ok", "demo": is_demo()}


# Runs the research
@app.post("/research")
def research(request: ResearchRequest):
    demo = is_demo()

    if not demo and not (os.getenv("TREG_API_KEY") and os.getenv("OPENAI_API_KEY")):
        raise HTTPException(503, "Configure both API keys in .env")

    try:
        return run_research(request.company_name, demo, request.product)
    except ValueError as error:  # the company name was not accepted
        raise HTTPException(422, str(error)) from None


if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)
