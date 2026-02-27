"""
Amber Student - FAQ Scraper
Scrapes FAQs from all 12 Non-Core service pages and saves to a text file.

Requirements:
    pip install requests beautifulsoup4

Usage:
    python scrape_amber_faqs.py
"""

import requests
from bs4 import BeautifulSoup
import time
import json

URLS = [
    ("Student Flight Booking",      "https://amberstudent.com/plus/service/student-flight-booking"),
    ("Food & Lifestyle",            "https://amberstudent.com/plus/service/food-and-lifestyle"),
    ("Student Guarantor",           "https://amberstudent.com/plus/service/student-guarantor"),
    ("Overseas SIM Card",           "https://amberstudent.com/plus/service/overseas-sim-card"),
    ("Airport Pickup",              "https://amberstudent.com/plus/service/airport-pickup"),
    ("Forex and Remittances",       "https://amberstudent.com/plus/service/forex-cards"),
    ("Student Bank Account",        "https://amberstudent.com/plus/service/student-bank-account"),
    ("Student Loan",                "https://amberstudent.com/plus/service/student-loan"),
    ("Courses & Internships",       "https://amberstudent.com/plus/service/courses-and-internships"),
    ("Student Wellness",            "https://amberstudent.com/plus/service/student-wellness"),
    ("Luggage Shipping",            "https://amberstudent.com/plus/service/luggage-shipping"),
    ("Student Essential Kit",       "https://amberstudent.com/plus/service/student-essentials-kit"),
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def scrape_faqs(title, url):
    """Fetch a page and extract FAQ question/answer pairs."""
    print(f"  Fetching: {title} ...")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"    ERROR: {e}")
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    faqs = []

    # ── Strategy 1: JSON-LD structured data (FAQPage schema) ──────────────────
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            # Handle both single object and list
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") == "FAQPage":
                    for entry in item.get("mainEntity", []):
                        q = entry.get("name", "").strip()
                        a_block = entry.get("acceptedAnswer", {})
                        a = BeautifulSoup(a_block.get("text", ""), "html.parser").get_text(" ", strip=True)
                        if q:
                            faqs.append({"q": q, "a": a})
        except (json.JSONDecodeError, AttributeError):
            pass

    if faqs:
        print(f"    Found {len(faqs)} FAQs via JSON-LD")
        return faqs

    # ── Strategy 2: <details>/<summary> accordion pattern ─────────────────────
    for details in soup.find_all("details"):
        summary = details.find("summary")
        if not summary:
            continue
        q = summary.get_text(" ", strip=True)
        # Answer = everything inside <details> except the <summary>
        summary.extract()
        a = details.get_text(" ", strip=True)
        if q:
            faqs.append({"q": q, "a": a})

    if faqs:
        print(f"    Found {len(faqs)} FAQs via <details>/<summary>")
        return faqs

    # ── Strategy 3: Common FAQ class/id patterns ───────────────────────────────
    faq_selectors = [
        "[class*='faq']", "[id*='faq']",
        "[class*='accordion']", "[id*='accordion']",
        "[class*='question']", "[class*='collapse']",
    ]
    faq_container = None
    for sel in faq_selectors:
        faq_container = soup.select_one(sel)
        if faq_container:
            break

    if faq_container:
        # Try to find paired question/answer elements
        questions = faq_container.find_all(
            lambda tag: tag.name in ["h2", "h3", "h4", "h5", "dt", "button", "strong"]
            and len(tag.get_text(strip=True)) > 10
        )
        for qtag in questions:
            q = qtag.get_text(" ", strip=True)
            # Grab sibling or next element as answer
            atag = qtag.find_next_sibling()
            if not atag:
                atag = qtag.parent.find_next_sibling()
            a = atag.get_text(" ", strip=True) if atag else ""
            faqs.append({"q": q, "a": a})

    if faqs:
        print(f"    Found {len(faqs)} FAQs via CSS selectors")
        return faqs

    # ── Strategy 4: Generic heading + paragraph scan ───────────────────────────
    all_headings = soup.find_all(["h2", "h3", "h4"])
    for h in all_headings:
        text = h.get_text(strip=True)
        if "?" in text or any(kw in text.lower() for kw in ["what", "how", "when", "where", "who", "why", "can i", "is there", "do i", "does"]):
            # Collect following paragraphs until next heading
            a_parts = []
            for sib in h.find_next_siblings():
                if sib.name in ["h2", "h3", "h4"]:
                    break
                t = sib.get_text(" ", strip=True)
                if t:
                    a_parts.append(t)
            faqs.append({"q": text, "a": " ".join(a_parts)})

    if faqs:
        print(f"    Found {len(faqs)} FAQs via heading scan")
        return faqs

    print(f"    WARNING: No FAQs found for {title}")
    return []


def save_text_report(all_data, filepath="amber_student_faqs.txt"):
    """Save all FAQs to a plain text file."""
    lines = []
    lines.append("=" * 70)
    lines.append("AMBER STUDENT — NON-CORE SERVICE FAQs")
    lines.append("=" * 70)
    lines.append("")

    for title, faqs in all_data:
        lines.append("=" * 70)
        lines.append(f"  {title.upper()}")
        lines.append("=" * 70)
        if not faqs:
            lines.append("  (No FAQs found for this section)")
            lines.append("")
            continue
        for i, faq in enumerate(faqs, 1):
            lines.append(f"\nQ{i}: {faq['q']}")
            lines.append(f"A:  {faq['a']}" if faq['a'] else "A:  (No answer text found)")
        lines.append("")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"\n✅ Text report saved → {filepath}")


def save_json_report(all_data, filepath="amber_student_faqs.json"):
    """Save all FAQs to a JSON file for further processing."""
    output = []
    for title, faqs in all_data:
        output.append({"service": title, "faqs": faqs})
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"✅ JSON report saved  → {filepath}")


def main():
    print("\n🚀 Amber Student FAQ Scraper Starting...\n")
    all_data = []

    for title, url in URLS:
        faqs = scrape_faqs(title, url)
        all_data.append((title, faqs))
        time.sleep(1.5)  # polite crawl delay

    print("\n📄 Saving reports...")
    save_text_report(all_data, "amber_student_faqs.txt")
    save_json_report(all_data, "amber_student_faqs.json")

    # Summary
    print("\n📊 Summary:")
    total = 0
    for title, faqs in all_data:
        count = len(faqs)
        total += count
        status = "✅" if count > 0 else "⚠️ "
        print(f"  {status}  {title}: {count} FAQs")
    print(f"\n  Total FAQs scraped: {total}")
    print("\nDone! Check amber_student_faqs.txt and amber_student_faqs.json\n")


if __name__ == "__main__":
    main()