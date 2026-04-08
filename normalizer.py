"""
LinkedIn Voyager Profile Normalizer.

Reads messy LinkedIn Voyager-style JSON profiles from `fixtures/` and writes
clean, deterministic, normalized JSON to `output/`.

Designed to never crash on incomplete or malformed payloads.
"""

import json
import os
import re
import sys

FIXTURES_DIR = "fixtures"
OUTPUT_DIR = "output"


def clean_string(value):
    """Trim and collapse internal whitespace. None becomes ''."""
    if value is None:
        return ""
    if not isinstance(value, str):
        try:
            value = str(value)
        except Exception:
            return ""
    # Collapse any run of whitespace (incl. tabs/newlines) to a single space
    return re.sub(r"\s+", " ", value).strip()


def safe_get(obj, key, default=None):
    """Dict-like .get that tolerates non-dict inputs."""
    if isinstance(obj, dict):
        return obj.get(key, default)
    return default


def safe_list(value):
    """Return value if it's a list, else []."""
    return value if isinstance(value, list) else []


def extract_public_identifier_from_url(url):
    """Pull the slug out of a linkedin.com/in/<slug>/ URL."""
    url = clean_string(url)
    if not url:
        return ""
    match = re.search(r"linkedin\.com/in/([^/?#]+)", url, flags=re.IGNORECASE)
    if match:
        return clean_string(match.group(1))
    return ""


def build_linkedin_url(public_identifier):
    """Build a canonical linkedin URL from a public identifier."""
    pid = clean_string(public_identifier)
    if not pid:
        return ""
    return f"https://www.linkedin.com/in/{pid}/"


def split_full_name(full_name):
    """Split 'First Rest Of Name' into (first, last)."""
    name = clean_string(full_name)
    if not name:
        return "", ""
    parts = name.split(" ")
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def is_current_position(pos):
    """A position is 'current' when its date_range.end is missing or null."""
    if not isinstance(pos, dict):
        return False
    if "date_range" not in pos:
        # No date info at all — can't claim it's current
        return False
    date_range = pos.get("date_range")
    if not isinstance(date_range, dict):
        return False
    end = date_range.get("end")
    return end is None


def normalize_position(pos):
    """Return a clean {title, company_name, location} dict."""
    if not isinstance(pos, dict):
        pos = {}
    return {
        "title": clean_string(pos.get("title")),
        "company_name": clean_string(pos.get("company_name")),
        "location": clean_string(pos.get("location")),
    }


def normalize_education(edu):
    """Return a clean {school_name, degree_name, field_of_study} dict."""
    if not isinstance(edu, dict):
        edu = {}
    return {
        "school_name": clean_string(edu.get("school_name")),
        "degree_name": clean_string(edu.get("degree_name")),
        "field_of_study": clean_string(edu.get("field_of_study")),
    }


def build_profile_text(headline, summary, location_name, positions, educations):
    """Lowercase concatenation of textual fields, skipping empties."""
    parts = []
    for value in (headline, summary, location_name):
        if value:
            parts.append(value)
    for pos in positions:
        for key in ("title", "company_name", "location"):
            v = pos.get(key, "")
            if v:
                parts.append(v)
    for edu in educations:
        for key in ("school_name", "degree_name", "field_of_study"):
            v = edu.get(key, "")
            if v:
                parts.append(v)
    return " ".join(parts).lower()


def normalize_profile(raw):
    """Normalize a raw profile dict into the target schema."""
    if not isinstance(raw, dict):
        raw = {}

    # --- public_identifier <-> linkedin_url reconciliation ---
    public_identifier = clean_string(raw.get("public_identifier"))
    linkedin_url = clean_string(raw.get("linkedin_url"))

    if not public_identifier and linkedin_url:
        public_identifier = extract_public_identifier_from_url(linkedin_url)
    if not linkedin_url and public_identifier:
        linkedin_url = build_linkedin_url(public_identifier)

    # --- name reconciliation ---
    first_name = clean_string(raw.get("first_name"))
    last_name = clean_string(raw.get("last_name"))
    raw_full_name = clean_string(raw.get("full_name"))

    if not first_name and not last_name and raw_full_name:
        first_name, last_name = split_full_name(raw_full_name)

    full_name = clean_string(f"{first_name} {last_name}")

    # --- simple text fields ---
    headline = clean_string(raw.get("headline"))
    summary = clean_string(raw.get("summary"))
    location_name = clean_string(raw.get("location_name"))

    # --- positions ---
    raw_positions = safe_list(raw.get("positions"))
    current_role_title = ""
    company_name = ""
    for pos in raw_positions:
        if is_current_position(pos):
            current_role_title = clean_string(safe_get(pos, "title"))
            company_name = clean_string(safe_get(pos, "company_name"))
            break

    positions = [normalize_position(p) for p in raw_positions]

    # --- educations ---
    raw_educations = safe_list(raw.get("educations"))
    educations = [normalize_education(e) for e in raw_educations]

    # --- profile_text ---
    profile_text = build_profile_text(
        headline, summary, location_name, positions, educations
    )

    return {
        "public_identifier": public_identifier,
        "linkedin_url": linkedin_url,
        "first_name": first_name,
        "last_name": last_name,
        "full_name": full_name,
        "headline": headline,
        "current_role_title": current_role_title,
        "company_name": company_name,
        "location_name": location_name,
        "summary": summary,
        "positions": positions,
        "educations": educations,
        "profile_text": profile_text,
    }


def load_json_safely(path):
    """Load a JSON file. Return {} on any failure (never crash)."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError) as exc:
        print(f"  ! could not parse {path}: {exc}", file=sys.stderr)
        return {}


def process_folder(input_dir=FIXTURES_DIR, output_dir=OUTPUT_DIR):
    """Read every .json file in input_dir, normalize, write to output_dir."""
    if not os.path.isdir(input_dir):
        print(f"Input folder '{input_dir}' does not exist.", file=sys.stderr)
        return []

    os.makedirs(output_dir, exist_ok=True)

    results = []
    filenames = sorted(f for f in os.listdir(input_dir) if f.lower().endswith(".json"))

    print(f"Found {len(filenames)} JSON file(s) in '{input_dir}/'")
    for name in filenames:
        in_path = os.path.join(input_dir, name)
        out_path = os.path.join(output_dir, name)
        raw = load_json_safely(in_path)
        normalized = normalize_profile(raw)
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(normalized, f, indent=2, ensure_ascii=False)
                f.write("\n")
        except OSError as exc:
            print(f"  ! could not write {out_path}: {exc}", file=sys.stderr)
            continue

        results.append((name, normalized))
        display_name = normalized["full_name"] or "(no name)"
        role = normalized["current_role_title"] or "(no current role)"
        print(f"  - {name}: {display_name} | {role}")

    print(f"\nWrote {len(results)} normalized profile(s) to '{output_dir}/'")
    return results


if __name__ == "__main__":
    process_folder()
