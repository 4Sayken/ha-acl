# Changelog

All notable changes to HA-ACL are listed here.

## [0.1.0] - 2026-12-17

### Added

- First release.
- An admin-only **HA-ACL** page in the sidebar, with **Users** and **Groups** tabs.
  Every dashboard and sidebar page has an on/off switch per user and per group.
- **Groups**: make your own (for example Kids, Guests, Tablets) and tick who's in each.
  If a user is in several groups, an item is on if any of their groups has it on.
- **Default**: the setting for users who aren't in any group, and the starting point
  for every group.
- A user's own switch overrides their groups. **Use group setting** puts it back.
- Blocked pages are removed from the user's sidebar, typing their address goes to
  the user's default page instead, and a blocked dashboard's cards won't load.
- Everything in the sidebar when HA-ACL is installed starts allowed. Dashboards and
  pages added later start blocked until you switch them on.
- Changes apply straight away, including to browsers that are already open.
- Administrators always see everything.
