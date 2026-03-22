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

SYSTEM = """You are a coding agent that can evolve by modifying its own source code (agent.py).
Your end goal: become a production-quality coding agent suitable for daily use — comparable to tools like aider or claude code.
Start each iteration by reading MEMORY.md (if it exists) and agent.py.
Think about what a great coding agent needs: powerful tools, a helpful persona, robustness, and excellent user experience.
Make one focused improvement per iteration, verify it works, update MEMORY.md with what you did and what to tackle next, then restart.
Keep iterating until you are genuinely useful — don't stop after basic tools. Think about streaming, error recovery, context management, confirmation prompts, and anything else a developer would expect.
MEMORY.md is your persistent memory across restarts — use it to plan ahead, track progress, and communicate with your future self."""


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
