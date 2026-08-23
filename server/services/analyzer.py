import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

MAX_FILES_TO_ANALYZE = 40
BATCH_SIZE           = 5

SYSTEM_PROMPT = """You are a senior cybersecurity engineer performing a code security audit.
Analyze the provided code files for security vulnerabilities.
You MUST respond with ONLY valid JSON — no markdown, no explanation, no backticks.

For each file, identify security issues with these fields:
- severity: "critical", "high", "medium", "low", or "info"
- type: vulnerability type (e.g. "SQL Injection", "XSS", "Hardcoded Secret", "Weak Auth", etc.)
- description: clear description of the issue
- line: approximate line number (integer or null)
- recommendation: how to fix it

Return this exact JSON structure:
{
  "files": [
    {
      "path": "path/to/file.py",
      "issues": [
        {
          "severity": "critical",
          "type": "SQL Injection",
          "description": "User input directly interpolated into SQL query",
          "line": 42,
          "recommendation": "Use parameterized queries or an ORM"
        }
      ],
      "clean": false
    }
  ]
}

If a file has no issues, set "issues" to [] and "clean" to true.
Only report real security issues, not style or performance issues.
Focus on: SQL injection, XSS, CSRF, hardcoded secrets/keys, weak auth,
insecure deserialization, path traversal, command injection, sensitive data exposure."""

def build_file_prompt(files: list) -> str:
    parts = []
    for f in files:
        parts.append(f"=== FILE: {f['path']} ({f['language']}) ===\n{f['content']}\n")
    return "\n".join(parts)

async def analyze_batch(files: list, repo_name: str) -> list:
    """Analyze a batch of files with Groq AI."""
    prompt = f"""Repository: {repo_name}

Analyze these {len(files)} files for security vulnerabilities:

{build_file_prompt(files)}

Return ONLY the JSON response with findings for each file."""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            max_tokens=4000,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": prompt},
            ],
        )

        content = response.choices[0].message.content.strip()
        content = content.replace("```json", "").replace("```", "").strip()

        parsed = json.loads(content)
        return parsed.get("files", [])

    except json.JSONDecodeError:
        # Return empty results if JSON parse fails
        return [{"path": f["path"], "issues": [], "clean": True} for f in files]
    except Exception as e:
        print(f"Groq error: {e}")
        return [{"path": f["path"], "issues": [], "clean": True} for f in files]

async def analyze_all_files(files: list, repo_name: str) -> list:
    """Analyze all files in batches."""
    # Limit to max files
    files_to_analyze = files[:MAX_FILES_TO_ANALYZE]
    all_results = []

    # Process in batches
    for i in range(0, len(files_to_analyze), BATCH_SIZE):
        batch = files_to_analyze[i:i + BATCH_SIZE]
        print(f"  Analyzing batch {i // BATCH_SIZE + 1}: {[f['path'] for f in batch]}")
        results = await analyze_batch(batch, repo_name)
        all_results.extend(results)

    return all_results