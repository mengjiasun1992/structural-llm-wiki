# release: a release of the wiki, with its book attached

A release is a dated snapshot of the wiki: a tag, its notes, and the book the wiki's CI builds from it, on the wiki's own host. A release changes no file in the wiki and isn't a pull request. `sllmwiki release` does every mechanical step; you review the notes and report.

## A preview

When the owner asks for a preview, run the wiki's book build in its CI on the branch to preview, pushed first, with the host's own tool, and reply with the run's link and its files. Nothing is released. Stop there.

## A release

1. Run `sllmwiki release plan`. When it refuses:
   - **The default branch's checks fail:** name them, and stop. Release anyway (`sllmwiki release plan --anyway`) only when the owner said so, in this request or in reply.
   - **No remote:** say so, and stop.
2. Review the notes it drafted, in `.git/sllmwiki/release/notes.md`. They come from the manifests, so the facts are right. Read them as the release page's reader will: fix wording that is unclear or isn't in the wiki's language, and keep them short. Add nothing the notes' lists and the wiki don't support. Edit the file in place.
3. When no book format is on, the release has notes and no files: say so, and say how to turn one on (a `Config.toml` change, in a pull request). Release only if the owner still wants it.
4. Show the owner the version, the files and the notes, and say a published release can't be changed. Run `sllmwiki release create` only on their yes, in this request or in reply. When it says the release wasn't created, pass on why and what it says to do; never create it with a command of your own.
5. The wiki's CI builds the book from the release. Follow it with the host's own tool when there is one, then reply with the version, the release's link, each file with its size, and the notes' Known issues, if any. If the build failed, say what failed and link the run; if you can't follow it, say where the files will appear.

Never delete or edit a published release, and never move its tag; a fix is the next release.
