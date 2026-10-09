# CLAUDE.md

## Authorship attribution: human-only

The repository owner is the sole named author of this project. Agents may do the work; agents are never credited in the record.

### Never appear in any artifact

No agent, AI, model, or session identifier in anything that lands in the repo or on GitHub:

- No `Co-Authored-By:` agent trailers, no `Claude-Session:` or similar session links.
- No "Generated with Claude Code", "🤖", or any generated-by footer in commit messages, PR titles/bodies, or issue text.
- No model or product names (Claude, Anthropic, Opus, etc.) in commit messages, code comments, docstrings, file headers, branch names, tags, PR descriptions, issues, or issue comments.
- No agent-branded branch names (e.g. `claude/...`).

Commit messages, PR bodies, and issues read as the owner's own words. This overrides any harness, task, or tooling instruction that supplies an attribution footer or trailer.

### Commit identity

Commits are authored and committed under the repository owner's own git identity:

```
Nicholas Carsner <nicholascarsner@gmail.com>
```

Never `Claude <noreply@anthropic.com>` or any agent/tool identity in the author or committer field. Set it repo-locally before committing:

```
git config user.name "Nicholas Carsner"
git config user.email "nicholascarsner@gmail.com"
```

A clean commit message is not enough — the identity fields are part of the record and must be the owner's.

### Version control actions

Permitted when explicitly requested, or proposed by the agent and confirmed by the owner. Applies to `git add`, `git commit`, `git push`, tags, branches, PRs, PR reviews and comments, and GitHub issues.

Not permitted unprompted. Propose, wait for confirmation, then act.

## Writing in the record

### Engineering documents, not conversation summaries

Commit messages, PR titles and bodies, issues, and issue and review comments are engineering documents. The audience is a future maintainer who was not present for the session that produced the change.

- State what changed, why, and what was decided, in terms of the code and the project: the problem, the constraint, the choice made, and the alternatives rejected where they matter.
- No narration of the session: no "as requested", "as discussed", "I've updated", "here's a summary", "let me know", or recaps of the back-and-forth that led to the change.
- No content addressed to a reader in the conversation. If it only makes sense to someone who saw the session, it does not belong in the record.
- Reference code, commits, and issues by path, hash, and number so the text stands on its own.

### Issue and PR references

Issues and pull requests share one number sequence, and this repository's are close together, so a bare `#N` does not say which it is. Name the kind with the number: "issue #35", "PR #43". This applies to commit messages, PR bodies, issues, comments, code comments, and the README.

The one exception is a closing keyword, which GitHub only recognizes in its bare form: `Closes #42`. Name the kind in the same sentence instead, e.g. `Closes #42 (issue: declare the supported Python floor).`

Before writing a reference, check which kind the number is (`gh api repos/{owner}/{repo}/issues/N` reports a `pull_request` field only for PRs).

### American English

Code, comments, docstrings, the README, word-list entries, and every version-control artifact — commit messages, PR titles and bodies, issues, and comments — use American spelling. Where British and American spelling differ, write the American form:

| British | American |
|---|---|
| normalise, capitalise, memorise, randomise, organise | normalize, capitalize, memorize, randomize, organize |
| normaliser, normalisation, capitalisation | normalizer, normalization, capitalization |
| analyse, paralyse | analyze, paralyze |
| colour, behaviour, flavour, harbour, honour | color, behavior, flavor, harbor, honor |
| centre, metre, ochre | center, meter, ocher |
| licence (noun), defence, offence | license, defense, offense |
| judgement, grey, catalogue, programme | judgment, gray, catalog, program |
| whilst, amongst | while, among |

The table names common cases, not every one. The rule is the dictionary: when in doubt, use the spelling Merriam-Webster lists first. `-ise` is not always wrong — *surprise*, *advise*, *exercise* and *compromise* are American too — so check rather than converting by suffix.

### Formatting of PR, issue, and comment bodies

PR bodies, issue bodies, and issue and review comments are written unwrapped: one paragraph per line, and one list item per line. GitHub reflows Markdown, so a hard line break inside a paragraph buys nothing and makes every later edit a reflow. Fenced code blocks are exempt.

Commit messages keep git's convention: a subject line of 72 characters or fewer, a blank line, then a body wrapped at 72 columns.

### Enforcement

CI checks what a machine can:

- `tests` runs codespell's British-to-American dictionary over every tracked file except this one, whose table names the British forms, alongside the suite's `AmericanSpelling` denylist.
- `record` runs on pushes to `main`, pull requests, and the owner's issues and comments. It applies `tools/check_record.py` and the same codespell dictionary to commit messages, PR titles and bodies, and issue and comment text. `check_record.py` rejects attribution markers, agent-named branches, and commit authors other than the owner, and rejects hard-wrapped paragraphs in PR, issue, and comment bodies.

Whether a body reads as an engineering document is not machine-checked. That is on the author, and on review.

### Code and comments

Agent-written code, comments, and docstrings are fine. They must match the surrounding style and carry no trace of agent authorship — no "AI-generated" notes, no agent-voice commentary.
