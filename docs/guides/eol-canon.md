# Line-ending canon in `.gitattributes`

Every rule here was measured, not recalled. Each section names the command that
produced the behaviour, so a later reader can re-run it and get the same answer.

## The canon of this shell

```gitattributes
* text=auto
*.py    text eol=lf
*.md    text eol=lf
*.json  text eol=lf
*.yaml  text eol=lf
*.yml   text eol=lf
*.toml  text eol=lf
*.txt   text eol=lf
*.rules text eol=lf
.claude/hooks/** text eol=lf
.githooks/*      text eol=lf
*.png binary
*.zip binary
```

Working copies are LF. The declaration is what a clone gets; a writer that
translates can still leave CRLF on disk, and consistency check 8 reads the
working copy for exactly that reason.

## 1. A pattern without a leading slash matches at any depth

`gitattributes(5)`: a pattern containing a slash is anchored to the directory
holding the `.gitattributes`; a pattern with no slash is matched against **each
path segment**, at any depth. So `AGENTS.md` means "any `AGENTS.md` anywhere"
and a rule written for the root also hits a subsystem's file.

```sh
printf 'framework/** -text !eol\nAGENTS.md text eol=lf\n' > .gitattributes
git check-attr text -- framework/AGENTS.md     # -> set

printf 'framework/** -text !eol\n/AGENTS.md text eol=lf\n' > .gitattributes
git check-attr text -- framework/AGENTS.md     # -> unset
```

Rule: for a root-level file, write the leading slash. `*.md` is fine for a
deliberate any-depth rule; `AGENTS.md` is almost never one.

## 2. The last matching rule wins, so exclusions come last

```sh
printf '/x/** text eol=lf\n/x/a.txt -text !eol\n' > .gitattributes
git check-attr text -- x/a.txt x/b.txt        # -> unset set   (exclusion wins)

printf '/x/a.txt -text !eol\n/x/** text eol=lf\n' > .gitattributes
git check-attr text -- x/a.txt x/b.txt        # -> set set     (exclusion DEAD)
```

Rule: declare the zone first, then its binary exclusions. An exclusion written
above the zone is silently dead: nothing warns, and the file is normalised as
if it were text.

## 3. `-text` is a declaration, not a fallback

`-text` means "these bytes are not text; do not touch them". Declaring
`text eol=lf` over a binary carrier does not merely fail to help, it normalises
a file that must stay byte-for-byte. Use `-text` (or `binary`) for images,
archives, fonts, SQLite files and anything whose bytes are a contract.

## 4. Verify in a clean clone, never only in your own tree

`core.autocrlf` decides what CRLF appears in a working copy, and a clone
inherits the machine-wide setting while your own tree may carry a local
override:

```sh
git config --list --show-origin | grep autocrlf
# file:.../etc/gitconfig  core.autocrlf=true
# file:.git/config        core.autocrlf=false
```

A declaration verified only in the working tree can be green while every clone
shows other bytes.

Rule: after changing `.gitattributes`, re-measure in a fresh clone:

```sh
git clone --no-hardlinks . "$TMPDIR/probe"
cd "$TMPDIR/probe" && python tests/check_consistency.py
```

## 5. A carrier is text by its bytes, not by its extension

An extension allowlist misses carriers: extension-less executables (the
`.githooks/*` scripts), `.gitignore`, batch files. The guard decides by
content: a NUL within the first 8000 bytes means binary. Extension plays no
part.

## 6. Declaring a canon does not convert blobs

`git ls-files --eol` shows index (`i/`), working copy (`w/`) and attribute
(`attr/`) endings per file. A declaration changes the attribute column; it does
not rewrite what is already in the index. The canon and the stored bytes are
separate questions.

## 7. Editing a carrier can flip its working copy, and `git diff` will not show it

A writer that translates line endings leaves the working copy in the wrong
canon while the index keeps the right bytes. Two guards then read differently:
`git diff` is EMPTY and the working-copy guard is RED.

```sh
git ls-files --eol -- <path>
# i/lf    w/crlf  attr/text eol=lf      <- the divergence, in one line
```

Python's `Path.write_text()` translates `\n` to CRLF on Windows. Read the canon
first (`git ls-files --eol`), then write BYTES with that ending (`write_bytes`),
never through a translating writer.

The remedy is a rewrite of the WORKING COPY alone and is content-neutral: the
index blob does not move (check `git rev-parse :<path>` before and after). Do
not `git checkout --` (it restores from the index and takes uncommitted work
with it), and do not `git add` a carrier whose diff is empty just to silence the
red: the red is the working copy's.

## Checklist before committing a change to `.gitattributes`

1. Every rule intended for one depth has a leading slash; every rule intended
   for all depths says so in its comment.
2. Every `-text` exclusion is written after the zone it carves out of.
3. No new rule can match a path that already carries `-text`
   (`git check-attr text -- <every -text path>` returns `unset`).
4. The guard is re-run from a fresh clone, not only from the working tree.
5. After editing any declared carrier, re-read `git ls-files --eol` for the
   paths you touched: `w/` must equal the declared `eol`.

## Commands that answer the questions this guide asks

```sh
git check-attr text eol -- <path>     # what canon a path has, and from which rule
git ls-files --eol                    # index vs working-copy endings, every tracked file
git ls-files --eol | grep 'attr/-text' # every -text carrier, for checklist item 3
```
