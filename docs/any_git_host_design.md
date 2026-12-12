# Design: a wiki on any git host

- **Status:** proposed, for the owner to check before any code (issue #252)
- **Wiki design:** [structural_llm_wiki_design.md](structural_llm_wiki_design.md) §5.2 (review model), §4.7 (source policy), §10 (the plugin and the package)
- **Builds on:** #245 (`publish pr` runs `wiki-check`), #249 (`publish sync`), #253 (nothing installed or fetched without asking)

## 1. Problem

A wiki is a git repository, and most of a run is plain git: `publish start`, `commit` and `sync` branch, commit, merge and push. The rest assumes one host:
- `publish pr` opens a pull request with that host's CLI, and updates its description;
- `resume` reads the posted description back;
- `init` writes that host's CI workflows;
- `release` publishes to that host's releases, gated on its check runs;
- `doctor` recommends that host's CLI on every wiki, and `init` asks the owner to sign in to it.

A wiki on another host, or on a company's own git system, can save sources and write narratives. It can't post its review, check it, or cut a release. And its owner is asked to install and sign in to a tool their host doesn't use.

The skill can't know every host, least of all internal ones. So it shouldn't know any host by name.

## 2. Decisions

1. **A review system is assumed, and can be turned off.** By default a wiki has one, where a run posts its work for the owner to review. An owner who doesn't want reviews posted turns them off (decision 3), and the run's description stays in git history instead.
2. **The scripts do what's the same on every host.** `publish pr`:
   - runs `wiki-check --fix`;
   - runs the checks (decision 5);
   - pushes the branch;
   - writes the review's title and description to a file.

   No script names a host. Today's built-in CLI calls go.
3. **The owner says how reviews are posted, during `init`.** First the agent works out the review system from the remote's URL, the tools already installed and signed in, and the wiki's `AGENTS.md`. Then it asks, suggesting an answer: "`<tool>` is signed in for this remote; post reviews with `<tool> <create command>`?"
   - The owner confirms, gives their own command, or turns reviews off. The answer is saved in `Config.toml`:

     ```toml
     [review]
     publish = "<tool> create --head {branch} --title {title} --body-file {body}"
     ```

   - **One command.** A review is posted once, at the end of a run (#244), and `publish pr` runs `publish` and prints the link it gives. A rework pushes new commits, which the review shows, and each step's report is already in its commit message, so nothing ever updates a posted review. Arguments are passed as a list, never through a shell.
   - **Reviews can be turned off** (`enabled = false`). Then `publish pr` posts nothing. It puts the review's description (the checklist, its boxes left unticked, then the decisions and each step's report) in the message of a final commit on the branch, and pushes it. The description lives in git history, and the checklist waits there for whoever reviews the branch.
   - The agent never saves a command on its own.
4. **No tool is suggested before the review system is known.** `doctor` stops recommending any host's CLI. Once `init` knows the review system:
   - if its tool is installed but not signed in, the owner signs in themselves (`! <tool> <sign-in>`);
   - if it's missing, the agent shows its install command and runs it only on a yes (#253);
   - if the owner would rather not install it, runs push and hand off.
5. **Checks run before posting unless CI runs them.** `sllmwiki ci` runs every check the wiki's CI would:
   - `wiki-check`;
   - `narrative-format` on what changed;
   - the book build when a release is configured.

   `init` asks whether CI runs the checks on every review, and a yes saves `checks = "auto"`. Without it, `publish pr` runs `sllmwiki ci` first, and a failure stops the post. Where CI exists, it calls the same command, so there is one set of checks everywhere. The review checklist's boxes are the reviewer's to tick; without a CI gate, the description says nothing enforces them.
6. **When a run can't post, it hands off.** A run doesn't pause. With no `[review]` yet, or a `publish` command that fails, `publish pr` pushes the branch and prints a hand-off: the review wasn't posted, why, the branch, title and description file, and how to fix it (rerun `init`). A short `SKILL.md` rule says to pass that to the owner and never to invent a command. `sllmwiki publish pr --link <url>` records a review the owner posted by hand, so the hand-off and the run's summary point at it.
7. **`resume` rebuilds a run from its commits.** Each step's report is already in its commit message, so no run ever reads a review back from a host.
8. **Releases work the same way.** `release` builds the book and tags the commit anywhere. Publishing the files is a `[release]` command that `init` asks for, or the same hand-off. A release is still created only on the owner's yes (#253).
9. **Existing wikis are asked on their next `init` rerun.** `init` already asks only about settings added since its last run, so `[review]`, `checks` and `[release]` show up as new ones. Until then, their runs push and hand off.

## 3. What stays

- **Credentials stay with the host's own tool,** signed in by the owner. Neither the scripts nor the agent ask for, type or store a token.
- **Scripts stay standard library only.**
- **The source policy** reads visibility from the host's own signed-in tool, else `Config.toml` (#253). It only needs that tool named, which `[review]` gives.
- **The plugin's own distribution** (its marketplace, and the actions fetched from this repository) is unchanged. This design is about where a wiki lives.

## 4. Checks

- **Unit tests** run `[review]` and `[release]` commands as fake commands on PATH:
  - placeholders filled and passed as a list;
  - `publish` run once, and its link printed;
  - with `enabled = false`, nothing posted, and the description with its unticked checklist in a final commit;
  - a failing command handed off, with the branch still pushed;
  - `--link`.
- **Further unit tests:**
  - `resume` rebuilds a run's summaries from its commits alone;
  - `sllmwiki ci` runs before posting only without `checks = "auto"`, and its failure stops the post;
  - `init --ask` lists the new settings on a rerun;
  - no script names a host: a test greps the package for host names outside comments.
- **Evals:**
  - `init-new` answers the two questions;
  - a run with `[review]` set posts through a stand-in command;
  - a run without it hands off, and the agent reports the hand-off and invents no command.

## 5. For the owner to weigh

- **One more question in `init`.** The agent's suggestion keeps it to a yes for most owners.
- **An existing wiki's first run after updating** hands off instead of posting, until `init` is rerun. Rerunning `init` is already the step after a plugin update, and the hand-off says so.
- **A command for a tool we've never seen can't be unit-tested.** The owner's answer, the hand-off and the `--link` record keep it visible.
- **Rendering on an unknown host** is unchecked: the markdown rules are verified for GitHub, Obsidian, mdBook and Sphinx only. The docs will say so.

## 6. Plan, one pull request each

1. **This proposal.**
2. **Posting the review:** `[review]`, the hand-off, `--link`, `init`'s questions, decision 4 for `doctor` and `init`, the `SKILL.md` rule, and `resume` from commits.
3. **`sllmwiki ci`:** checks before posting unless `checks = "auto"`; the current workflows rebuilt on it.
4. **Releases on any host:** `[release]`.
5. **Smaller changes:**
   - index links from a URL template, or relative;
   - "username" in annotations;
   - CODEOWNERS from the common places.
