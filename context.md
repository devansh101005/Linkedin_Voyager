# LinkedIn Voyager Profile Normalizer

## Project Overview

Build a Python utility that reads messy, partially complete LinkedIn Voyager-style JSON profile payloads from a folder and outputs normalized, clean, deterministic JSON profile objects. This is a scripting task — keep it simple, readable, no overengineering.

## Constraints

- Python only (standard library is enough, small helper libs allowed if justified)
- No external APIs
- No database
- Script must **never crash** on incomplete/malformed payloads
- Keep implementation simple and readable

## Deliverables

1. **Python script** — `normalizer.py` (or similar) that reads from `fixtures/` and writes normalized output
2. **Unit tests** — `test_normalizer.py` covering edge cases
3. **README.md** — short section describing how to run the script and tests
4. Final output: a working GitHub repo

## Input

A folder (`fixtures/`) containing 3–5 mocked LinkedIn Voyager-style JSON files. These files may contain:

- Missing fields
- `null` values
- Extra/inconsistent whitespace
- Inconsistent position ordering
- Partial nested objects
- Empty arrays `[]`
- Incomplete names or URLs

## Output Schema

For each input file, produce a normalized JSON object with exactly this shape:

```json
{
  "public_identifier": "string",
  "linkedin_url": "string",
  "first_name": "string",
  "last_name": "string",
  "full_name": "string",
  "headline": "string",
  "current_role_title": "string",
  "company_name": "string",
  "location_name": "string",
  "summary": "string",
  "positions": [
    {
      "title": "string",
      "company_name": "string",
      "location": "string"
    }
  ],
  "educations": [
    {
      "school_name": "string",
      "degree_name": "string",
      "field_of_study": "string"
    }
  ],
  "profile_text": "string"
}
```

## Normalization Rules (FOLLOW EXACTLY)

1. **Whitespace**: Trim leading/trailing whitespace and collapse multiple internal spaces to single space in ALL string fields.
2. **Null text fields**: Convert `null` to empty string `""`.
3. **Null arrays**: Convert `null` arrays (positions, educations) to `[]`.
4. **`linkedin_url`**: If missing but `public_identifier` exists, build as `https://www.linkedin.com/in/<public_identifier>/`. If `linkedin_url` exists but `public_identifier` is missing, extract `public_identifier` from the URL.
5. **`full_name`**: Build from `first_name + " " + last_name` (trimmed). If `first_name`/`last_name` are missing/empty but `full_name` exists, split `full_name` sensibly (first token = first_name, rest = last_name).
6. **`current_role_title`**: Prefer the **first** position where `date_range.end` is missing or `null` (i.e., current position). If no current position exists, use empty string.
7. **`company_name`** (top-level): Comes from the same chosen current position. Empty string if none.
8. **`profile_text`**: Lowercase concatenation of: headline, summary, location_name, all position titles/companies/locations, all education school_names/degree_names/fields_of_study. Separate tokens with spaces. Only include non-empty values. No duplicates needed — just concatenate in order.
9. **Positions array**: Each position object should only have `title`, `company_name`, `location` — all normalized strings. Strip out `date_range` and any other nested metadata.
10. **Educations array**: Each education object should only have `school_name`, `degree_name`, `field_of_study` — all normalized strings.
11. **Never crash**: Wrap everything safely. Missing keys, unexpected types, deeply nested nulls — handle all of it gracefully.

## Sample Fixtures to Include

Create these 3 files in `fixtures/`:

### `fixtures/profile_1.json`

```json
{
  "public_identifier": " alice-smith ",
  "first_name": " Alice ",
  "last_name": " Smith ",
  "headline": " VP Growth  ",
  "summary": null,
  "location_name": " New York, NY ",
  "positions": [
    {
      "title": " VP Growth ",
      "company_name": " Acme ",
      "location": " New York ",
      "date_range": { "start": { "year": 2023 }, "end": null }
    },
    {
      "title": "Head of Demand Gen",
      "company_name": "OldCo",
      "location": null,
      "date_range": { "start": { "year": 2020 }, "end": { "year": 2022 } }
    }
  ],
  "educations": null
}
```

### `fixtures/profile_2.json`

```json
{
  "public_identifier": "raj-patel-123",
  "full_name": " Raj   Patel ",
  "headline": null,
  "summary": " Builds outbound systems for B2B SaaS. ",
  "location_name": null,
  "positions": [
    {
      "title": null,
      "company_name": "SignalBox",
      "location": "Remote",
      "date_range": { "start": { "year": 2024 }, "end": null }
    }
  ],
  "educations": [
    {
      "school_name": " IIT Delhi ",
      "degree_name": null,
      "field_of_study": " Computer Science "
    }
  ]
}
```

### `fixtures/profile_3.json`

```json
{
  "linkedin_url": "https://www.linkedin.com/in/maria-garcia-77/",
  "first_name": "",
  "last_name": "",
  "headline": " Founder | GTM ",
  "summary": "",
  "location_name": " Madrid ",
  "positions": [],
  "educations": []
}
```

Also create 2 additional edge-case fixtures:

### `fixtures/profile_4.json` — Completely empty/minimal payload

```json
{
  "public_identifier": null,
  "first_name": null,
  "last_name": null,
  "headline": null,
  "summary": null,
  "location_name": null,
  "positions": null,
  "educations": null
}
```

### `fixtures/profile_5.json` — Multiple current positions + extra whitespace everywhere

```json
{
  "public_identifier": "  sam-jones  ",
  "first_name": "  Sam  ",
  "last_name": "  Jones  ",
  "headline": "  CTO  &  Co-Founder  ",
  "summary": "  Building   the   future   of   dev   tools.  ",
  "location_name": "  San Francisco,   CA  ",
  "positions": [
    {
      "title": "  CTO  ",
      "company_name": "  DevToolsCo  ",
      "location": "  SF  ",
      "date_range": { "start": { "year": 2022 }, "end": null }
    },
    {
      "title": "  Advisor  ",
      "company_name": "  StartupX  ",
      "location": "  Remote  ",
      "date_range": { "start": { "year": 2023 }, "end": null }
    },
    {
      "title": "  Intern  ",
      "company_name": "  BigCorp  ",
      "location": "  NYC  ",
      "date_range": { "start": { "year": 2019 }, "end": { "year": 2020 } }
    }
  ],
  "educations": [
    {
      "school_name": "  Stanford  ",
      "degree_name": "  BS  ",
      "field_of_study": "  Computer Science  "
    }
  ]
}
```

## Expected Output for profile_1.json (Reference)

```json
{
  "public_identifier": "alice-smith",
  "linkedin_url": "https://www.linkedin.com/in/alice-smith/",
  "first_name": "Alice",
  "last_name": "Smith",
  "full_name": "Alice Smith",
  "headline": "VP Growth",
  "current_role_title": "VP Growth",
  "company_name": "Acme",
  "location_name": "New York, NY",
  "summary": "",
  "positions": [
    {
      "title": "VP Growth",
      "company_name": "Acme",
      "location": "New York"
    },
    {
      "title": "Head of Demand Gen",
      "company_name": "OldCo",
      "location": ""
    }
  ],
  "educations": [],
  "profile_text": "vp growth new york, ny vp growth acme new york head of demand gen oldco"
}
```

## Unit Test Coverage Requirements

Tests should cover at minimum:

- Normal profile with all fields present
- Profile with `null` summary, educations, location
- Profile where `full_name` exists but `first_name`/`last_name` don't (name splitting)
- Profile where `linkedin_url` exists but `public_identifier` doesn't (URL extraction)
- Completely empty/null payload (profile_4) — should return all defaults, no crash
- Multiple current positions — first one wins for `current_role_title` and `company_name`
- Whitespace collapsing in all string fields
- `profile_text` generation is lowercase and concatenates correct fields
- Empty positions/educations arrays stay as `[]`
- Null positions/educations become `[]`

## Project Structure

```
linkedin-voyager-normalizer/
├── README.md
├── normalizer.py
├── test_normalizer.py
├── fixtures/
│   ├── profile_1.json
│   ├── profile_2.json
│   ├── profile_3.json
│   ├── profile_4.json
│   └── profile_5.json
└── output/          # normalized output goes here
```

## How It Should Run

```bash
# Run normalizer
python normalizer.py

# Run tests
python -m pytest test_normalizer.py -v
# OR
python -m unittest test_normalizer.py -v
```

The script should read all JSON files from `fixtures/`, normalize each one, and write the output to `output/` (same filename). Also print a summary to stdout.

## Quality Bar

- Handles bad input safely — no crashes on any malformed payload
- Produces deterministic, clean output matching the schema exactly
- Makes sensible current-role choices (first current position wins)
- Solid tests covering edge cases listed above
- Readable code — no over-abstraction, no unnecessary classes, just clean functions