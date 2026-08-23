import httpx
import os
import base64
import asyncio
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
if GITHUB_TOKEN:
    HEADERS["Authorization"] = f"Bearer {GITHUB_TOKEN}"

# ── Supported file extensions ─────────────────────────
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".php", ".java", ".rb", ".go", ".cs",
    ".cpp", ".c", ".h", ".swift", ".kt",
    ".rs", ".sh", ".env", ".yml", ".yaml",
    ".json", ".xml", ".sql", ".html", ".vue",
}

MAX_FILES   = 80
MAX_CONTENT = 8000  # chars per file

def parse_repo_url(url: str):
    """Extract owner and repo name from GitHub URL."""
    url = url.rstrip("/").replace("https://github.com/", "").replace("http://github.com/", "")
    parts = url.split("/")
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub URL: {url}")
    return parts[0], parts[1]

async def fetch_repo_data(repo_url: str) -> dict:
    """Fetch repo info and all scannable files."""
    owner, repo = parse_repo_url(repo_url)

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Fetch repo info
        repo_res = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}",
            headers=HEADERS,
        )
        if repo_res.status_code == 404:
            raise ValueError(f"Repository {owner}/{repo} not found or is private")
        if repo_res.status_code != 200:
            raise ValueError(f"GitHub API error: {repo_res.status_code}")

        repo_info = repo_res.json()

        # Fetch file tree
        branch = quote(repo_info.get("default_branch") or "HEAD", safe="")
        tree_res = await client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1",
            headers=HEADERS,
        )
        if tree_res.status_code != 200:
            raise ValueError(
                f"Failed to fetch repository file tree from GitHub "
                f"(HTTP {tree_res.status_code})"
            )

        tree_data = tree_res.json()
        all_items = tree_data.get("tree", [])

        # Filter to supported files only
        file_items = [
            item for item in all_items
            if item["type"] == "blob"
            and any(item["path"].endswith(ext) for ext in SUPPORTED_EXTENSIONS)
            and item.get("size", 0) < 100000  # skip huge files
        ][:MAX_FILES]

        semaphore = asyncio.Semaphore(10)

        async def fetch_file(item):
            async with semaphore:
                try:
                    content_res = await client.get(
                        f"https://api.github.com/repos/{owner}/{repo}/contents/{item['path']}",
                        headers=HEADERS,
                    )
                    if content_res.status_code == 200:
                        content_data = content_res.json()
                        raw = content_data.get("content", "")
                        if raw:
                            decoded = base64.b64decode(raw).decode("utf-8", errors="ignore")
                            return {
                                "path":    item["path"],
                                "content": decoded[:MAX_CONTENT],
                                "size":    item.get("size", 0),
                            }
                except Exception:
                    return None
            return None

        files = [
            file for file in await asyncio.gather(
                *(fetch_file(item) for item in file_items)
            )
            if file is not None
        ]

        return {
            "repo_info": {
                "name":        repo_info.get("full_name", f"{owner}/{repo}"),
                "description": repo_info.get("description", ""),
                "language":    repo_info.get("language", ""),
                "stars":       repo_info.get("stargazers_count", 0),
                "url":         repo_url,
                "owner":       owner,
                "repo":        repo,
            },
            "files": files,
        }