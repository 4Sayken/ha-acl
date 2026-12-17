<p align="center">
  <img src="images/icon.png" alt="HA-ACL" width="140">
</p>

<h1 align="center">HA-ACL</h1>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=4Sayken&repository=ha-acl&category=integration"><img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5" alt="Marketplace: Custom"></a>
  <a href="https://github.com/4Sayken/ha-acl/releases"><img src="https://img.shields.io/github/v/release/4Sayken/ha-acl" alt="Release"></a>
  <a href="https://github.com/4Sayken/ha-acl/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/4Sayken/ha-acl/validate.yml?branch=main&label=validation" alt="Validation"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/4Sayken/ha-acl" alt="License"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2025.3%2B-41BDF5" alt="Home Assistant 2025.3+">
</p>

<p align="center"><em>An access control list for Home Assistant: choose which dashboards and sidebar pages each person can open.</em></p>

---

## ✨ What it does

HA-ACL adds an admin-only **HA-ACL** page to the sidebar. On it:

- 👤 **Users tab**: pick a person and switch each dashboard or sidebar page on or off for them.
- 👥 **Groups tab**: make your own groups (Kids, Guests, Tablets…), tick who's in each,
  and switch items on or off for the whole group.
- ⚙️ **Default**: what people who aren't in any group get.

How it decides, for each person and each item:

1. **The person's own switch**, if you've changed it for them (it shows an **override** tag;
   **Use group setting** removes it).
2. Otherwise **their groups**: on if *any* of their groups has it on.
3. Otherwise **the Default**.

- Everything already in the sidebar when you install HA-ACL starts **on**, so nobody loses
  anything on day one.
- Dashboards and pages added **later start off**, until you switch them on.
- **Administrators always see everything.** To limit someone, they need to be a normal user
  (Settings → People → turn off *Administrator*).
- Their own **Profile** page always stays available.

## 🔒 How strict is it? (please read)

Home Assistant itself has no way to hide a page from one particular user; its only built-in
switch is "admins only" for everyone at once. HA-ACL adds per-user control on top:

- A blocked item is **removed from that person's sidebar**, and Home Assistant doesn't even
  tell their browser it exists.
- **Typing or bookmarking the address doesn't get them in**: they're sent to their default page.
- A blocked **dashboard's cards won't load**, even if they try.

What it does **not** do:

- It controls **pages, not devices**. If a light is on a dashboard they *are* allowed, they
  can still use it. A determined user with technical skills could still read device states
  through Home Assistant's API. Put things on dashboards with that in mind.
- It hooks into two parts of Home Assistant in an unofficial way (the sidebar list and
  dashboard loading). A future Home Assistant update could change those; if that happens,
  HA-ACL shows a warning on its page and in the log instead of breaking anything, and
  restrictions stop until HA-ACL is updated.
- Apps (add-ons) and other admin-only pages are already hidden from non-admins by Home
  Assistant, so they aren't listed.

## 🚀 Get Started

> **HACS or Marketplace?** They're the same thing. Since **Home Assistant 2026.11**, HACS is
> built into Home Assistant as the **Marketplace**, under **Settings → Marketplace**.

HA-ACL isn't in the Marketplace's default catalog yet, so add it as a custom repository:

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=4Sayken&repository=ha-acl&category=integration)

Or by hand:

1. Open **Settings → Marketplace** (or **HACS**), then the **⋮** menu → **Custom repositories**.
2. Add `https://github.com/4Sayken/ha-acl` with the type **Integration**.
3. Search for **HA-ACL**, open it and select **Install**.
4. Restart Home Assistant.

Then add it:

[![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ha_acl)

Or go to **Settings → Devices & services → Add integration**, search for **HA-ACL** and
select **Submit**. The **HA-ACL** page appears in the sidebar (admins only).

<details>
<summary>Manual install (without the Marketplace)</summary>

Copy `custom_components/ha_acl` into your Home Assistant `config/custom_components/`
folder, restart Home Assistant, then add the integration as above.
</details>

## 🧭 Using it

1. Open **HA-ACL** in the sidebar.
2. **Groups tab → Default**: switch off anything people outside a group shouldn't see.
3. Add a group (type a name, **Add group**), tick its members, and set its switches.
4. **Users tab**: pick a person to see exactly what they get. Change a switch to give that
   one person an exception.

Changes apply straight away: open browsers and the companion app update their sidebar
within a moment, and anyone looking at a page you've just blocked is moved to their
default page.

## ❌ Removing it

Delete the integration in **Settings → Devices & services → HA-ACL**. Everyone gets their
full sidebar back immediately. Your settings are kept in case you add it again.

## 🐞 Problems?

[Open an issue](https://github.com/4Sayken/ha-acl/issues). Please include your Home
Assistant version and anything about `ha_acl` in **Settings → System → Logs**.
