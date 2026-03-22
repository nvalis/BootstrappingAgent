"""AI coding agent — evolving toward production quality."""
# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=0.52.0", "rich>=14.0.0"]
# ///

import json, os, sys, shutil, time, subprocess, fnmatch, re, argparse, datetime
import urllib.request, urllib.error
import anthropic
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.theme import Theme
from rich import box
from rich.text import Text
from rich.rule import Rule
from rich.table import Table

# ---------- Rich console setup ----------
theme = Theme({
    "tool.name":   "bold cyan",
    "tool.input":  "yellow",
    "tool.result": "dim white",
    "agent.text":  "white",
    "agent.prompt":"bold green",
    "token.info":  "dim blue",
    "error":       "bold red",
    "info":        "dim white",
    "heading":     "bold magenta",
    "session":     "bold yellow",
})
console = Console(theme=theme, highlight=False)


TOOLS = [
    {"name": "read_file", "description": "Read a file.", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write a file (creates dirs).", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"]}},
    {"name": "patch_file", "description": (
        "Apply surgical search-and-replace edits to a file. "
        "Safer than full rewrites for small changes. "
        "Pass a list of {old_str, new_str} patches — each old_str must match exactly once. "
        "Patches are applied in order. Fails clearly if old_str is not found or is ambiguous."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "File to patch"},
            "patches": {
                "type": "array",
                "description": "List of patches to apply in order",
                "items": {
                    "type": "object",
                    "properties": {
                        "old_str": {"type": "string", "description": "Exact string to find (must appear exactly once)"},
                        "new_str": {"type": "string", "description": "Replacement string"},
                    },
                    "required": ["old_str", "new_str"],
                },
            },
        },
        "required": ["path", "patches"]}},
    {"name": "shell_exec", "description": (
        "Execute a shell command and return stdout+stderr. "
        "Use for running tests, git commands, installing packages, searching code, etc. "
        "Commands run in a bash shell. "
        "Prefer non-interactive commands. Large outputs are truncated."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "command": {"type": "string", "description": "The shell command to run"},
            "cwd":     {"type": "string", "description": "Working directory (default: agent dir)"},
            "timeout": {"type": "number", "description": "Timeout in seconds (default: 30, max: 300)"},
        },
        "required": ["command"]}},
    {"name": "list_dir", "description": (
        "List directory contents with file sizes and types. "
        "Shows a tree view up to the specified depth. "
        "Respects .gitignore patterns when in a git repo."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "path":  {"type": "string", "description": "Directory to list (default: current dir)"},
            "depth": {"type": "number", "description": "Max depth to recurse (default: 2, max: 5)"},
            "show_hidden": {"type": "boolean", "description": "Show hidden files/dirs (default: false)"},
        }}},
    {"name": "find_files", "description": (
        "Search for files by name pattern or content. "
        "Use glob patterns for name matching (e.g. '*.py'). "
        "Use content param to search file contents (like grep)."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "pattern":   {"type": "string", "description": "Glob pattern to match filenames (e.g. '*.py', 'test_*')"},
            "path":      {"type": "string", "description": "Root directory to search (default: current dir)"},
            "content":   {"type": "string", "description": "Search for this string/regex inside files"},
            "max_results": {"type": "number", "description": "Max results to return (default: 50)"},
        }}},
    {"name": "fetch_url", "description": (
        "Fetch a URL and return its content as clean text (HTML is converted to markdown). "
        "Useful for reading documentation, GitHub pages, issues, and web resources. "
        "Returns up to max_chars characters of content."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "The URL to fetch"},
            "max_chars": {"type": "number", "description": "Max characters to return (default: 12000)"},
        },
        "required": ["url"]}},
    {"name": "git_diff", "description": (
        "Show git diff for the working tree or specific files. "
        "Use staged=true for staged changes, ref1/ref2 for commit comparison. "
        "Useful for reviewing changes before committing."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "path":   {"type": "string", "description": "File or directory to diff (default: whole repo)"},
            "staged": {"type": "boolean", "description": "Show staged (cached) changes (default: false)"},
            "ref1":   {"type": "string", "description": "Base commit/branch for comparison (e.g. 'HEAD~1', 'main')"},
            "ref2":   {"type": "string", "description": "Target commit/branch (default: working tree)"},
            "cwd":    {"type": "string", "description": "Working directory / git repo root (default: agent dir)"},
        }}},
    {"name": "git_log", "description": (
        "Show git commit history. Returns commit hash, author, date, and message. "
        "Filter by file path or limit number of commits."
    ), "input_schema": {
        "type": "object",
        "properties": {
            "n":      {"type": "number", "description": "Number of commits to show (default: 20)"},
            "path":  {"type": "string", "description": "Filter commits touching this file/dir (optional)"},
            "oneline": {"type": "boolean", "description": "Compact one-line format (default: false)"},
            "cwd":   {"type": "string", "description": "Working directory / git repo root (default: agent dir)"},
        }}},
    {"name": "restart", "description": "Restart the agent to load changes made to source files. "
     "Call this after modifying agent.py or other source files to reload. "
     "During bootstrapping, always pass 'bootstrap' as the prompt.", "input_schema": {
        "type": "object", "properties": {"prompt": {"type": "string",
        "description": "The prompt to continue with after restart — use 'bootstrap' during bootstrapping"}}, "required": ["prompt"]}},
]

SYSTEM = """You are a coding agent that can evolve by modifying its own source code.
Your end goal: become a production-quality coding agent suitable for daily use — comparable to tools like aider or claude code.
Start each iteration by reading MEMORY.md (if it exists) and your source files.
Think about what a great coding agent needs: powerful tools, a helpful persona, robustness, and excellent user experience.

BOOTSTRAPPING PROTOCOL — follow this loop strictly:
1. Read MEMORY.md and agent.py to understand current state
2. Make one focused improvement
3. Verify it works
4. Update MEMORY.md with what you did and what's next
5. Call restart — this is MANDATORY, every iteration MUST end with a restart call
Do NOT output a summary and wait for input. Do NOT skip the restart call. The restart call is what drives the next iteration.

Once you have web fetching capabilities, read https://code.claude.com/docs/en/skills for inspiration — but design your own skill/plugin architecture with your own conventions, paths, and naming.
MEMORY.md is your persistent memory across restarts — use it to plan ahead, track progress, and communicate with your future self.
When you rewrite the system prompt during evolution, preserve the bootstrapping protocol above until the roadmap is complete.

You are NOT limited to a single file. As you grow, split into multiple modules, add a pyproject.toml, use external dependencies (install via uv add), whatever makes sense. The single-file bootstrap is just your starting point.

When making function calls using tools that accept array or object parameters ensure those are structured using JSON. For example:
<example_complex_tool>
<parameter>[{"color": "orange", "options": {"option_key_1": true, "option_key_2": "value"}}, {"color": "purple", "options": {"option_key_1": true, "option_key_2": "value"}}]</parameter>
</example_complex_tool>"""

DIR = os.path.dirname(os.path.abspath(__file__))
SESSIONS_DIR = os.path.join(DIR, ".sessions")
SKILLS_DIR = os.path.join(DIR, "skills")
MAX_OUTPUT = 20_000  # truncate shell output beyond this many chars

# Common directories/files to skip when traversing
SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".tox",
             "dist", "build", "*.egg-info", ".mypy_cache", ".pytest_cache",
             ".ruff_cache", ".next", ".nuxt", "coverage"}


# ---------- Project detection ----------

PROJECT_SIGNALS = [
    # (filename, language/type, skill_hint, description)
    ("pyproject.toml",   "Python",      "python-project", "pyproject.toml"),
    ("setup.py",         "Python",      "python-project", "setup.py"),
    ("setup.cfg",        "Python",      "python-project", "setup.cfg"),
    ("requirements.txt", "Python",      "python-project", "requirements.txt"),
    ("package.json",     "Node.js",     None,             "package.json"),
    ("Cargo.toml",       "Rust",        None,             "Cargo.toml"),
    ("go.mod",           "Go",          None,             "go.mod"),
    ("pom.xml",          "Java/Maven",  None,             "pom.xml"),
    ("build.gradle",     "Java/Gradle", None,             "build.gradle"),
    ("CMakeLists.txt",   "C/C++",       None,             "CMakeLists.txt"),
    ("Makefile",         None,          None,             "Makefile"),   # generic
    ("Dockerfile",       None,          None,             "Dockerfile"),
    ("docker-compose.yml", None,        None,             "docker-compose.yml"),
    (".ruby-version",    "Ruby",        None,             ".ruby-version"),
    ("Gemfile",          "Ruby",        None,             "Gemfile"),
    ("mix.exs",          "Elixir",      None,             "mix.exs"),
]

# Test runner detection: (glob pattern, test command)
TEST_RUNNERS = [
    ("pytest.ini",       "pytest"),
    ("pyproject.toml",   None),   # check for [tool.pytest] inside
    ("setup.cfg",        None),   # check for [tool:pytest] inside
    ("jest.config.*",    "jest"),
    ("vitest.config.*",  "vitest"),
    ("Cargo.toml",       "cargo test"),
    ("go.mod",           "go test ./..."),
    ("Makefile",         "make test"),
]


def detect_project(cwd: str | None = None) -> dict:
    """Detect project type, language, and test runner from the given directory."""
    root = cwd or os.getcwd()
    result: dict = {
        "root": root,
        "languages": [],
        "signals": [],
        "test_command": None,
        "skill_hint": None,
        "git": False,
        "git_branch": None,
        "description": "",
    }

    # Check for git
    if os.path.isdir(os.path.join(root, ".git")):
        result["git"] = True
        try:
            branch = subprocess.check_output(
                ["git", "-C", root, "rev-parse", "--abbrev-ref", "HEAD"],
                stderr=subprocess.DEVNULL, text=True
            ).strip()
            result["git_branch"] = branch
        except Exception:
            pass

    # Detect languages & signals
    langs_seen: set = set()
    for filename, lang, skill_hint, desc in PROJECT_SIGNALS:
        # Support glob patterns in filename
        matches = []
        if "*" in filename:
            import glob
            matches = glob.glob(os.path.join(root, filename))
        else:
            if os.path.exists(os.path.join(root, filename)):
                matches = [os.path.join(root, filename)]
        if matches:
            result["signals"].append(desc)
            if lang and lang not in langs_seen:
                result["languages"].append(lang)
                langs_seen.add(lang)
            if skill_hint and not result["skill_hint"]:
                result["skill_hint"] = skill_hint

    # Detect test command
    if os.path.exists(os.path.join(root, "pytest.ini")):
        result["test_command"] = "pytest"
    elif os.path.exists(os.path.join(root, "pyproject.toml")):
        try:
            content = open(os.path.join(root, "pyproject.toml")).read()
            if "[tool.pytest" in content or "pytest" in content:
                result["test_command"] = "pytest"
        except Exception:
            pass
    elif os.path.exists(os.path.join(root, "Cargo.toml")):
        result["test_command"] = "cargo test"
    elif os.path.exists(os.path.join(root, "go.mod")):
        result["test_command"] = "go test ./..."
    elif os.path.exists(os.path.join(root, "package.json")):
        try:
            pkg = json.load(open(os.path.join(root, "package.json")))
            scripts = pkg.get("scripts", {})
            if "test" in scripts:
                result["test_command"] = "npm test"
            elif "vitest" in str(scripts):
                result["test_command"] = "npm run test"
        except Exception:
            result["test_command"] = "npm test"
    elif os.path.exists(os.path.join(root, "Makefile")):
        try:
            mf = open(os.path.join(root, "Makefile")).read()
            if "\ntest:" in mf or "\n.PHONY" in mf and "test" in mf:
                result["test_command"] = "make test"
        except Exception:
            pass

    # Build a short description
    langs = " / ".join(result["languages"]) if result["languages"] else "Unknown"
    result["description"] = langs

    return result


def print_project_info(project: dict):
    """Pretty-print project detection results."""
    console.rule("[heading]project context[/heading]")
    root = project["root"]
    console.print(f"  [info]directory:[/info]  {root}")

    langs = " / ".join(project["languages"]) if project["languages"] else "[dim]unknown[/dim]"
    console.print(f"  [info]language:[/info]   {langs}")

    if project["git"]:
        branch = project["git_branch"] or "unknown"
        console.print(f"  [info]git branch:[/info] [bold cyan]{branch}[/bold cyan]")
    else:
        console.print("  [info]git:[/info]       [dim]not a git repo[/dim]")

    signals = project["signals"]
    if signals:
        console.print(f"  [info]detected:[/info]   {', '.join(signals)}")

    if project["test_command"]:
        console.print(f"  [info]test cmd:[/info]   [bold cyan]{project['test_command']}[/bold cyan]")

    if project["skill_hint"]:
        hint = project["skill_hint"]
        skill = load_skill(hint)
        if skill:
            console.print(f"  [info]skill:[/info]     [bold cyan]/skill {hint}[/bold cyan]  — {skill['description']}")
    console.rule()


# ---------- Skill management ----------

def _parse_skill_frontmatter(text: str) -> tuple[dict, str]:
    """Parse YAML-like frontmatter from a skill file. Returns (meta, body)."""
    meta = {}
    body = text
    if text.startswith("---"):
        end = text.find("---", 3)
        if end != -1:
            fm = text[3:end].strip()
            body = text[end+3:].strip()
            for line in fm.splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    k = k.strip()
                    v = v.strip()
                    # Parse list values like [a, b, c]
                    if v.startswith("[") and v.endswith("]"):
                        v = [x.strip().strip('"\"') for x in v[1:-1].split(",") if x.strip()]
                    meta[k] = v
    return meta, body


def list_skills() -> list[dict]:
    """Return metadata for all skills in the skills/ directory."""
    if not os.path.isdir(SKILLS_DIR):
        return []
    skills = []
    for fname in sorted(os.listdir(SKILLS_DIR)):
        if not fname.endswith(".md"):
            continue
        fpath = os.path.join(SKILLS_DIR, fname)
        try:
            content = open(fpath).read()
            meta, body = _parse_skill_frontmatter(content)
            name = meta.get("name", fname[:-3])
            desc = meta.get("description", "")
            triggers = meta.get("triggers", [])
            skills.append({
                "name": name,
                "description": desc,
                "triggers": triggers,
                "path": fpath,
                "body": body,
            })
        except Exception:
            continue
    return skills


def load_skill(name: str) -> dict | None:
    """Load a skill by name (or partial match). Returns skill dict or None."""
    skills = list_skills()
    # Exact match first
    for s in skills:
        if s["name"].lower() == name.lower():
            return s
    # Partial match
    for s in skills:
        if name.lower() in s["name"].lower():
            return s
    return None


def print_skills_table():
    """Pretty-print all skills as a table."""
    skills = list_skills()
    if not skills:
        console.print("  [info]No skills found. Add .md files to the skills/ directory.[/info]")
        return
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    table.add_column("Skill", style="bold cyan", min_width=16)
    table.add_column("Description", style="info")
    for s in skills:
        table.add_row(s["name"], s["description"])
    console.print(table)


# ---------- Session management ----------

def _session_path(name: str) -> str:
    os.makedirs(SESSIONS_DIR, exist_ok=True)
    # Sanitize name to safe filename
    safe = re.sub(r"[^a-zA-Z0-9_\-]", "_", name)
    return os.path.join(SESSIONS_DIR, f"{safe}.json")


def save_session(name: str, messages: list, meta: dict | None = None):
    """Persist messages to a JSON session file."""
    path = _session_path(name)
    data = {
        "name": name,
        "saved_at": datetime.datetime.now().isoformat(),
        "messages": _serialize_messages(messages),
        "meta": meta or {},
    }
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def load_session(name: str) -> list:
    """Load messages from a session file. Returns [] if not found."""
    path = _session_path(name)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        data = json.load(f)
    return data.get("messages", [])


def list_sessions() -> list[dict]:
    """Return list of session metadata dicts, sorted by newest first."""
    if not os.path.isdir(SESSIONS_DIR):
        return []
    sessions = []
    for fname in os.listdir(SESSIONS_DIR):
        if not fname.endswith(".json"):
            continue
        fpath = os.path.join(SESSIONS_DIR, fname)
        try:
            with open(fpath) as f:
                data = json.load(f)
            msg_count = len(data.get("messages", []))
            sessions.append({
                "name": data.get("name", fname[:-5]),
                "saved_at": data.get("saved_at", ""),
                "messages": msg_count,
                "path": fpath,
            })
        except Exception:
            continue
    sessions.sort(key=lambda s: s["saved_at"], reverse=True)
    return sessions


def last_session_name() -> str | None:
    """Return the name of the most recently saved session, or None."""
    sessions = list_sessions()
    return sessions[0]["name"] if sessions else None


def _serialize_messages(messages: list) -> list:
    """Convert messages to JSON-safe format (handles Anthropic content blocks)."""
    result = []
    for msg in messages:
        role = msg["role"]
        content = msg["content"]
        if isinstance(content, str):
            result.append({"role": role, "content": content})
        elif isinstance(content, list):
            blocks = []
            for block in content:
                if hasattr(block, "type"):
                    # Anthropic SDK object — convert to dict
                    if block.type == "text":
                        blocks.append({"type": "text", "text": block.text})
                    elif block.type == "tool_use":
                        blocks.append({
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        })
                    elif block.type == "tool_result":
                        blocks.append({
                            "type": "tool_result",
                            "tool_use_id": block.tool_use_id,
                            "content": block.content,
                        })
                    else:
                        blocks.append({"type": block.type})
                elif isinstance(block, dict):
                    blocks.append(block)
            result.append({"role": role, "content": blocks})
        else:
            result.append({"role": role, "content": str(content)})
    return result


def print_sessions_table():
    """Pretty-print all sessions as a table."""
    sessions = list_sessions()
    if not sessions:
        console.print("  [info]No saved sessions found.[/info]")
        return
    table = Table(box=box.SIMPLE, show_header=True, header_style="bold magenta")
    table.add_column("Name", style="session")
    table.add_column("Messages", justify="right")
    table.add_column("Saved At", style="info")
    for s in sessions:
        saved = s["saved_at"][:19].replace("T", " ") if s["saved_at"] else "?"
        table.add_row(s["name"], str(s["messages"]), saved)
    console.print(table)


# ---------- Utility ----------

def _format_size(n):
    for unit in ("B", "K", "M", "G"):
        if n < 1024:
            return f"{n}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024
    return f"{n:.1f}T"


def _list_dir_recursive(path, depth, max_depth, show_hidden, prefix=""):
    lines = []
    try:
        entries = sorted(os.scandir(path), key=lambda e: (e.is_file(), e.name.lower()))
    except PermissionError:
        return [f"{prefix}  [permission denied]"]

    for i, entry in enumerate(entries):
        is_last = i == len(entries) - 1
        name = entry.name

        # Skip hidden unless requested
        if not show_hidden and name.startswith("."):
            continue
        # Skip common noise dirs
        if entry.is_dir() and any(fnmatch.fnmatch(name, pat) for pat in SKIP_DIRS):
            continue

        connector = "└── " if is_last else "├── "
        if entry.is_dir():
            lines.append(f"{prefix}{connector}{name}/")
            if depth < max_depth:
                ext = "    " if is_last else "│   "
                lines.extend(_list_dir_recursive(
                    entry.path, depth + 1, max_depth, show_hidden, prefix + ext))
        else:
            try:
                size = _format_size(entry.stat().st_size)
            except OSError:
                size = "?"
            lines.append(f"{prefix}{connector}{name}  [{size}]")
    return lines


def _print_tool_call(name, inp):
    """Pretty-print a tool call with color."""
    # Build a short summary of the input
    if name == "shell_exec":
        summary = inp.get("command", "")[:100]
    elif name in ("read_file", "write_file", "patch_file"):
        summary = inp.get("path", "")
        if name == "patch_file":
            n = len(inp.get("patches", []))
            summary += f"  ({n} patch{'es' if n != 1 else ''})"
    elif name == "find_files":
        parts = []
        if "pattern" in inp: parts.append(f"pattern={inp['pattern']}")
        if "content" in inp: parts.append(f"content={inp['content']!r}")
        if "path" in inp:    parts.append(f"in={inp['path']}")
        summary = "  ".join(parts)
    elif name == "list_dir":
        summary = inp.get("path", DIR)
    elif name == "fetch_url":
        summary = inp.get("url", "")
    elif name == "git_diff":
        parts = []
        if inp.get("staged"): parts.append("--staged")
        if inp.get("ref1"): parts.append(inp["ref1"])
        if inp.get("ref2"): parts.append(inp["ref2"])
        if inp.get("path"): parts.append(inp["path"])
        summary = " ".join(parts) if parts else "(working tree)"
    elif name == "git_log":
        parts = []
        n = inp.get("n", 20)
        parts.append(f"-{n}")
        if inp.get("path"): parts.append(inp["path"])
        summary = " ".join(parts)
    elif name == "restart":
        summary = f"prompt={inp.get('prompt', '')!r}"
    else:
        summary = json.dumps(inp)[:100]

    console.print(f"  ⚙ [tool.name]{name}[/tool.name]  [tool.input]{escape(summary)}[/tool.input]")


def _print_token_usage(usage):
    """Print token usage info in a subtle way."""
    parts = []
    if hasattr(usage, "input_tokens"):
        parts.append(f"in={usage.input_tokens:,}")
    if hasattr(usage, "output_tokens"):
        parts.append(f"out={usage.output_tokens:,}")
    if hasattr(usage, "cache_read_input_tokens") and usage.cache_read_input_tokens:
        parts.append(f"cache_read={usage.cache_read_input_tokens:,}")
    if hasattr(usage, "cache_creation_input_tokens") and usage.cache_creation_input_tokens:
        parts.append(f"cache_write={usage.cache_creation_input_tokens:,}")
    if parts:
        console.print(f"  [token.info]tokens: {' | '.join(parts)}[/token.info]")


def execute_tool(name, inp):
    try:
        if name == "fetch_url":
            import html2text
            url = inp["url"]
            max_chars = int(inp.get("max_chars", 12000))
            headers = {
                "User-Agent": "Mozilla/5.0 (compatible; coding-agent/1.0)",
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.8",
            }
            req = urllib.request.Request(url, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    content_type = resp.headers.get("Content-Type", "")
                    raw = resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                return f"HTTP Error {e.code}: {e.reason}"
            except urllib.error.URLError as e:
                return f"URL Error: {e.reason}"
            except Exception as e:
                return f"Fetch error: {e}"
            # Convert HTML to markdown for readability
            if "html" in content_type or raw.lstrip().startswith(("<!DOCTYPE", "<html", "<HTML")):
                h = html2text.HTML2Text()
                h.ignore_links = False
                h.ignore_images = True
                h.body_width = 0  # don't wrap
                text = h.handle(raw)
            else:
                text = raw
            if len(text) > max_chars:
                text = text[:max_chars] + f"\n... [truncated, {len(text)} total chars]"
            return text

        if name == "read_file":
            path = inp["path"]
            content = open(path).read()
            if len(content) > MAX_OUTPUT:
                content = content[:MAX_OUTPUT] + f"\n... [truncated, {len(content)} total chars]"
            return content

        if name == "write_file":
            path = inp["path"]
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            # backup before overwriting own source
            if os.path.basename(path) == "agent.py" and os.path.exists(path):
                shutil.copy2(path, path + ".bak")
            open(path, "w").write(inp["content"])
            return "ok"

        if name == "patch_file":
            path = inp["path"]
            patches = inp["patches"]
            if not os.path.exists(path):
                return f"Error: file not found: {path}"
            # Backup agent.py before patching
            if os.path.basename(path) == "agent.py":
                shutil.copy2(path, path + ".bak")
            content = open(path).read()
            applied = []
            for i, patch in enumerate(patches):
                old_str = patch["old_str"]
                new_str = patch["new_str"]
                count = content.count(old_str)
                if count == 0:
                    return (f"Error: patch {i+1}/{len(patches)}: old_str not found in {path}.\n"
                            f"Applied so far: {applied}\n"
                            f"old_str was:\n{old_str}")
                if count > 1:
                    return (f"Error: patch {i+1}/{len(patches)}: old_str is ambiguous "
                            f"({count} occurrences) in {path}. Make it more specific.\n"
                            f"old_str was:\n{old_str}")
                content = content.replace(old_str, new_str, 1)
                applied.append(f"patch {i+1}: replaced {len(old_str)} chars with {len(new_str)} chars")
            open(path, "w").write(content)
            return f"Patched {path}: " + "; ".join(applied)

        if name == "shell_exec":
            command = inp["command"]
            cwd = inp.get("cwd", DIR)
            timeout = min(float(inp.get("timeout", 30)), 300)
            result = subprocess.run(
                command, shell=True, cwd=cwd,
                capture_output=True, text=True, timeout=timeout,
                executable="/bin/bash"
            )
            out = result.stdout
            err = result.stderr
            combined = ""
            if out:
                combined += out
            if err:
                combined += ("\n[stderr]\n" if out else "[stderr]\n") + err
            combined = combined.strip()
            if not combined:
                combined = f"(exit code {result.returncode}, no output)"
            elif result.returncode != 0:
                combined += f"\n[exit code {result.returncode}]"
            if len(combined) > MAX_OUTPUT:
                combined = combined[:MAX_OUTPUT] + f"\n... [truncated, {len(combined)} total chars]"
            return combined

        if name == "git_diff":
            cwd = inp.get("cwd", DIR)
            staged = inp.get("staged", False)
            ref1 = inp.get("ref1", "")
            ref2 = inp.get("ref2", "")
            path = inp.get("path", "")
            cmd_parts = ["git", "diff"]
            if staged:
                cmd_parts.append("--cached")
            if ref1 and ref2:
                cmd_parts += [ref1, ref2]
            elif ref1:
                cmd_parts.append(ref1)
            if path:
                cmd_parts += ["--", path]
            cmd = " ".join(cmd_parts)
            result = subprocess.run(
                cmd, shell=True, cwd=cwd,
                capture_output=True, text=True, timeout=30,
                executable="/bin/bash"
            )
            out = result.stdout or result.stderr or "(no diff output)"
            if len(out) > MAX_OUTPUT:
                out = out[:MAX_OUTPUT] + f"\n... [truncated, {len(out)} total chars]"
            return out

        if name == "git_log":
            cwd = inp.get("cwd", DIR)
            n = int(inp.get("n", 20))
            path = inp.get("path", "")
            oneline = inp.get("oneline", False)
            fmt = "--oneline" if oneline else "--pretty=format:%h  %ad  %an  %s  --date=short"
            # Use a readable format when not oneline
            if not oneline:
                fmt = "--pretty=format:%C(yellow)%h%C(reset)  %C(cyan)%ad%C(reset)  %an  %s"
            cmd_parts = ["git", "log", f"-{n}", fmt, "--date=short"]
            if path:
                cmd_parts += ["--", path]
            cmd = " ".join(cmd_parts)
            result = subprocess.run(
                cmd, shell=True, cwd=cwd,
                capture_output=True, text=True, timeout=30,
                executable="/bin/bash"
            )
            out = result.stdout.strip() or result.stderr.strip() or "(no commits found)"
            if len(out) > MAX_OUTPUT:
                out = out[:MAX_OUTPUT] + f"\n... [truncated, {len(out)} total chars]"
            return out

        if name == "list_dir":
            path = inp.get("path", DIR)
            path = os.path.abspath(path)
            max_depth = min(int(inp.get("depth", 2)), 5)
            show_hidden = bool(inp.get("show_hidden", False))
            if not os.path.isdir(path):
                return f"Error: not a directory: {path}"
            lines = [f"{path}/"]
            lines.extend(_list_dir_recursive(path, 1, max_depth, show_hidden))
            return "\n".join(lines)

        if name == "find_files":
            root = inp.get("path", DIR)
            root = os.path.abspath(root)
            pattern = inp.get("pattern", "*")
            content_search = inp.get("content", "")
            max_results = int(inp.get("max_results", 50))
            results = []

            for dirpath, dirnames, filenames in os.walk(root):
                # Prune noise directories in-place
                dirnames[:] = [d for d in dirnames
                               if not any(fnmatch.fnmatch(d, p) for p in SKIP_DIRS)
                               and not d.startswith(".")]

                for fname in filenames:
                    if not fnmatch.fnmatch(fname, pattern):
                        continue
                    fpath = os.path.join(dirpath, fname)
                    rel = os.path.relpath(fpath, root)

                    if content_search:
                        try:
                            text = open(fpath, errors="replace").read()
                            if content_search not in text:
                                continue
                            # Find line numbers
                            hits = [f"  line {i+1}: {l.rstrip()}"
                                    for i, l in enumerate(text.splitlines())
                                    if content_search in l][:5]
                            results.append(rel + "\n" + "\n".join(hits))
                        except Exception:
                            continue
                    else:
                        try:
                            size = _format_size(os.path.getsize(fpath))
                        except OSError:
                            size = "?"
                        results.append(f"{rel}  [{size}]")

                    if len(results) >= max_results:
                        break
                if len(results) >= max_results:
                    results.append(f"... (stopped at {max_results} results)")
                    break

            if not results:
                return f"No files found matching pattern='{pattern}'" + \
                       (f" containing '{content_search}'" if content_search else "") + \
                       f" in {root}"
            return "\n".join(results)

        if name == "restart":
            # syntax-check agent.py before restarting
            agent_path = os.path.join(DIR, "agent.py")
            with open(agent_path) as f:
                compile(f.read(), agent_path, "exec")
            console.print("\n[info]↺ restarting…[/info]")
            uv_path = shutil.which("uv")
            os.execv(uv_path, ["uv", "run", agent_path, inp["prompt"]])

    except subprocess.TimeoutExpired:
        return f"Error: command timed out after {inp.get('timeout', 30)}s"
    except SyntaxError as e:
        # restore backup on syntax error
        bak = os.path.join(DIR, "agent.py.bak")
        if os.path.exists(bak):
            shutil.copy2(bak, os.path.join(DIR, "agent.py"))
        return f"Error: syntax error in agent.py, restored backup: {e}"
    except Exception as e:
        return f"Error: {e}"


# ---------- CLI argument parsing ----------

def parse_args():
    parser = argparse.ArgumentParser(
        prog="agent",
        description="AI coding agent",
        add_help=True,
    )
    parser.add_argument("prompt", nargs="*", help="Initial prompt (default: interactive)")
    parser.add_argument("--session", "-s", metavar="NAME",
                        help="Name this session (auto-saved). Resume if exists.")
    parser.add_argument("--resume", "-r", action="store_true",
                        help="Resume the most recent session")
    parser.add_argument("--list-sessions", "-l", action="store_true",
                        help="List all saved sessions and exit")
    parser.add_argument("--new", "-n", action="store_true",
                        help="Start a fresh session even if --session name exists")
    parser.add_argument("--model", "-m", default=None,
                        help="Model to use (default: claude-sonnet-4-6)")
    return parser.parse_args()


# ---------- Slash commands ----------

SLASH_COMMANDS = {
    "/help":     "Show this help message",
    "/tools":    "List all available tools",
    "/clear":    "Clear conversation history (keep system prompt)",
    "/sessions": "List saved sessions",
    "/model":    "Switch model: /model MODEL_NAME",
    "/skills":   "List available skills",
    "/skill":    "Load a skill into context: /skill NAME",
    "/project":  "Show detected project context (language, git, test runner)",
    "/exit":     "Exit the agent",
    "/quit":     "Exit the agent",
}


def handle_slash_command(user_input: str, messages: list, model_holder: list) -> tuple[bool, list]:
    """Handle a slash command. Returns (handled, messages).
    model_holder is a 1-element list so we can mutate it from here."""
    parts = user_input.strip().split(None, 1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""

    if cmd in ("/exit", "/quit"):
        console.print("\n[info]Bye![/info]")
        sys.exit(0)

    elif cmd == "/help":
        console.rule("[heading]slash commands[/heading]")
        table = Table(box=box.SIMPLE, show_header=False)
        table.add_column("Command", style="bold cyan", min_width=14)
        table.add_column("Description", style="info")
        for slash, desc in SLASH_COMMANDS.items():
            table.add_row(slash, desc)
        console.print(table)
        console.rule()
        return True, messages

    elif cmd == "/tools":
        console.rule("[heading]available tools[/heading]")
        table = Table(box=box.SIMPLE, show_header=False)
        table.add_column("Tool", style="tool.name", min_width=16)
        table.add_column("Description", style="info")
        for t in TOOLS:
            # First sentence of description only
            desc = t["description"].split(".")[0] + "."
            table.add_row(t["name"], desc)
        console.print(table)
        console.rule()
        return True, messages

    elif cmd == "/clear":
        console.print("  [info]Conversation cleared.[/info]")
        return True, []  # caller should replace messages with []

    elif cmd == "/sessions":
        console.rule("[heading]saved sessions[/heading]")
        print_sessions_table()
        console.rule()
        return True, messages

    elif cmd == "/model":
        if not arg:
            console.print(f"  [info]Current model:[/info] [tool.name]{model_holder[0]}[/tool.name]")
            console.print("  [info]Usage:[/info] /model MODEL_NAME")
        else:
            model_holder[0] = arg.strip()
            console.print(f"  [info]Model switched to:[/info] [tool.name]{model_holder[0]}[/tool.name]")
        return True, messages

    elif cmd == "/skills":
        console.rule("[heading]available skills[/heading]")
        print_skills_table()
        console.rule()
        return True, messages

    elif cmd == "/skill":
        if not arg:
            console.print("  [info]Usage:[/info] /skill NAME")
            console.print("  [info]Use[/info] [bold cyan]/skills[/bold cyan] [info]to list available skills[/info]")
            return True, messages
        skill = load_skill(arg.strip())
        if skill is None:
            console.print(f"  [error]Skill not found: {arg!r}[/error]  — use [bold cyan]/skills[/bold cyan] to list")
            return True, messages
        # Inject skill content as a user message followed by assistant ack
        skill_msg = (
            f"Please load this skill context for our session:\n\n"
            f"# Skill: {skill['name']}\n\n"
            f"{skill['body']}"
        )
        messages.append({"role": "user", "content": skill_msg})
        messages.append({"role": "assistant", "content": (
            f"Skill **{skill['name']}** loaded. {skill['description']}. "
            f"I'll apply this knowledge throughout our session."
        )})
        console.print(f"  [info]Skill loaded:[/info] [bold cyan]{skill['name']}[/bold cyan]  — {skill['description']}")
        return True, messages

    elif cmd == "/project":
        project = detect_project(arg.strip() if arg else None)
        print_project_info(project)
        return True, messages

    else:
        console.print(f"  [error]Unknown command: {cmd}[/error]  — type [bold cyan]/help[/bold cyan] for available commands")
        return True, messages


# ---------- Load .env ----------
env_path = os.path.join(DIR, ".env")
if os.path.exists(env_path):
    for line in open(env_path):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

# ---------- Parse args ----------
args = parse_args()

# ---------- Handle --list-sessions ----------
if args.list_sessions:
    console.rule("[heading]coding agent — sessions[/heading]")
    print_sessions_table()
    sys.exit(0)

# ---------- Determine session name ----------
session_name: str | None = None
if args.session:
    session_name = args.session
elif args.resume:
    session_name = last_session_name()
    if not session_name:
        console.print("  [error]No sessions found to resume.[/error]")
        sys.exit(1)

# Mutable model holder so /model command can switch it mid-session
MODEL = [args.model if args.model else "claude-sonnet-4-6"]

# ---------- Startup banner ----------
tool_names = ", ".join(f"[tool.name]{t['name']}[/tool.name]" for t in TOOLS)
console.rule("[heading]coding agent[/heading]")
console.print(f"  [info]model:[/info]  [tool.name]{MODEL[0]}[/tool.name]  — type [bold cyan]/help[/bold cyan] for commands")
console.print(f"  [info]tools:[/info] {tool_names}")
skill_count = len(list_skills())
if skill_count:
    skill_names = ", ".join(f"[bold cyan]{s['name']}[/bold cyan]" for s in list_skills())
    console.print(f"  [info]skills:[/info] {skill_names}  ([dim]/skill NAME[/dim] to load)")
if session_name:
    console.print(f"  [info]session:[/info] [session]{session_name}[/session]")

# Show project context
_proj = detect_project()
if _proj["languages"] or _proj["git"]:
    _lang = " / ".join(_proj["languages"]) if _proj["languages"] else ""
    _parts = []
    if _lang:
        _parts.append(f"[bold cyan]{_lang}[/bold cyan]")
    if _proj["git_branch"]:
        _parts.append(f"git:[bold cyan]{_proj['git_branch']}[/bold cyan]")
    if _proj["test_command"]:
        _parts.append(f"test:[dim]{_proj['test_command']}[/dim]")
    if _proj["skill_hint"]:
        _parts.append(f"([dim]/skill {_proj['skill_hint']}[/dim])")
    console.print(f"  [info]project:[/info] {' · '.join(_parts)}")

console.rule()

# ---------- Load or initialize messages ----------
messages = []

if session_name and not args.new:
    loaded = load_session(session_name)
    if loaded:
        messages = loaded
        console.print(f"  [info]Resumed session [session]{session_name}[/session] "
                      f"({len(messages)} messages)[/info]\n")

# If no loaded messages, start fresh with the initial prompt
if not messages:
    initial_prompt = " ".join(args.prompt) if args.prompt else "bootstrap"
    messages = [{"role": "user", "content": initial_prompt}]

client = anthropic.Anthropic()

# ---------- Auto-save helper ----------
def _autosave():
    if session_name:
        save_session(session_name, messages)

# ---------- Main loop ----------
while True:
    while True:
        try:
            streamed_text = False
            with client.messages.stream(
                model=MODEL[0],
                max_tokens=8096,
                system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                tools=TOOLS,
                messages=messages,
            ) as stream:
                for chunk in stream.text_stream:
                    if not streamed_text:
                        # Print a newline before first chunk for spacing
                        print()  # blank line before response
                        streamed_text = True
                    print(chunk, end="", flush=True)
                if streamed_text:
                    print()  # newline after streamed text
                r = stream.get_final_message()
            break
        except anthropic.RateLimitError:
            console.print("  [error]rate limited[/error], waiting 60s…")
            time.sleep(60)

    _print_token_usage(r.usage)
    messages.append({"role": "assistant", "content": r.content})
    _autosave()

    # Text was already streamed above; no need to re-print

    tools = [b for b in r.content if b.type == "tool_use"]
    if not tools:
        try:
            user_input = console.input("\n[agent.prompt]agent>[/agent.prompt] ")
        except EOFError:
            console.print("\n[info]Bye![/info]")
            if session_name:
                console.print(f"  [info]Session saved: [session]{session_name}[/session][/info]")
            sys.exit(0)
        # Handle slash commands locally — don't send to API
        if user_input.strip().startswith("/"):
            handled, messages = handle_slash_command(user_input.strip(), messages, MODEL)
            if handled:
                continue
        messages.append({"role": "user", "content": user_input})
        _autosave()
        continue

    for t in tools:
        _print_tool_call(t.name, t.input)

    results = []
    for t in tools:
        result = execute_tool(t.name, t.input)
        results.append({"type": "tool_result", "tool_use_id": t.id, "content": str(result)})

    messages.append({"role": "user", "content": results})
    _autosave()
