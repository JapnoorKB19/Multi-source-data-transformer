"""Flask web UI for the Multi-Source Candidate Data Transformer."""
import json, os, tempfile, csv, logging
from pathlib import Path
from dataclasses import asdict
from flask import Flask, render_template, request, jsonify
from transformer.pipeline import run
from transformer.extractors import csv_extractor, ats_json_extractor, notes_extractor
from transformer.merger import merge as do_merge

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

SAMPLE_DIR = Path(__file__).parent / "sample_inputs"
CONFIGS_DIR = Path(__file__).parent / "configs"


@app.route("/")
def index():
    # Pre-load sample source summary so Sources tab is populated on first visit
    sample_paths = [str(SAMPLE_DIR / n) for n in
                    ["candidates.csv", "ats_export.json", "recruiter_notes.txt"]]
    source_summary = _build_source_summary(sample_paths)
    return render_template("index.html", source_summary=source_summary)


@app.route("/api/run", methods=["POST"])
def api_run():
    config_name = request.form.get("config", "default")
    github_users = [u.strip() for u in request.form.get("github", "").split(",") if u.strip()]
    offline = request.form.get("offline", "true") == "true"

    config_path = CONFIGS_DIR / f"{config_name}_config.json"
    try:
        config = json.loads(config_path.read_text())
    except Exception:
        config = {}

    saved_paths, tmp_dir = [], tempfile.mkdtemp()
    uploaded = request.files.getlist("sources")
    if uploaded and any(f.filename for f in uploaded):
        for f in uploaded:
            if f.filename:
                dest = os.path.join(tmp_dir, f.filename)
                f.save(dest)
                saved_paths.append(dest)
    else:
        for name in ["candidates.csv", "ats_export.json", "recruiter_notes.txt"]:
            saved_paths.append(str(SAMPLE_DIR / name))

    try:
        profiles = run(source_paths=saved_paths, config=config,
                       github_usernames=github_users or None, offline=offline)
        # Build source summary for the Sources tab
        source_summary = _build_source_summary(saved_paths)
        return jsonify({"ok": True, "profiles": profiles, "count": len(profiles),
                        "source_summary": source_summary, "config_used": config})
    except Exception as e:
        logging.exception("Pipeline error")
        return jsonify({"ok": False, "error": str(e)}), 500


def _build_source_summary(paths):
    summary = []
    for path in paths:
        ext = Path(path).suffix.lower()
        name = Path(path).name
        try:
            if ext == ".csv":
                rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
                valid = [r for r in rows if r.get("name","").strip() or r.get("email","").strip()]
                summary.append({"source": name, "type": "Recruiter CSV",
                    "icon": "📋", "color": "#2563eb",
                    "records": len(rows), "valid": len(valid),
                    "fields": list(rows[0].keys()) if rows else [],
                    "preview": [{k: v for k, v in r.items() if v} for r in rows[:3]]})
            elif ext == ".json":
                data = json.loads(open(path).read())
                if not isinstance(data, list): data = [data]
                valid = [r for r in data if isinstance(r, dict) and r.get("applicant_name")]
                summary.append({"source": name, "type": "ATS JSON",
                    "icon": "🗄️", "color": "#7c3aed",
                    "records": len(data), "valid": len(valid),
                    "fields": list(data[0].keys()) if data else [],
                    "remap_note": "ATS uses its own field names — remapped internally before merge",
                    "field_remap": [
                        ("applicant_name", "full_name"),
                        ("contact_email", "emails"),
                        ("contact_phone", "phones"),
                        ("employer", "experience[].company"),
                        ("job_title", "experience[].title"),
                        ("org (in work_history)", "experience[].company"),
                        ("from / to (in work_history)", "experience[].start / end"),
                        ("school (in education_history)", "education[].institution"),
                    ],
                    "preview": [_slim(r) for r in data[:3]]})
            elif ext == ".txt":
                text = open(path).read()
                blocks = text.count("---")//2
                summary.append({"source": name, "type": "Recruiter Notes",
                    "icon": "📝", "color": "#059669",
                    "records": blocks, "valid": blocks,
                    "fields": ["free-text", "regex-extracted"],
                    "preview": [{"excerpt": p.strip()[:180]+"…"}
                                for p in text.split("---\n") if p.strip()][:3]})
        except Exception as e:
            summary.append({"source": name, "type": "Unknown", "icon": "⚠️",
                            "color": "#dc2626", "records": 0, "valid": 0,
                            "fields": [], "preview": [], "error": str(e)})
    return summary


def _slim(r):
    keep = ["applicant_id","applicant_name","contact_email","contact_phone",
            "employer","job_title","city","state","skill_tags"]
    return {k: r[k] for k in keep if k in r}


if __name__ == "__main__":
    app.run(debug=True, port=5000)
