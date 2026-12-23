# Isolated content protection fixture

This is a branch-only prototype. The only existing opt-ins are U02 and the Phase 4A
articles U01, U13 and U17 on the feature branch. No deployed page is changed. Do not expose the fixture
as public content.

Activation requires the site-wide `MASTER_ENABLED` switch, an explicit
`data-moon-content-protection="on"` page marker, and individual
`data-moon-protect="text"` markers on reviewed prose elements inside
`main`. Only paragraphs, spans and list items are accepted. A marked
element containing a link, control, editable area, nested opt-in or other
exemption is rejected; mark only separate narrative spans if needed.
Use `data-moon-protection-exempt` for references or other protected-from-
restriction regions. Embedded frames and named editor routes are exempt.
JavaScript sets the runtime activation markers; do not add them to source.

No content is hidden, rewritten or transmitted, and no keyboard shortcuts
or right-click menus are globally blocked. Native copy is cancelled only
when a nonempty selection includes eligible protected prose. A mixed
selection containing such prose is cancelled, while exempt text selected
on its own remains copyable. This is casual-copy deterrence only, not
security or a reliable barrier to automated extraction.

The central rollback is to set `MASTER_ENABLED = false` and reload. A
page-level rollback removes its opt-in marker. Without JavaScript the
selection CSS is inactive. Do not integrate into public pages until the
fixture checks and a separately authorised, source-preserving pilot pass.

Run from the repository root: `python tests/content-protection-check.py`.
The test uses a loopback HTTP server and Chromium through Playwright.
The branch-only workflow has read-only permissions and no deployment,
publishing or artifact-upload steps. It must not be merged as-is; remove
the fixture and branch-only workflow from any eventual public deployment.
The U02 checks run against the actual branch article and original HTML
reconstructed from verified source. The branch workflow exercises Chromium,
Firefox and WebKit; actual clipboard and Editor V2 checks run in Chromium.
Physical touch devices and screen readers require separate verification. Text-selection-dependent accessibility features can be
affected by any selection restriction.

Phase 4A adds 4 U01, 14 U13 and 5 U17 prose units. The U13 table, table
labels and note, U17 figure explanation, labels, embedded comparison and
resource links are deliberately unmarked. The batch suite independently
reconstructs each original Git blob, checks the original comparison asset,
and checks selective copy, rendering, table scrolling, comparison controls,
accessibility parity, editor editing/preview/undo and rollback. Run it with
`python tests/content-protection-batch-check.py`. The workflow also reruns
the unmodified Phase 2 and U02 checks.
