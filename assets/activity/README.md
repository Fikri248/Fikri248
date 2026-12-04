# Matrix Pulse Activity

Self-contained dark/light SVGs with terminal headers, vector icons, inset metric compartments, Matrix edge texture, slow decorative scanlines, a streak pulse, and a reduced-motion fallback. The segmented streak ring is decorative, not a progress gauge. The README keeps the existing contribution snake below these cards. No JavaScript, fonts, or remote images are embedded in the SVGs.

## Layout and motion

The README loads a single 860px-wide overview SVG containing two 422px vector panels with a 16px gap. This keeps GitHub Stats and Top Languages aligned instead of letting separate inline images wrap. Below 600px, a dedicated 422px-wide overview stacks the same panels. Each embedded panel has namespaced definition IDs.

A moving rim highlight and softly pulsing terminal dots provide recurring decorative motion. Language bars reveal once on load and then retain their true proportions. Reduced motion disables all effects and shows the final bar widths. Numeric values never count up or pulse.

## Data and scope

- `snapshot.json` stores public GitHub data and the actual UTC fetch timestamp.
- `data.md` provides accessible metric, language-byte, and daily contribution tables.
- The GitHub Stats card shows owned public repositories (excluding forks), active contribution days in the trailing 365 UTC dates, and the number of distinct detected languages across those repositories. Stars and followers are not displayed on the card.
- Language percentages use aggregate code bytes, not skill level or time spent. The five largest languages are direct-labeled; the remainder is grouped as Other. All bars use one emerald magnitude color.
- Contributions, active days, and streaks cover the trailing 365 UTC dates. Longest streak is not a lifetime record. A zero on the current UTC day preserves a streak ending yesterday.
- Scheduled snapshots are not real-time. The fetch timestamp is retained in the SVG description and data files, but not shown on the cards. Network failures fail generation rather than silently displaying fabricated zeros.

## Refresh

`python scripts/generate_activity.py --username <GitHub username>` fetches public data. In Actions, the built-in `GITHUB_TOKEN` queries the contribution calendar through GraphQL. Without a token, the generator reads GitHub's public contribution calendar HTML and validates date coverage and counts. The local environment does not need any stored credentials.

`python scripts/generate_activity.py --username <GitHub username> --from-snapshot` rebuilds the artwork offline.

The `Update Matrix Pulse Activity` workflow runs daily at 00:20 UTC, manually, or when its generator/workflow changes on main. It commits only `assets/activity` to main using the Actions bot. The workflow will not be active until committed and pushed; repository policy may restrict bot pushes.

Run offline tests with `python -m unittest discover -s scripts -p 'test_*.py'`.

Animations are decorative CSS inside SVGs and have a static first frame. Reduced-motion preferences disable them where supported by the image renderer. GitHub image handling may cache snapshots or affect playback; verify the published README after pushing. A mobile-specific streak SVG avoids shrinking three columns into unreadable text.
