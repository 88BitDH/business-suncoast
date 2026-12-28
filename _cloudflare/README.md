# Suncoast business release pipeline

The live business website is served by the existing Cloudflare Worker
`suncoast-business-primary-20261227`. The GitHub Pages site remains the source build.
This pipeline never changes a zone, DNS record, redirect rule, email/lead Worker,
residential site, checkout, or booking integration. It uses version upload and
deployment API calls for the single named static Worker.

## What runs

- A pull request runs source and negative-path tests, with no deploy job or
  Cloudflare credential. Main pushes validate the exact GitHub Pages artifact.
- The official dynamic Pages workflow is identified by its verified workflow ID
  248483750, exact `main` head SHA, repository ID and successful conclusion.
  The artifact's GitHub-provided SHA-256 digest and size are checked before use.
- `public-files.json` is the explicit file allowlist. Each new public page,
  stylesheet, script or image must be added in the same reviewed commit. Unknown
  files and missing files fail closed. Known source-only files are ignored when
  validating a historical artifact and excluded from future Pages builds via
  `_config.yml`.
  The optional GitHub Pages `CNAME` metadata is accepted only when it matches
  the exact production domain and is never a published Cloudflare asset.
- The generated Worker derives its exact routing allowlist from the verified
  files. It retains the production HTTPS redirect, old ad-link aliases, and
  preview-only noindex/non-submitting policy.
- An opt-in release uploads a new version without changing triggers. A stage-only
  run never changes production. A release verifies main is still current and
  the previous version is still serving 100%, then switches to the new version.
  Read-only production smoke checks compare actual bytes, sitemap, robots,
  redirects and non-public path denial. HTML may contain a single Cloudflare
  JavaScript Detections script inserted immediately before `</body>`. The
  validator accepts only the exact reviewed wrapper with constrained dynamic
  values and exact matching asset bytes everywhere else. Unknown changes,
  extra scripts and mismatched non-HTML assets fail closed. The script remains
  in the visitor response; no bot/security setting changes. No form submission
  or Ads script is run.
  It restores the previous version if its own new version fails verified checks.
  If another deployment intervenes it stops instead of overwriting it.

## One-time setup (owner approval required)

1. Review and merge the draft PR. On main the validation job should run;
   the deployment job stays disabled for ordinary pushes by default.
2. In GitHub **Settings → Environments**, create `cloudflare-production`.
   Restrict deployment branches to `main` only and configure required reviewers
   for initial release validation (use the account's supported protection
   rules). Do not put the credential in the workflow or an issue/PR.
3. In the environment, create variable `CLOUDFLARE_ACCOUNT_ID` with the existing
   Cloudflare account ID and secret `CLOUDFLARE_API_TOKEN` using a dedicated,
   revocable token scoped to the specific account and Workers Scripts Edit/Write.
   No Zone, DNS, billing, API token management, or account admin permission
   should be granted. The current asset-upload-session endpoint requires
   account-level Workers Scripts Write or Workers Admin, so this credential
   may edit other Workers in that account; it is not a true single-Worker
   authorization. Obtain the account owner's explicit approval before granting
   it, or use a separately reviewed Cloudflare-managed integration.
4. In **Actions → Suncoast Cloudflare business release**, run the workflow on
   main with mode `validate` (no credential needed), then with `stage`. Confirm
   the uploaded version and that the previous active version is unchanged.
5. Authorize one `release` on main. Check its log and website. A successful run
   reports the prior version and smoke check result; no lead is submitted.
6. Set the repository variable `CLOUDFLARE_RELEASE_ENABLED` to exactly `true`
   to authorize automatic releases of validated main commits. Remove or set
   it to `false` to pause automatic releases; manual validate/stage/release
   stays available with the protected environment. Only remove manual reviewer
   gates after owner approval of unattended releases.

If an exact-commit Pages run does not succeed or its artifact has expired,
the validation stops without altering production. Trigger a new Pages build
for main, then rerun the release. GitHub Pages may report the dynamic build
after a short delay, so the pipeline waits up to eight minutes.

## Secure token rotation from Windows PowerShell or Command Prompt

Use the official GitHub CLI (authenticated as the repository owner). This
command prompts privately for the value, encrypts it and stores it in the
protected environment; do not put the value on the command line or in a file.

```powershell
gh auth status
gh secret set CLOUDFLARE_API_TOKEN --repo 88BitDH/business-suncoast --env cloudflare-production
gh secret list --repo 88BitDH/business-suncoast --env cloudflare-production
```

Only rotate an existing credential when necessary and verify by stage-only run.

## Rollback

The workflow attempts immediate rollback only when its own new version is the
active 100% version. If it cannot confirm the deployment or rollback, inspect
Cloudflare deployment history and restore the prior known-good production version
manually. Do not deploy the initial preview-only version to the live apex.
Keep the existing legacy continuity site active. No payment/book or API routes
should be changed during a static content release.

## Local verification

Use Python 3 and Node 20+ (no deployment credential needed):

```sh
python3 -m unittest discover -s _cloudflare -p test_pipeline.py
node --test tests/business-pricing.test.js security/email-reveal/production.test.mjs
# To verify a downloaded Pages artifact offline:
python3 _cloudflare/prepare.py --archive /path/to/github-pages.zip \
  --digest sha256:YOUR_VERIFIED_DIGEST --commit EXACT_MAIN_COMMIT_SHA
node --test _cloudflare/worker.test.mjs
```

The deployment action is a custom standard-library Python client using official
GitHub and Cloudflare APIs; no third-party dependencies or unpinned marketplace
actions are installed. GitHub's checkout action is pinned to its v5.0.0 commit.
