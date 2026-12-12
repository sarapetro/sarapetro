# The Contribution Constellation

`scripts/generate_constellation.py` fetches **only** GitHub's GraphQL contribution calendar. Each positive day in the inclusive trailing 12 calendar months is one star; its contribution count controls size and brightness. Faint dust and passing meteors are decorative. Totals are checked against the daily counts before anything is written.

The SVG is self-contained, uses the profile's `#100819`, pink, lavender and Arial identity, and scales with README width. It contains no JavaScript, external fonts, tracking or remote assets. CSS twinkling and shooting stars stop for `prefers-reduced-motion`. Each day has a date/count title, and the whole image includes an accessible summary. Date hashes fix positions across daily updates; a star only disappears when its day leaves the 12-month window.

## Automatic updates

The **Contribution Constellation** workflow runs daily at **05:23 UTC**, manually through **Actions → Contribution Constellation → Run workflow**, and when its source or workflow changes. Scheduled runs can be delayed by GitHub. GitHub may disable scheduled workflows in inactive public repositories after 60 days; re-enable the workflow in Actions if necessary.

No secret normally needs configuring. The workflow supplies GitHub's automatically generated `GITHUB_TOKEN`, with `contents: write` so it can commit the SVG. It never prints tokens, stores raw responses, or installs dependencies. It commits only if SVG bytes changed. A failed API call, invalid response, or failed render leaves the last successful SVG in place and fails the workflow visibly. Atomic replacement protects against partial writes.

If GitHub blocks the bot's push, open **Settings → Actions → General → Workflow permissions**, select **Read and write permissions**, and save. A branch protection rule may also need to permit this workflow's bot updates. Do not disable branch protection broadly.

### Optional personal token

Public contributions work with the built-in token. If GitHub rejects the user query or you intentionally want your private contribution counts included, create a token for your own account with the minimum access to the relevant data. Private contributions must also be enabled in your GitHub profile's contribution settings. The SVG exposes only day counts, never private repository names or contents.

Store the token at **sarapetro/sarapetro → Settings → Secrets and variables → Actions → New repository secret**, named **`GH_CONTRIBUTIONS_TOKEN`**. The workflow prefers that secret for the read-only GraphQL query; the built-in token still performs the commit. Never paste the token into the script, README, issues or workflow file. If using a classic token to read private contributions, GitHub requires the `repo` scope; use a short expiration and only enable this optional path if you want those private counts public.

## Local execution and validation

Python 3.10+ and its standard library are sufficient:

```sh
python3 -m unittest discover -s tests -v
# Supply GH_TOKEN through your environment, never as a command-line argument.
python3 scripts/generate_constellation.py --user sarapetro
```

Tests use clearly labeled synthetic calendars only in memory. They never publish test statistics. The committed visualization must always be generated from the live authenticated GraphQL response. Running twice with the same response and UTC date produces identical bytes and preserves the file timestamp. The displayed date range is data context, not a volatile generation timestamp.
