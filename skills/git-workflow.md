---
name: git-workflow
description: Best practices and workflows for Git operations
triggers: [git, commit, branch, merge, rebase, pull request, pr]
---

# Git Workflow Skill

## Core Principles
- Commit early, commit often — small logical commits are better than large monolithic ones
- Write clear commit messages: `type(scope): short description` (Conventional Commits)
- Use branches for every feature/fix — never commit directly to main/master

## Common Workflows

### Starting New Work
```bash
git checkout -b feature/my-feature   # create and switch to new branch
git pull origin main                  # make sure you're up to date
```

### Checking Status
```bash
git status                    # show changed files
git diff                      # show unstaged changes
git diff --staged             # show staged changes
git log --oneline -10         # recent commits
```

### Making a Commit
```bash
git add -p                    # interactively stage chunks (preferred)
git add <file>                # stage specific file
git commit -m "feat(auth): add JWT token refresh"
```

### Commit Message Types (Conventional Commits)
- `feat`: new feature
- `fix`: bug fix
- `docs`: documentation only
- `style`: formatting, no logic change
- `refactor`: code change that neither fixes a bug nor adds a feature
- `test`: adding or updating tests
- `chore`: build process, tooling changes

### Reviewing Changes Before Push
```bash
git log origin/main..HEAD --oneline    # commits not yet pushed
git diff origin/main...HEAD            # diff vs main
```

### Undoing Things
```bash
git restore <file>            # discard unstaged changes to a file
git restore --staged <file>   # unstage a file
git commit --amend            # fix last commit message or add forgotten file
git revert HEAD               # create new commit that undoes last commit (safe)
git reset --soft HEAD~1       # undo last commit, keep changes staged
```

### Merging vs Rebasing
- **Merge**: preserves history, creates merge commit — good for shared branches
- **Rebase**: linear history, no merge commits — good for local feature branches
```bash
git rebase main               # replay your commits on top of main
git merge --no-ff feature     # merge with explicit merge commit
```

## Tips
- Use `git stash` to temporarily save work-in-progress
- Use `git bisect` to find which commit introduced a bug
- Always review `git diff --staged` before committing
- Set up a `.gitignore` before first commit
