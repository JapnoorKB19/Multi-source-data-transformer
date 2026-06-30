"""Canonical skill name normalization."""
from typing import List

# Maps raw variants → canonical name
_SKILL_CANON = {
    "python": "Python",
    "py": "Python",
    "python3": "Python",
    "golang": "Go",
    "go lang": "Go",
    "go": "Go",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "node.js": "Node.js",
    "nodejs": "Node.js",
    "node": "Node.js",
    "react": "React",
    "reactjs": "React",
    "react.js": "React",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "aws": "AWS",
    "amazon web services": "AWS",
    "gcp": "GCP",
    "google cloud": "GCP",
    "google cloud platform": "GCP",
    "azure": "Azure",
    "microsoft azure": "Azure",
    "sql": "SQL",
    "postgresql": "PostgreSQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "tensorflow": "TensorFlow",
    "tf": "TensorFlow",
    "pytorch": "PyTorch",
    "torch": "PyTorch",
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "nlp": "NLP",
    "natural language processing": "NLP",
    "spark": "Apache Spark",
    "apache spark": "Apache Spark",
    "docker": "Docker",
    "rest": "REST APIs",
    "rest apis": "REST APIs",
    "rest api": "REST APIs",
    "distributed systems": "Distributed Systems",
    "microservices": "Microservices",
    "data pipelines": "Data Pipelines",
    "data pipeline": "Data Pipelines",
    "recommendation systems": "Recommendation Systems",
    "recommendation system": "Recommendation Systems",
}


def canonicalize_skill(raw: str) -> str:
    """Return canonical skill name; falls back to title-cased original."""
    if not raw:
        return raw
    key = raw.strip().lower()
    return _SKILL_CANON.get(key, raw.strip().title())


def canonicalize_skills(raw_list: List[str]) -> List[str]:
    seen = set()
    result = []
    for r in raw_list:
        canon = canonicalize_skill(r)
        if canon and canon not in seen:
            seen.add(canon)
            result.append(canon)
    return result
