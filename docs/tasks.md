# Tasks

Keep this short and current. Delete finished work you don't need a
record of - this is a working list, not an audit log.

## Now

- [ ] ...

## Next

- [ ] Optional: end-to-end live fetch against real Azure with a
      dedicated read-only test identity.
- [ ] Add export/reporting view for filtered results - useful for
      audit handoff.

## Done

- [x] Added an end-to-end test of the Docker Compose deployment (browser
      CSV upload, live fetch against a fake network, teardown).
- [x] Added GitHub Actions CI (read-only token, no secrets): runs `pytest`
      and a gitleaks secret scan on every pull request and push to `main`.
- [x] Keep assignments with missing subscription, role, or principal-type
      values visible and filterable as `Unknown`, with offline dashboard
      regression tests (issue #5).
- [x] Fixed a `KeyError` crash when an uploaded CSV is missing
      `Subscription`/`RoleDefinitionName`/`ObjectType`/`ObjectId` -
      now shows an actionable error and stops instead of crashing
      mid-render; a missing `Scope` (optional) now degrades to
      `Resource Name = "Unknown"` instead of crashing three sections
      later (2026-09-15)
- [x] Fixed the Roles filter silently showing all roles when every
      role was deselected, inconsistent with how the Subscriptions
      and Principal Types filters behave (2026-09-15)
- [x] Fixed a broken README link pointing at an absolute local
      filesystem path instead of a relative one (2026-09-15)
- [x] De-bloated `docs/project-spec.md`/`docs/architecture.md` to a
      lightweight format (2026-09-15)
