# Future integration guide

Updated2026-11-29, Asia/Dhaka. **Design/preparation only. No original website, proxy,
account, schema, service or sidebar has been changed.** Phase10 does not authorize integration.
Current readiness and limitations: [LIMITATIONS](LIMITATIONS.md). Local deployment:
[DEPLOYMENT](DEPLOYMENT.md). Tested evidence: [TEST_RESULTS](TEST_RESULTS.md).

## Current boundaries

Monitoring owns React/TypeScript/Vite, Flask/Waitress, its own mode-bound SQLite and
session keys. Default origin http://127.0.0.1:8091. It is an independent origin-root SPA,
not a drop-in original website component. Original portal is static HTML/JS served by
Flask: controller/portal_static/index.html has nav#navigation, hash links/data-page
(dashboard,remote-recovery,pi-metrics); portal.js calls original /api. Do not replace
that navigation/hash router or point its API helper at monitoring. Main project read-only.

The monitoring SPA uses BrowserRouter at /, root /assets URLs and absolute
/api/monitoring/v1 request/export paths. Vite base alone cannot make /monitoring work.
No shared cookie/session secret, imported original modules, global app-admin or SSO exists.
CSP frame-ancestors 'none' currently blocks embedding. Host accepts only localhost,
loopback and explicitly configured loopback bind; Forwarded headers are not trusted.

## Safest first integration (future authorized work)

1. Obtain a separate assignment permitting a narrow original website change; capture
   original state/rollback artifact and choose permitted users and origin.
2. Add a new optional link inside original nav#navigation, without data-page routing
   interception. Label Monitoring; keep existing dashboard/recovery links unchanged.
3. Target the independent monitoring URL in a separate tab with rel=noopener noreferrer.
   Continue independent monitoring login/grants. Never put a bearer token in href.
4. Validate local/remote access:127.0.0.1 in a remote user's browser means **their own
   computer**, not the controller. This option is local-laptop-only until an explicitly
   authorized authenticated TLS proxy/network access plan exists.
5. Gate the link and server/proxy route using the future host-side feature flag below.
   Check students/admins separately; no private source access merely from showing a link.

This sequence is proposed, not an installed link or proxy configuration.

## Route or embed options (not implemented)

| Option | Required future changes | Acceptance gate |
|---|---|---|
| Separate local origin | Optional sidebar link only, independent auth | Local browser reaches own controller; no token/session sharing |
| Dedicated secured origin | Explicit TLS/auth reverse proxy/network authorization, appropriate backend Host, secure cookies | End-to-end owner/admin policies, CORS/CSRF/origin checks, no demo exposure |
| Same-site /monitoring prefix | Vite base + BrowserRouter basename + asset serving/SPA fallback + every API/download URL + cookie path/proxy rewriting | Deep links/reload/assets/exports/errors work; no original /api route collision |
| iframe | Explicit allowed ancestor origin, compatible authentication and framing policy, isolated messaging | Clickjacking protection retained, no token in URL/postMessage wildcard, owner scope verified |
| Shared React components | Build/package isolation and CSS scope plus host router/auth APIs | No duplicate root/router/global CSS or mode/provenance leak |

For a future prefix mount, audit frontend/src/main.tsx,api.ts,live/types.ts,research/shared.tsx,
all fetch/export links, vite.config.ts and backend asset/cookie/API configuration. Prefer
one validated base-path helper. Keep /api/monitoring/v1 explicitly namespaced and route it
before original /api catchalls. Configure proxy backend Host as the approved loopback
origin; never accept arbitrary public Host/X-Forwarded-Host to make routing work. This
checkout has no trusted proxy or prefix middleware. A prefix-only Vite rebuild is insufficient.

For an iframe, do not simply remove frame-ancestors. Decide exact parent origin and add
that origin only after auth/CSRF/session tests. A login failure must remain inaccessible,
not fall back to Demo administrator. No embedding is currently integration-ready.

References: [Vite public base path](https://vite.dev/guide/build#public-base-path),
[BrowserRouter basename](https://reactrouter.com/api/declarative-routers/BrowserRouter),
[Flask security/configuration](https://flask.palletsprojects.com/en/stable/config/).
These explain future mechanisms; source/test evidence remains authoritative for this app.

## Authentication connection (future, currently independent)

- Choose an authenticated gateway/BFF or trusted short-lived owner-grant issuer in a
  separate integration task. Verify original user identity server-side; do not accept
  owner/role from query/body/header supplied by an untrusted browser.
- Map student -> exact existing owner; deny unmapped owners and cross-owner IDs before
  counts/children/artifacts/exports. Dataset shared-reader ACL requires explicit design;
  current snapshot adapter conservatively owner-only.
- Keep infrastructure admin permission distinct from application owner. Current Phase8
  admin/student tokens grant node/NFS details or aggregate capacity only; neither grants
  private jobs/cache. Phase9 expiring owner tokens grant only their owned application
  snapshots, with no global admin bypass.
- Do not reuse original session.key/accounts/admin files, copy passwords, add an original
  auth API or pass original session cookies into monitoring. Existing tokens stay out
  of URLs, browser storage, bundles, logs and screenshots; UI holds infra token in memory.
- Define session lifetime, token issuance/revocation, audience, role changes/logout,
  CSRF and audit before any shared login is claimed. Current operator-grant config changes
  need monitoring-only restart; expiry is checked per request. No SSO endpoint exists.
- Preserve separate demo/live/hybrid origins. Passwordless demo role selector must never
  become a public production administrator. Do not expose simulated endpoints as real data.

## API access and feature flag

Current API is same-origin /api/monitoring/v1. Public health/capabilities expose only safe
service/configuration information. Demo session/CSRF, Phase8 independent infrastructure
bearer, and Phase9 owner bearer are separate policies. No wildcard CORS, arbitrary source
URL/path/SQL, external power command, or browser-controlled source mode. See API_CONTRACT.

Proposed **host-side** flag MONITORING_NAV_ENABLED=false is an example integration flag,
not a currently recognized monitoring environment variable. In a future implementation:

- Default false hides the link and denies the corresponding host/proxy integration route.
- Enabling requires explicit deployment/config authorization, scoped auth, verified source
  configuration and readiness checks. A frontend-only hidden link is not access control.
- Disabling hides/denies integration immediately; optional independent monitor stop affects
  only its owned process. Do not delete DB/history, change original jobs or power nodes.

Current supported source disable:omit MONITORING_SOURCES and
MONITORING_APPLICATION_SOURCES, or set application profile enabled=false; restart only
monitoring to apply. Demo ignores both automatically. API integration_enabled capability
is false because no integration is installed; it is not a configurable remote toggle.

## History preservation and rollback

Back up only recognized monitoring SQLite using backup_monitoring.py as documented in
DEPLOYMENT. Preserve mode/config plus required private operator grants separately. Never
include original DBs, session secrets, tensor payloads or arbitrary job directories.
Live120point histories are process memory and **cannot be preserved by SQLite backup**.
Persistent live samples/retention/downsampling need a new monitoring-only migration and
separate implementation/tests; no disk telemetry collector is hidden in Phase10.

Future integration rollback order:

1. Disable host-side flag and its new proxy/embedding route; restore the prior sidebar/
   proxy artifact from the separately authorized integration checkpoint.
2. Revoke integration-specific grants; clear browser token/session state. Do not rotate
   unrelated original accounts or change original job/cache/NFS state.
3. Keep standalone monitoring reachable on its original approved loopback port, or stop
   only its owned process using documented lifecycle. Preserve monitoring var/history.
4. If monitoring release rollback is needed, use the prior monitoring artifact and a
   **new path** containing a verified same-mode backup; no downgrade/repair of unknown
   schemas and no overwrite of existing DB/history. Verify health/auth/data afterward.

## Integration acceptance checklist (not yet run)

- [ ] Explicit authorization for original sidebar/proxy/auth changes and rollback artifacts.
- [ ] Correct local/remote network/TLS origin and Host; no public passwordless demo.
- [ ] Chosen route/base path/iframe behavior tested across deep links/assets/downloads.
- [ ] Student/admin/owner/logout/expiry/revocation/CSRF negative cases pass end-to-end.
- [ ] Real source/epoch/namespace/backup coherence and required instrumentation verified.
- [ ] Monitoring-only backup/restart/history limits and rollback demonstrated in staging.
- [ ] Provenance and all incomplete feature labels remain visible.

No items above imply permission to carry them out now.


## Resumed Phase6 follow-up — 2026-11-29

/recovery and /power now share functional demo recovery/power observations; /alerts is a
new functional demo-admin workspace. Rule/action writes remain CSRF-protected own-DB
simulation only; live/hybrid views disable them and withhold simulated data. No real
control transport, alert collector, external notification service or original auth link.
Include /alerts in any future explicitly authorized base-path/navigation tests. The
feature readiness table now reflects complete demo Phase6; all integration gates remain.
