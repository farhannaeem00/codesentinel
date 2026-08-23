from collections import defaultdict

# ── Language detection ────────────────────────────────
EXT_TO_LANG = {
    ".py":    "Python",
    ".js":    "JavaScript",
    ".ts":    "TypeScript",
    ".jsx":   "JavaScript",
    ".tsx":   "TypeScript",
    ".php":   "PHP",
    ".java":  "Java",
    ".rb":    "Ruby",
    ".go":    "Go",
    ".cs":    "C#",
    ".cpp":   "C++",
    ".c":     "C",
    ".h":     "C/C++",
    ".swift": "Swift",
    ".kt":    "Kotlin",
    ".rs":    "Rust",
    ".sh":    "Shell",
    ".env":   "Config",
    ".yml":   "YAML",
    ".yaml":  "YAML",
    ".json":  "JSON",
    ".xml":   "XML",
    ".sql":   "SQL",
    ".html":  "HTML",
    ".vue":   "Vue",
}

# ── High priority file patterns ───────────────────────
HIGH_PRIORITY_PATTERNS = [
    ".env", "config", "auth", "login", "password",
    "secret", "token", "key", "database", "db",
    "sql", "query", "user", "admin", "payment",
    "api", "middleware", "security",
]

def get_language(path: str) -> str:
    for ext, lang in EXT_TO_LANG.items():
        if path.endswith(ext):
            return lang
    return "Unknown"

def get_priority(path: str) -> int:
    path_lower = path.lower()
    for pattern in HIGH_PRIORITY_PATTERNS:
        if pattern in path_lower:
            return 1  # high priority
    return 2  # normal priority

def count_lines(content: str) -> int:
    return len(content.splitlines())

def process_files(files: list) -> list:
    """Enrich raw file data with language, priority, and line count."""
    processed = []
    for f in files:
        processed.append({
            "path":      f["path"],
            "content":   f["content"],
            "size":      f.get("size", 0),
            "language":  get_language(f["path"]),
            "lines":     count_lines(f["content"]),
            "priority":  get_priority(f["path"]),
            "filename":  f["path"].split("/")[-1],
        })

    # Sort by priority — high priority files first
    processed.sort(key=lambda x: x["priority"])
    return processed

def get_file_stats(files: list) -> dict:
    """Build summary stats about the scanned files."""
    lang_counts = defaultdict(int)
    total_lines = 0

    for f in files:
        lang_counts[f["language"]] += 1
        total_lines += f["lines"]

    return {
        "total_files": len(files),
        "total_lines": total_lines,
        "languages":   dict(lang_counts),
    }