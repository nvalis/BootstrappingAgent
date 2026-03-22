# Agent Evolution Memory

## Current State
- **Stage:** Bootstrapping — iteration 11
- **Model:** claude-sonnet-4-6

## Completed Iterations

### Iteration 1 — Add shell_exec tool
- Added `shell_exec` tool with timeout, cwd, env support
- Enables running tests, git, grep, installs, etc.

### Iteration 2 — Add list_dir and find_files tools
- `list_dir`: tree view of directories with file sizes, depth control, hidden file toggle
- `find_files`: glob pattern search + content/grep search with line numbers

### Iteration 3 — Add patch_file tool
- `patch_file`: surgical search-and-replace edits
  - Validates: old_str must exist and must be unique
  - Applies patches in order, backs up agent.py before patching

### Iteration 4 — Rich output formatting + uv project init
- Initialized proper uv project (pyproject.toml, .venv, uv.lock)
- Installed `rich` as dependency
- Colored output: tool names in cyan, input summary in yellow
- Token usage display after each API call (in/out/cache)
- Styled agent prompt: `agent>` in bold green
- Startup banner with rule separator
- Subtle tool call display: `⚙ tool_name  summary`

### Iteration 5 — Conversation persistence (sessions)
- Added `.sessions/` directory for JSON session storage
- `--session NAME` / `-s NAME`: name and auto-save a session; resume if already exists
- `--resume` / `-r`: resume the most recently saved session
- `--list-sessions` / `-l`: pretty-print table of all sessions with message count + timestamp
- `--new` / `-n`: force fresh start even if session name exists
- Auto-save after every assistant reply, user input, and tool result
- `_serialize_messages()` handles Anthropic SDK content block objects → plain dicts
- Session table uses Rich `Table` with box.SIMPLE style
- `argparse` replaces raw `sys.argv` parsing

### Iteration 6 — Web fetch tool
- Installed `html2text` via `uv add html2text`
- Added `fetch_url` tool: fetches a URL, converts HTML→markdown for readability
- Uses stdlib `urllib.request` (no extra deps needed for HTTP itself)
- Strips images, preserves links, no line-wrapping
- Returns up to `max_chars` characters (default 12000)
- Content-type detection: applies HTML→markdown only for HTML responses
- Verified: fetches httpbin.org/get JSON, converts HTML snippets correctly

### Iteration 8 — Slash commands
- Added `SLASH_COMMANDS` dict and `handle_slash_command()` function
- `/help` — shows all slash commands in a Rich table
- `/tools` — lists all available tools with descriptions
- `/clear` — clears conversation history (keeps system prompt)
- `/sessions` — lists saved sessions (same as `--list-sessions`)
- `/model [NAME]` — switch model mid-conversation (or show current model)
- `/exit` / `/quit` — exit cleanly
- Unknown `/cmd` → error message with hint to use `/help`
- Slash commands intercepted *before* sending to API (no API call wasted)
- `MODEL = ["claude-sonnet-4-6"]` mutable list so `/model` can switch mid-session
- Startup banner now shows model name + hint to type `/help`

### Iteration 7 — Streaming responses
- Replaced `client.messages.create()` with `client.messages.stream()` context manager
- Tokens stream to terminal as they arrive (huge UX improvement for long responses)
- Uses `stream.text_stream` iterator for live text chunks
- Uses `stream.get_final_message()` to get final message (with tool_use blocks, stop_reason, usage)
- Text is no longer re-printed after streaming (removed old print loop)
- Blank line printed before first token for visual spacing
- Final newline added after streamed text
- All tool-use logic unchanged (tools from `r.content`, same as before)
- Fetched https://code.claude.com/docs/en/skills for plugin/skill inspiration

## Skills Docs Notes (from code.claude.com/docs/en/skills)
- Skills = SKILL.md files in `.claude/skills/<name>/SKILL.md`
- Invoked via `/skill-name` slash commands or auto-loaded by Claude when relevant
- Frontmatter controls invocation (user vs Claude-triggered)
- Support supporting files (templates, scripts) in skill directory
- Follow AgentSkills.io open standard
- Our own approach: `skills/` dir, markdown files, slash command dispatcher

## Roadmap (priority order)
1. ✅ `shell_exec` — run arbitrary shell commands (timeout, cwd support)
2. ✅ `list_dir` / `find_files` — directory exploration and file search
3. ✅ `patch_file` — surgical edits (search/replace blocks)
4. ✅ Better output formatting (rich/colors, token usage display)
5. ✅ Conversation persistence (save/load sessions)
6. ✅ Web fetch tool
7. ✅ Read skills docs at https://code.claude.com/docs/en/skills
8. ✅ **Streaming responses** — show output as it arrives
9. ✅ **Slash commands** — `/help`, `/tools`, `/clear`, `/sessions`, `/model`, `/exit`
10. **Multi-file context management** (smart file summarization)
11. ✅ **Plugin/skill architecture** (skills/ dir, .md files, /skills + /skill NAME)
12. ✅ **Git-aware tools** (diff, blame, log)
13. **Project-aware context** (auto-detect language, framework, test runner)
14. ✅ **`--model` flag** to choose model at startup

## Architecture Notes
- `agent.py` — main file, uses uv project deps
- `pyproject.toml` — project config with anthropic + rich + html2text deps
- Tools defined as dicts in TOOLS list
- execute_tool() dispatches by name
- .env file for API keys
- uv for dependency management
- Rich console with custom theme for all output
- `.sessions/` — JSON files, one per named session
- argparse for CLI flags

## Key Decisions
- Use subprocess with timeout for shell_exec (not os.system)
- Capture both stdout and stderr
- Default timeout: 30s, max: 300s
- Working directory support for shell commands
- list_dir skips: .git, __pycache__, node_modules, .venv, venv, .tox, dist, build, egg-info, cache dirs
- find_files returns up to 50 results by default, shows up to 5 matching lines per file for content search
- patch_file: validates uniqueness, backs up agent.py automatically
- Rich theme: tool.name=cyan, tool.input=yellow, token.info=dim blue, agent.prompt=bold green
- Sessions: auto-save on every turn (assistant reply + user input + tool results)
- Session filenames are sanitized (only alphanumeric, _, -)
- Content blocks serialized as plain dicts for JSON compatibility
- fetch_url: uses stdlib urllib (no httpx needed), html2text for HTML→markdown
- Streaming: use stream.text_stream for live tokens, get_final_message() for complete response

### Iteration 9 — `--model` CLI flag
- Added `--model MODEL` / `-m MODEL` argparse flag
- Startup banner now shows the actual model in use (from `MODEL[0]`)
- `MODEL` list is initialized before the banner so banner always reflects actual model
- Works seamlessly with existing `/model` slash command for mid-session switching

### Iteration 10 — Git-aware tools
- Added `git_diff` tool: show unstaged/staged/ref diffs; params: `path`, `staged`, `ref1`, `ref2`, `cwd`
- Added `git_log` tool: show commit history; params: `n`, `path`, `oneline`, `cwd`
- Pretty-print summaries in `_print_tool_call` for both new tools
- Both tools wrap git CLI via subprocess (same approach as shell_exec)
- Verified: git log shows 5 commits, git diff HEAD shows correct output
- Tools now appear in startup banner and `/tools` listing

### Iteration 11 — Plugin/skill architecture
- Created `skills/` directory with 4 built-in skill files (Markdown with YAML frontmatter)
- Skills: `git-workflow`, `python-project`, `debugging`, `code-review`
- Each skill has: `name`, `description`, `triggers` frontmatter + rich markdown body
- Added `_parse_skill_frontmatter()`, `list_skills()`, `load_skill()`, `print_skills_table()` functions
- Added `/skills` slash command — lists all skills in a table
- Added `/skill NAME` slash command — loads skill body into conversation as context
- Skill injection: user message with skill content + assistant ack (clean approach, no prompt mutation)
- Startup banner now shows skill names with `/skill NAME to load` hint
- `SKILLS_DIR = skills/` next to agent.py (user can add their own `.md` skill files)

## Next Steps (iteration 12)

**Best next pick: Project-aware context** — auto-detect language, framework, test runner:
- On startup (or via `/project`), scan the working directory for project signals:
  - `pyproject.toml` / `setup.py` → Python project
  - `package.json` → Node.js project  
  - `Cargo.toml` → Rust project
  - `go.mod` → Go project
  - `Makefile` → Make-based project
  - `.git/` → detect default branch, recent committers
- Show detected project type + suggested commands in banner
- Add `/project` slash command to re-run detection and show full context
- Auto-suggest the right skill (e.g., detect Python → hint `/skill python-project`)

Alternatively: **Improved error handling and UX**:
- Better display of tool errors (red box vs inline)
- `/undo` command to remove last exchange from conversation
- Token count in prompt area
- `--verbose` flag for more detailed tool output
