# Contribution Terminal and Contact Dock

Local dark/light SVG artwork matching the Matrix Glass Terminal profile. Contact Dock also has a dedicated mobile layout. Its Email and GitHub buttons are separate image links in the root README, so the entire buttons remain clickable without relying on SVG-internal anchors.

## Contribution Terminal

The existing [Platane/snk](https://github.com/Platane/snk) workflow supplies the real contribution calendar and snake path. `scripts/generate_footer.py` wraps that SVG with a static terminal frame, changes the palette to emerald–teal, and removes only the bottom progress strip (`u` rectangles). Contribution cell and snake keyframes are retained. Reduced-motion preferences stop snake and cell animations where supported by the image renderer.

The daily snake workflow regenerates both terminal themes, commits only their files to main, and also publishes copies to the existing output branch. Repository policy may restrict bot pushes. The README uses local terminal files so its initial display does not depend on newly created output-branch URLs.

## Contact Dock

The dock and buttons are static, use vector paths rather than emoji, and make no external requests. Surabaya, location preferences, email, and GitHub destination remain the existing profile details. The mobile dock wraps the location line, and the independent buttons can wrap naturally in the README.

To regenerate all footer artwork from a previously generated snake:

`python scripts/generate_footer.py --snake <snake.svg> --output assets/footer --contacts`

For a scheduled snake-only refresh omit `--contacts`. Run offline tests using `python -m unittest discover -s scripts -p 'test_*.py'`.

Animated SVG playback and image caching on GitHub must be checked after publishing; local browser validation does not guarantee the published renderer behaves identically.
