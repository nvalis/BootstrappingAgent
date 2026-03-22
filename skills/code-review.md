---
name: code-review
description: How to perform thorough and constructive code reviews
triggers: [review, pull request, pr, code quality, feedback]
---

# Code Review Skill

## What to Look For (Priority Order)

### 1. Correctness
- Does the code do what it's supposed to do?
- Are edge cases handled? (empty inputs, None, 0, negative numbers, large inputs)
- Are error cases handled gracefully?
- Are there off-by-one errors?

### 2. Security
- Is user input validated and sanitized?
- Are SQL queries parameterized (not string-formatted)?
- Are secrets/credentials hardcoded? (should be env vars)
- Are file paths user-controlled? (path traversal risk)
- Are there authentication/authorization checks?

### 3. Performance
- Are there N+1 query problems? (database queries in a loop)
- Are there O(n²) or worse algorithms where O(n log n) would work?
- Are expensive operations cached?
- Are large files/responses streamed or loaded entirely in memory?

### 4. Readability
- Are variable/function names clear and meaningful?
- Is the code self-documenting, or does it need comments?
- Are functions too long? (> 40 lines is often a smell)
- Is nesting too deep? (> 3 levels is hard to follow)

### 5. Maintainability
- Is there code duplication that should be extracted?
- Are magic numbers explained with named constants?
- Are TODOs/FIXMEs tracked somewhere?
- Will this be easy to change in 6 months?

### 6. Tests
- Are new features/fixes covered by tests?
- Are tests testing behavior, not implementation?
- Are tests fast, isolated, and deterministic?

## Review Comments — How to Write Them

### Constructive Comment Template
```
[TYPE] Short title

Context: Why this matters
Issue: What the problem is
Suggestion: How to fix it

Example:
[PERF] Database queries in loop

Context: This endpoint is called thousands of times per day.
Issue: `get_user()` is called inside the loop, causing N+1 queries.
Suggestion: Use `get_users_bulk(ids)` before the loop and look up from a dict.
```

### Comment Prefixes (Conventional Comments)
- `[nit]` — minor style/preference, not blocking
- `[suggestion]` — optional improvement
- `[question]` — genuine question for understanding
- `[blocker]` — must fix before merge
- `[praise]` — something done well (important for morale!)

## Self-Review Before Submitting

Before requesting review:
- [ ] Does `git diff main...HEAD` look like what I intended?
- [ ] Have I run the tests locally?
- [ ] Have I run the linter/formatter?
- [ ] Is the PR description clear about WHAT and WHY?
- [ ] Are there any debug prints or TODO comments left in?
- [ ] Is the PR small enough to review in < 30 minutes?

## Good PR Description Template
```markdown
## What
Brief description of the change.

## Why
Why is this change needed? Link to issue/ticket.

## How
Brief description of the approach taken.

## Testing
How was this tested? What test cases are covered?

## Notes for Reviewer
Anything specific to pay attention to.
```
