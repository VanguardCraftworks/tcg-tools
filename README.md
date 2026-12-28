# TCG Tools

Free tools for trading card collectors.

## Pages

- `index.html`: home page, one tile per game (styles in `site.css`)
- `magic/`: coming soon page (`one-piece/` now redirects to the builder)
- `dividers/`: the builder

## Set Divider Builder

Pick the sets you need and download one letter-size PDF with only those dividers, in portrait or landscape. Everything runs in the browser.

### Adding a game

1. Add a folder at `dividers/games/<id>/` with:
   - `sets.json`: a list of `{id, name, code, series, year, total}`
   - `img/<set>-up.webp` and `img/<set>-side.webp`: previews
   - `pdf/<set>.pdf`: page 1 portrait (2.5 x 4.25 in), page 2 landscape (3.5 x 3.25 in)
   - Optional: sets with the same `group` share one tile that opens a picker. Each also needs a `note`; the first one is the general divider.
2. Add a line to `dividers/games.json`. The game picker appears once there are two games.
3. Point the game's tile on the home page to `dividers/?game=<id>`, and turn its coming soon page into a redirect.

Unofficial fan project. Game names, logos and symbols belong to their owners. No affiliation or endorsement is implied. PDFs are made with [pdf-lib](https://pdf-lib.js.org) (MIT).

After changing `site.css`, change the `?v=` on its link in the two pages that use it, so browsers fetch the new copy.
