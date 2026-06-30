# Multi-Source Candidate Data Transformer

A pipeline that ingests candidate data from multiple heterogeneous sources, merges and deduplicates records into one canonical profile per candidate, tracks provenance, and produces a configurable output shape.

## Sources handled

| Group | Source | Notes |
|-------|--------|-------|
| Structured | Recruiter CSV | `name, email, phone, current_company, title, location` |
| Structured | ATS JSON blob | Non-matching field names (`org`, `role`, `from`/`to`, `school`) — remapped internally |
| Unstructured | Recruiter notes (.txt) | Free-text; regex + keyword matching; conservative extraction |
| Unstructured | GitHub profile API | Live REST API (`/users/{login}`, `/repos`); language stats → skills |

## Setup

```bash
pip install -r requirements.txt
```

Python 3.9+ required.

## Web UI (recommended for demo)

```bash
python app.py
```

Open **http://localhost:5000** in your browser. You can:
- Upload your own CSV / JSON / TXT files, or leave empty to use the built-in sample inputs
- Switch between **Default** and **Custom** output configs
- See each candidate as a card with contact info, skills, experience, provenance, and raw JSON toggle
- Toggle offline mode (off = live GitHub API calls)

## Run (CLI)

### Default schema output (all fields, provenance on)
```bash
python main.py \
  --sources sample_inputs/candidates.csv sample_inputs/ats_export.json sample_inputs/recruiter_notes.txt \
  --config configs/default_config.json \
  --output outputs/default_output.json \
  --offline
```

### Custom config output (field selection + renaming + normalization)
```bash
python main.py \
  --sources sample_inputs/candidates.csv sample_inputs/ats_export.json sample_inputs/recruiter_notes.txt \
  --config configs/custom_config.json \
  --output outputs/custom_output.json \
  --offline
```

### With live GitHub API calls
```bash
python main.py \
  --sources sample_inputs/candidates.csv sample_inputs/ats_export.json \
  --github alicejohnson,charlieb \
  --config configs/default_config.json
```

### CLI flags
| Flag | Description |
|------|-------------|
| `--sources FILE [...]` | One or more input files (CSV, JSON, TXT) |
| `--config FILE` | Projection config JSON; omit for full canonical output |
| `--output FILE` | Write JSON here; stdout if omitted |
| `--github USERS` | Comma-separated GitHub usernames to fetch live |
| `--offline` | Skip all live API calls |

## Run tests

```bash
python -m pytest tests/ -v
```

All 54 tests pass (unit: normalizers, merger; integration: pipeline end-to-end + gold profile).

## Pipeline architecture

```
Detect source type
       │
       ▼
Extract (per-source)
  ├─ csv_extractor       → RawCandidate
  ├─ ats_json_extractor  → RawCandidate  (remaps ATS field names)
  ├─ notes_extractor     → RawCandidate  (regex + keyword matching)
  └─ github_extractor    → RawCandidate  (REST API, language → skills)
       │
       ▼
Merge  (merger.py)
  ├─ Group records: email match → name fallback
  ├─ Scalars: highest-priority source wins; conflict → confidence penalty
  ├─ Lists: union + dedup (emails, phones, skills, experience, education)
  ├─ Normalize: phones → E.164, dates → YYYY-MM, location → ISO-3166
  └─ Provenance: every field tagged {field, source, method}
       │
       ▼
Project  (projector.py)
  ├─ No config → full canonical output
  └─ Config → field selection, rename (from:), per-field normalize, on_missing
       │
       ▼
Output JSON
```

## Custom config format

```json
{
  "fields": [
    { "path": "full_name",     "type": "string",   "required": true },
    { "path": "primary_email", "from": "emails[0]","type": "string", "required": true },
    { "path": "phone",         "from": "phones[0]","type": "string", "normalize": "E164" },
    { "path": "skills",        "from": "skills[].name", "type": "string[]", "normalize": "canonical" }
  ],
  "include_confidence": true,
  "include_provenance": false,
  "on_missing": "null"
}
```

Path syntax: `field`, `field.nested`, `array[0]`, `array[].subfield`

`on_missing`: `"null"` | `"omit"` | `"error"`

## Design decisions

**Source priority** (for scalar conflict resolution): `ats_json (4) > recruiter_csv (3) > github (2) > recruiter_notes (1)`. ATS data is most authoritative; free text is least.

**Conservative extraction from notes**: Only known skill keywords are extracted; no LLM/NLP. A false positive in skills silently corrupts hiring decisions — better to miss a skill than invent one.

**Email as merge key**: Email is the primary identity signal because it's globally unique and present in structured sources. Name fallback only activates when no email exists, and only exact match (normalized lowercase) to avoid false merges.

**Conflict penalty**: When two sources disagree on a scalar field, confidence is reduced by 15% rather than rejected entirely. The higher-priority value wins, but the uncertainty is surfaced in `overall_confidence`.

## Assumptions & descoped

- LinkedIn scraping is out of scope (requires auth/headless browser); URL stored in `links.linkedin` only.
- Resume PDF parsing is descoped; the notes extractor covers free-text reasonably.
- No fuzzy name matching (Levenshtein etc.) — too many false positives without a test corpus.
- GitHub API rate limit (60 req/hr unauthenticated) is acceptable for the stated scale; a token can be added trivially.
- `years_experience` from notes is extracted from explicit "N years experience" phrases only.
