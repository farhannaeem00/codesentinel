SEVERITY_SCORES = {
    "critical": 25,
    "high":     15,
    "medium":   8,
    "low":      3,
    "info":     1,
}

SEVERITY_ORDER = ["critical", "high", "medium", "low", "info"]

def calculate_security_score(issues: list) -> int:
    """Calculate security score 0-100 (100 = perfect, 0 = terrible)."""
    if not issues:
        return 100

    total_deduction = 0
    for issue in issues:
        sev = (issue.get("severity") or "info").lower()
        total_deduction += SEVERITY_SCORES.get(sev, 1)

    score = max(0, 100 - total_deduction)
    return score

def get_risk_level(score: int) -> str:
    if score >= 80: return "low"
    if score >= 60: return "medium"
    if score >= 40: return "high"
    return "critical"

def generate_summary(repo_name: str, score: int, risk_level: str,
                     total_issues: int, critical: int, high: int) -> str:
    if total_issues == 0:
        return (
            f"{repo_name} passed all security checks with a score of {score}/100. "
            "No vulnerabilities were detected. Keep following security best practices."
        )

    risk_desc = {
        "low":      "minor issues that pose little immediate risk",
        "medium":   "moderate vulnerabilities that should be addressed soon",
        "high":     "significant security vulnerabilities requiring prompt attention",
        "critical": "critical security vulnerabilities that need immediate attention",
    }.get(risk_level, "security issues")

    summary = (
        f"{repo_name} received a security score of {score}/100 ({risk_level.upper()} RISK). "
        f"The scan found {total_issues} issue{'s' if total_issues != 1 else ''} — {risk_desc}."
    )

    if critical > 0:
        summary += (
            f" {critical} critical issue{'s' if critical != 1 else ''} "
            "require immediate remediation before deployment."
        )
    if high > 0:
        summary += (
            f" {high} high-severity issue{'s' if high != 1 else ''} "
            "should be fixed as a priority."
        )

    return summary

def build_scan_report(repo_info: dict, analysis: list, stats: dict) -> dict:
    """Build the complete scan report from analysis results."""

    # Flatten all issues across all files
    all_issues  = []
    file_reports = []

    for file_result in analysis:
        path   = file_result.get("path", "")
        issues = file_result.get("issues", [])

        # Normalize severity
        for issue in issues:
            issue["severity"] = (issue.get("severity") or "info").lower()
            if issue["severity"] not in SEVERITY_ORDER:
                issue["severity"] = "info"

        all_issues.extend(issues)

        file_reports.append({
            "path":         path,
            "issues":       issues,
            "issue_count":  len(issues),
            "clean":        len(issues) == 0,
            "max_severity": (
                min(
                    (SEVERITY_ORDER.index(i["severity"]) for i in issues),
                    default=4
                )
            ),
        })

    # Sort files by severity (most severe first)
    file_reports.sort(key=lambda x: x["max_severity"])

    # Count by severity
    counts = {sev: 0 for sev in SEVERITY_ORDER}
    for issue in all_issues:
        sev = issue.get("severity", "info")
        counts[sev] = counts.get(sev, 0) + 1

    total_issues = len(all_issues)
    score        = calculate_security_score(all_issues)
    risk_level   = get_risk_level(score)

    # Top vulnerable files (with issues only)
    top_vulnerable = [
        {
            "path":        f["path"],
            "issue_count": f["issue_count"],
        }
        for f in file_reports
        if f["issue_count"] > 0
    ][:10]

    # Critical issues list
    critical_issues = [
        {
            "file":           f["path"],
            "severity":       i["severity"],
            "type":           i.get("type", "Unknown"),
            "description":    i.get("description", ""),
            "recommendation": i.get("recommendation", ""),
            "line":           i.get("line"),
        }
        for f in file_reports
        for i in f["issues"]
        if i.get("severity") in ["critical", "high"]
    ][:20]

    return {
        "repo_name":      repo_info.get("name", ""),
        "overall_score":  score,
        "risk_level":     risk_level,
        "summary":        generate_summary(
            repo_info.get("name", ""),
            score, risk_level, total_issues,
            counts["critical"], counts["high"]
        ),
        "total_issues":   total_issues,
        "critical_count": counts["critical"],
        "high_count":     counts["high"],
        "medium_count":   counts["medium"],
        "low_count":      counts["low"],
        "total_files":    stats["total_files"],
        "total_lines":    stats["total_lines"],
        "languages":      stats["languages"],
        "files":          file_reports,
        "top_vulnerable": top_vulnerable,
        "critical_issues": critical_issues,
    }