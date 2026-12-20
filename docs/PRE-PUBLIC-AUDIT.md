# Pre-public audit

Structural checks of published text. Not legal advice. Not an official version.

Queue 15 asked for a privacy, secret and hygiene audit of the tracked files, the built site and the git history before the repository goes public. It also said to stop if the history holds a secret, or sensitive data that cannot be removed. This note records that audit. It ran on 20 December 2026 on `claude/pilot-real-data`, starting from 86bf61a with the clean-up below applied. It covered every branch on the remote: `claude/pilot-real-data`, `codex/astra-tooling`, `cursor/lean-nz-law-skeleton-7708` and `main`. The remote's pull-request refs point at the same commits, apart from the two merge previews GitHub makes.

The script is [review/public_audit.py](review/public_audit.py). It prints counts and file names only, never a matched value, so the audit wrote no credential, address or phone number anywhere. To run it again: `python3 docs/review/public_audit.py --site site`.

## Result

**Not clear to publish while the history stays as it is.** No credential appears in any file, in any earlier version of any file, or in any commit message. But every commit made on this Mac stores an author and committer address at the Mac's local network name (`<account>@<host>.local`), which names the computer's account and host. That was 205 of the 207 commits when the audit ran, and every commit since adds one. The address is part of each commit, and changing it changes the commit's hash, so only rewriting the history removes it. The brief said to stop in exactly that case. The repository therefore stays private. Nothing was merged, no gh-pages branch was pushed, and the repository's visibility and Pages settings were not changed.

## What was checked

| Check | Files at HEAD | Paths with a matching version, any branch | Commit messages |
|---|---:|---:|---:|
| Credentials, 12 patterns: Anthropic and OpenAI-style keys, GitHub and fine-grained GitHub tokens, AWS key ids, Slack tokens, private-key blocks, Google API keys, bearer tokens, API-key variables and headers with a value, password assignments | 0 | 0 | 0 |
| Phone numbers (New Zealand formats) | 0 | 0 | 0 |
| Email addresses other than the noreply attribution address | 1, which is not an address: the `user@host` part of a URL in a fetch test | the same 1 | 0 (all 126 found are the noreply attribution) |
| Home-folder paths (`/Users/…` or `/home/…`) | 1 (an Astra note) | 2 | 0 |
| Paths into the project's working folder outside the repository, written from `~` | 5 (all Astra's) | 27 | 0 |
| That working folder's name, anywhere | 20 | 40 | 0 |
| A Mac's `.local` network name | 0 | 0 | 0 |

A path counts once in the history column if any of its versions matched. The scan read all 2,369 blobs on all branches.

- **Downloaded legislation.** 12 XML files are tracked, 72,914 bytes in all; the largest is 46,291 bytes. They are the only XML paths ever added, and none has been removed. They are the synthetic, mutation and chain-mutation fixtures, Astra's parity, amend and recount fixtures, and one pruned excerpt of the Crimes Act 1961 (`tests/golden/pco/crimes-act-1961-excerpt.xml`). 25 paths have a version holding the root element or doctype of a whole act or regulation. They are those fixtures, the excerpt, and tests and review scripts that build small documents in memory. 74 paths have a version with any PCO markup: tests, fixtures, review notes that quote excerpts, and results. No downloaded corpus file was ever committed.
- **Commit metadata.** Of the 207 commits on all branches when the audit ran:
  - 205 name David Booth as author and committer, with the machine-local address;
  - 1 is by the Cursor Agent, with its own address;
  - 1 is the initial commit, by dj-booth with the GitHub noreply address, committed by GitHub.
- **Notes on how the work was run.** After the clean-up, only two of Astra's review notes still mention how the unattended runs were scheduled: docs/astra/REVIEW-CLAUDE-bb6f038.md (twice) and docs/astra/REVIEW-CLAUDE-fcf050a.md (once).
- **The site.** The 21 files of the site built from this branch at 7ea651c hold no credential, local path, address, phone number, XML, or notes on how the work was run. A rerun after these two commits found the same results, apart from the new commits and blobs.

## What the audit changed

- **Local paths.** In 21 of this branch's files, local paths became placeholders. The files are:
  - journals and notes;
  - review notes and scripts;
  - three tools' docstrings;
  - the command recorded in results/corpus/refusals.json.

  The placeholders are:

  | Placeholder | Stands for |
  |---|---|
  | `<corpus>` | the downloaded corpus |
  | `<pilot>` | the 25-document pilot |
  | `<scratch>` | scratch space |
  | `<djcopp-nz-law-lean>` | a checkout of the earlier project |
  | `<local>` | anything else |

  Each file that uses them says what they stand for.
- **Run notes.** The journals' mentions of how the unattended runs were scheduled and saved were reworded, for example "an automatic save".
- **Left as they are.** Three review scripts still default to the working folder under the home folder (`Path.home() / …`); that path names no account, and changing it would change how the scripts run. The paths in Astra's files were also left, because only Astra edits them.

## What is left before going public

1. **The commit address.** This is what blocks publishing. The owner's choices are:
   - Accept the address and publish the history as it is.
   - Rewrite every commit to the GitHub noreply address (for example with `git filter-repo --mailmap <file>`), then force-push every branch. The old commits stay reachable on GitHub through the pull requests until GitHub Support removes them. Pushing the rewritten history to a new repository avoids that.
   - Publish a new repository whose history starts from the current tree.

   A `.mailmap` file alone is not enough. It changes how `git log` displays an address, not what the commits store, and GitHub does not read it.
2. **Astra's files** (only Astra edits them):
   - docs/astra/RECOUNT.md holds a home-folder path that includes the account name, twice. No other file, in any version, contains the account name.
   - Other docs/astra notes hold or name the working folder:
     - paths into it: AMEND, MUTATION, PARITY and WORDING;
     - its name only: ASTRA7, ASTRA9, FULL, REVIEW-CLAUDE-bb6f038, REVIEW-CLAUDE-fcf050a and SUMMARY.
   - Five tests (tests/test_astra_amend.py, test_astra_parity.py, test_astra_recount.py, test_astra_review.py and test_astra_round4.py) and tools/mutation/run.py use the working folder as a default.
   - The two REVIEW-CLAUDE notes mention how the runs were scheduled.
   - tools/verify/site_check.py still expects a private preview: a noindex tag, exactly seven pages, and links only to the PCO or the site. It therefore fails on the public build by design.
3. **Earlier versions.** These would also go with a rewrite. Neither names this project's account or computer.
   - Earlier versions of 22 files hold paths into the working folder written from `~`.
   - An earlier version of results/astra/values-001.json holds a Windows path from a PCO drafting computer. The path was copied from a `sourceLocator` attribute in PCO's published XML.
4. **Check again.** Rerun `python3 docs/review/public_audit.py --site site` and the tests, then follow "Publishing (not done here)" in [EXPLORER.md](EXPLORER.md).
