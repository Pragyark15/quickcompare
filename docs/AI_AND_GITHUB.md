# AI-assisted development and GitHub (Task 4)

## How AI was used

The first version of this project (code, tests, docs) was generated with Claude as a coding agent. Say so if asked: the assignment allows it, but expects you to explain it.

## Debugging that happened during generation

| Problem found | Fix |
|---|---|
| Browser test clicked the wrong button: "Settle" also matched the "Orders & settlements" tab | Exact name match |
| Same issue with "Compare" matching the "QuickCompare" logo link | Exact name match |
| Code review: rejecting a vendor left their open orders impossible to finish | Order endpoints allow any vendor to finish own orders; test added |
| Code review: no way to create an admin when demo data is off | `app/create_admin.py` |

## Show your own AI + debugging skill

Before submitting, make at least one change yourself and commit it. Ideas: add a "brand" filter, add a fourth platform, or show "free delivery above ₹X" on the compare table.

## Push to GitHub

Create an empty repository on GitHub, then in this folder:

```bash
git log --oneline                # the existing commits
git remote add origin https://github.com/<you>/quickcompare.git
git push -u origin main
```

The commits carry a placeholder email and were all made in one session. To put your email on them before pushing:

```bash
git config user.email "you@example.com"
git rebase -r --root --exec "git commit --amend --no-edit --reset-author"
```

## Environment variables

Secrets live in `backend/.env` (ignored by git). `backend/.env.example` documents the names.
