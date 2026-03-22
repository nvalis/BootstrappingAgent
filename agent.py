"""Minimal AI coding agent. Boots with read_file and write_file — enough to evolve itself."""
# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=0.52.0"]
# ///

import json, os, sys, shutil, time
import anthropic

TOOLS = [
    {"name": "read_file", "description": "Read a file.", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write a file (creates dirs).", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"]}},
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

You are NOT limited to a single file. As you grow, split into multiple modules, add a pyproject.toml, use external dependencies (install via uv add), whatever makes sense. The single-file bootstrap is just your starting point."""

DIR = os.path.dirname(__file__) or "."

def execute_tool(name, inp):
    try:
        if name == "read_file":
            return open(inp["path"]).read()
        if name == "write_file":
            path = inp["path"]
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            # backup before overwriting own source
            if os.path.basename(path) == "agent.py" and os.path.exists(path):
                shutil.copy2(path, path + ".bak")
            open(path, "w").write(inp["content"])
            return "ok"
        if name == "restart":
            # syntax-check agent.py before restarting
            agent_path = os.path.join(DIR, "agent.py")
            with open(agent_path) as f:
                compile(f.read(), agent_path, "exec")
            os.execv(shutil.which("uv"), ["uv", "run", agent_path, inp["prompt"]])
    except SyntaxError as e:
        # restore backup on syntax error
        bak = os.path.join(DIR, "agent.py.bak")
        if os.path.exists(bak):
            shutil.copy2(bak, os.path.join(DIR, "agent.py"))
        return f"Error: syntax error in agent.py, restored backup: {e}"
    except Exception as e:
        return f"Error: {e}"


for line in open(os.path.join(DIR, ".env")):
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

client = anthropic.Anthropic()
messages = [{"role": "user", "content": " ".join(sys.argv[1:]) or "bootstrap"}]

while True:
    while True:
        try:
            r = client.messages.create(model="claude-sonnet-4-6", max_tokens=8096,
                                       system=[{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                                       tools=TOOLS, messages=messages)
            break
        except anthropic.RateLimitError:
            print("  rate limited, waiting 60s...")
            time.sleep(60)
    messages.append({"role": "assistant", "content": r.content})
    for b in r.content:
        if b.type == "text":
            print(b.text)
    tools = [b for b in r.content if b.type == "tool_use"]
    if not tools:
        messages.append({"role": "user", "content": input("\nagent> ")})
        continue
    for t in tools:
        print(f"  [{t.name}] {json.dumps(t.input)[:100]}")
    messages.append({"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": t.id, "content": str(execute_tool(t.name, t.input))}
        for t in tools]})
