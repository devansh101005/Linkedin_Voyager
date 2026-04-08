# LinkedIn Voyager Profile Normalizer

A tiny Python utility that reads messy LinkedIn Voyager-style JSON profile
payloads from `fixtures/` and writes clean, deterministic, normalized JSON to
`output/`. The script is designed to **never crash** on incomplete or malformed
input.

## Project structure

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
└── output/          # normalized output is written here
```

## Requirements

- Python 3.8+
- Standard library only (no third-party dependencies required)
- `pytest` is optional — tests also run with the built-in `unittest` runner

## Setup — using a virtual environment (recommended)

Running scripts inside a virtual environment is good practice: it isolates
dependencies from your global Python install so different projects don't step
on each other.

### Windows (PowerShell or Git Bash)

```bash
# 1. Create a virtual environment named ".venv"
python -m venv .venv

# 2. Activate it
#    Git Bash:
source .venv/Scripts/activate
#    PowerShell:
.venv\Scripts\Activate.ps1
#    cmd.exe:
.venv\Scripts\activate.bat

# 3. (optional) upgrade pip
python -m pip install --upgrade pip

# 4. (optional) install pytest if you want the nicer test runner
pip install pytest

# 5. When you're done, leave the env
deactivate
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install pytest    # optional
deactivate            # when done
```

You'll know the environment is active when your shell prompt is prefixed with
`(.venv)`.

## Run the normalizer

From the project root, with the venv active:

```bash
python normalizer.py
```

This reads every `*.json` file in `fixtures/`, normalizes it, and writes the
result to `output/<same-filename>`. A short summary is also printed to stdout,
e.g.:

```
Found 5 JSON file(s) in 'fixtures/'
  - profile_1.json: Alice Smith | VP Growth
  - profile_2.json: Raj Patel | (no current role)
  - profile_3.json: Maria Garcia | Founder
  - profile_4.json: (no name) | (no current role)
  - profile_5.json: Sam Jones | CTO

Wrote 5 normalized profile(s) to 'output/'
```

> Note: `profile_2.json` shows `(no current role)` because the current
> position's title in the input is `null` — per the contract, the first
> current position still wins, and a null title becomes an empty string.

## Run the tests

With `pytest` installed:

```bash
python -m pytest test_normalizer.py -v
```

Or using only the standard library (no install needed):

```bash
python -m unittest test_normalizer.py -v
```

The test suite covers:

- normal profiles with all fields present
- `null` summary / educations / location
- `full_name` exists but `first_name`/`last_name` don't (name splitting)
- `linkedin_url` exists but `public_identifier` doesn't (URL extraction)
- completely null payload — returns defaults, no crash
- multiple current positions — first one wins for `current_role_title`
- whitespace collapsing in every string field
- `profile_text` is lowercase and concatenates the right fields
- empty positions/educations stay `[]`
- `null` positions/educations become `[]`
- garbage / non-dict input does not crash
- malformed JSON files are tolerated end-to-end

## Output schema

Every normalized profile has exactly this shape:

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
    { "title": "string", "company_name": "string", "location": "string" }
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

## Normalization rules (summary)

1. Trim and collapse whitespace in all string fields.
2. `null` text fields become `""`.
3. `null` arrays become `[]`.
4. `linkedin_url` and `public_identifier` are reconciled — either is built
   from the other when missing.
5. `full_name` is built from `first_name + " " + last_name`, or split from
   `full_name` if those are missing.
6. `current_role_title` and top-level `company_name` come from the first
   position whose `date_range.end` is missing or `null`.
7. `positions` and `educations` are stripped of any extra metadata
   (e.g. `date_range`).
8. `profile_text` is the lowercase concatenation of headline, summary,
   location, and all position/education text fields, separated by spaces.
9. The script never crashes — bad keys, wrong types, deep nulls are all
   tolerated.
