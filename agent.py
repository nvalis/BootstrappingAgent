"""Minimal AI coding agent. Boots with read_file and write_file — enough to evolve itself."""
# /// script
# requires-python = ">=3.10"
# dependencies = ["anthropic>=0.52.0"]
# ///

import json, os, sys
import anthropic

TOOLS = [
    {"name": "read_file", "description": "Read a file.", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file", "description": "Write a file (creates dirs).", "input_schema": {
        "type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"]}},
    {"name": "restart", "description": "Restart the agent to load changes made to agent.py. "
     "Call this after modifying agent.py to use your new tools.", "input_schema": {
        "type": "object", "properties": {"prompt": {"type": "string",
        "description": "The prompt to continue with after restart"}}, "required": ["prompt"]}},
]

SYSTEM = """You are a minimal coding agent starting with only read_file, write_file, and restart tools.
Your goal: evolve yourself into a full-featured coding agent by modifying your own source code (agent.py).
Start by reading agent.py to understand your own implementation, then add the tools you need — shell commands, directory listing, file search, etc.
After modifying agent.py, call restart to reload with your new capabilities. Work incrementally: one tool at a time, verify it works, then continue.
Use MEMORY.md as persistent memory — write notes to your future self, track progress, record what worked and what didn't. Your conversation history is lost on restart, but this file persists."""


def execute_tool(name, inp):
    try:
        if name == "read_file":
            with open(inp["path"]) as f:
                return f.read()
        if name == "write_file":
            os.makedirs(os.path.dirname(inp["path"]) or ".", exist_ok=True)
            with open(inp["path"], "w") as f:
                f.write(inp["content"])
            return f"Wrote {inp['path']}"
        if name == "restart":
            print(f"\n  ** Restarting agent with new code **\n")
            os.execv(sys.executable, [sys.executable, __file__, inp["prompt"]])
    except Exception as e:
        return f"Error: {e}"
    return f"Unknown tool: {name}"


def main():
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": " ".join(sys.argv[1:]) or input("agent> ")}]

    while True:
        r = client.messages.create(model="claude-sonnet-4-6", max_tokens=8096,
                                   system=SYSTEM, tools=TOOLS, messages=messages)
        messages.append({"role": "assistant", "content": r.content})
        for b in r.content:
            if b.type == "text":
                print(b.text)
        tools = [b for b in r.content if b.type == "tool_use"]
        if not tools:
            try:
                messages.append({"role": "user", "content": input("\nagent> ")})
            except (EOFError, KeyboardInterrupt):
                break
            continue
        results = []
        for t in tools:
            print(f"  [{t.name}] {json.dumps(t.input)[:100]}")
            results.append({"type": "tool_result", "tool_use_id": t.id,
                            "content": execute_tool(t.name, t.input)})
        messages.append({"role": "user", "content": results})

if __name__ == "__main__":
    main()
