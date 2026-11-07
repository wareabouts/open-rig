# Issue tracker: GitHub

Issues and specs live at https://github.com/wareabouts/open-rig/issues. Use the `gh` CLI with `--repo wareabouts/open-rig`.

- Create: `gh issue create --repo wareabouts/open-rig --title "..." --body-file /path/to/body.md`.
- Read: `gh issue view NUMBER --repo wareabouts/open-rig --json number,title,body,labels,comments`.
- List: `gh issue list --repo wareabouts/open-rig --state open --json number,title,labels,assignees`.
- Comment: `gh issue comment NUMBER --repo wareabouts/open-rig --body-file /path/to/comment.md`.
- Labels: `gh issue edit NUMBER --repo wareabouts/open-rig --add-label LABEL` or `--remove-label LABEL`.
- Close: `gh issue close NUMBER --repo wareabouts/open-rig` after recording the outcome and validation.

When a skill says publish to the issue tracker, create a GitHub issue. When it says fetch a ticket, read the issue and its comments.

PRs as a request surface: no.

Link tickets to the relevant tier in `docs/ROADMAP.md`. A tier is priority/dependency grouping, not triage status. Preserve settled choices in `docs/DECISIONS.md`; GitHub discussions do not replace the decision log. Promote accepted local feedback into an issue or versioned roadmap entry.

For wayfinding, use a map issue with Notes / Decisions-so-far / Fog and a task list of child issues. Children identify their parent and type: research, prototype, grilling or task. Record `Blocked by: #NUMBER` for dependencies. Choose the first open, unassigned child in map order whose blockers are closed. Claim it by assigning the driving developer. Resolve it with an answer comment, close it, and add a linked conclusion to the map.
