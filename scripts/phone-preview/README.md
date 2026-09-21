# Phone review deployment

This wrapper serves the reviewed site at `0542b01d8f0871d127597b19898fe1ad1c3aa15c` on its own Cloudflare `workers.dev` origin. It does not deploy or merge the production site.

## Safety boundary

- Stage exactly `public-files.json` from immutable Git objects into an output directory outside the checkout.
- Keep all JavaScript, CSS, images and calendar bytes identical to the reviewed commit.
- Add preview/noindex markers to delivered HTML and point RSVP markup at the same-origin simulation endpoint.
- Enforce `connect-src 'self'` and `form-action 'self'` as response policy.
- Discard simulated RSVP bodies without reading, storing, emailing or forwarding them; reject every other write path.
- Run the Worker before assets and serve only allowlisted paths. Notes, tests, configuration, source documents and credentials are not static assets.
- Use only an `ASSETS` binding and a nonsecret source-SHA variable. No D1, KV, email binding, custom-domain route or secret.
- The URL is public but unlisted/noindex, not password-protected. No private data belongs in this bundle.

## Reproduce

From the repository root, with a current Node and Python:

```sh
node --test scripts/phone-preview/worker.test.mjs
python scripts/phone-preview/stage.py <outside-repository-output-directory>
python scripts/phone-preview/test-stage.py <outside-repository-output-directory>
npx --yes wrangler@4.115.0 deploy --dry-run --config <output-directory>/wrangler.json
```

A real `wrangler deploy` is a separately authorized external operation. Deploy only this named preview Worker; leave `main`, GitHub Pages, the production custom domain and the private checklist Worker untouched.

After deployment, require live HTTPS proof: exact asset hashes, preview/security headers, excluded-path 404s, mobile layout/routing, a simulated RSVP and unchanged production refs/assets. A dry-run or local unit test is not a live verification.
