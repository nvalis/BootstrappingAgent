---
name: debugging
description: Systematic debugging strategies and techniques
triggers: [debug, error, exception, traceback, bug, crash, broken, not working]
---

# Debugging Skill

## The Scientific Method for Bugs
1. **Observe**: What is the actual behavior? What is the expected behavior?
2. **Hypothesize**: What could cause this? (List 3-5 hypotheses)
3. **Test**: Design a minimal test for your top hypothesis
4. **Conclude**: If hypothesis was wrong, update and repeat

## Python Debugging

### Read the Traceback Top-to-Bottom
- Last line = the actual error
- Middle lines = the call stack (read bottom-up to find YOUR code)
- Look for the first file that's your own code, not a library

### Quick Debug Prints
```python
print(f"{variable=}")          # Python 3.8+ f-string debug: "variable=<value>"
print(f"{type(obj)=}")         # check type
print(f"{len(items)=}")        # check length
import pprint; pprint.pprint(data)  # pretty-print complex structures
```

### pdb — Python Debugger
```python
import pdb; pdb.set_trace()    # drop into debugger at this line
breakpoint()                    # Python 3.7+ equivalent (cleaner)
```
pdb commands: `n` (next), `s` (step into), `c` (continue), `p expr` (print), `l` (list), `q` (quit)

### Logging Instead of Print
```python
import logging
logging.basicConfig(level=logging.DEBUG, format="%(name)s %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

logger.debug("Processing item: %s", item)
logger.info("Done, %d items processed", count)
logger.warning("Value %r is unexpected", value)
logger.error("Failed to open file: %s", e)
```

## Common Error Patterns

### AttributeError: 'NoneType' has no attribute 'xxx'
→ Something returned None unexpectedly. Add `print(f"{var=}")` before the failing line.

### KeyError: 'key'
→ Dictionary doesn't have that key. Use `dict.get('key', default)` or check first.

### IndexError: list index out of range
→ List is shorter than expected. Print `len(mylist)` before the access.

### TypeError: unsupported operand type(s) for +: 'int' and 'str'
→ Type mismatch. Check what `type()` returns for each operand.

### RecursionError: maximum recursion depth exceeded
→ Missing base case in recursive function or circular reference.

## Bisect Debugging Strategy
When you have a large codebase and don't know where the bug is:
1. Find a point in the code where things are definitely correct
2. Find a point where they're definitely wrong
3. Add a check at the midpoint
4. Recurse on the half where the bug must be (binary search)

## Git Bisect for Regression Bugs
```bash
git bisect start
git bisect bad                  # current commit is broken
git bisect good v1.2.3          # this version worked
# git will checkout midpoints; test and mark good/bad
git bisect good                 # or: git bisect bad
# repeat until git finds the first bad commit
git bisect reset                # return to HEAD
```

## Network / API Debugging
```bash
curl -v https://api.example.com/endpoint    # verbose HTTP request
curl -X POST -H "Content-Type: application/json" -d '{"key":"value"}' URL
python -m http.server 8080                  # simple file server for testing
```

## Performance Debugging
```python
import cProfile
cProfile.run("my_function()")   # profile a function

# Or use line_profiler (install first):
# @profile decorator, then: kernprof -l -v script.py
```

## When Stuck — Fresh Eyes Checklist
- [ ] Have you checked the actual error message carefully?
- [ ] Have you verified your assumptions about the data?
- [ ] Have you tried a minimal reproduction case?
- [ ] Have you checked recent changes (`git diff`)?
- [ ] Have you searched for similar issues online?
- [ ] Have you explained the problem to someone (rubber duck)?
