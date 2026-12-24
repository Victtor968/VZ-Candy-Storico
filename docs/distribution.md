# Installing and identifying VZ-Candy

VZ-Candy is a fork of Candy Simply-Fi. Development builds currently report
`Candy`, domain `candy`, and version `1.8.0` in the
[integration manifest](../custom_components/candy/manifest.json).
[`hacs.json`](../hacs.json) uses the package name
**VZ-Candy (Candy Simply-Fi fork)**. The optional Python wheel currently
uses the distribution name `home-assistant-candy` and version `1.8.0`.
For a manual Home Assistant install, record the full
Git commit and retain file checksums. The manifest version alone cannot
identify which fork build is installed.

Both repositories install to `custom_components/candy/`. Keeping the domain
lets the fork use an existing Candy configuration entry. It also means the
two packages cannot coexist on one Home Assistant instance. A new domain
would require an explicit migration plan for config entries, devices,
entity IDs and automations. Use separate instances to compare the two.
[Home Assistant domain rules](https://contributors.home-assistant.io/marketplace/guides/integrations/#pick-a-domain-that-is-yours)

## Manual installation and rollback

1. Pick a specific commit. In the Git source archive, use
   `custom_components/candy/`. In the manual ZIP produced by
   [the packaging script](ci.md#package-checks), use the root `candy/`
   directory.
2. With the appliance idle, make and verify a Home Assistant backup and
   a separate copy of the active Candy directory. Record the device, entity
   IDs and the dashboards and automations that depend on them.
3. Replace only the Candy directory. Keep the saved copy outside
   `custom_components`, and preserve the existing Candy config entry.
   Verify the installed files against the chosen commit.
4. Validate the Home Assistant configuration and restart Core after a
   successful check. Confirm the integration loads, a fresh device reading
   arrives, and the entity IDs and automations are still present.
5. To roll back the code, restore the saved Candy directory, repeat the
   configuration check and restart Core. Use the complete backup if the
   configuration or registry also needs restoration.

The manual replacement was verified with the CBDO485TWME/1-S and Home
Assistant 2026.12.3 on [125d47f](collaudo-cbdo.md#installazione-di-125d47f)
and [27d8cf0](collaudo-cbdo.md#collaudo-di-27d8cf0-del-24-dicembre-2026).
An existing Marketplace or HACS installation may still track the original
repository and replace the manually installed files on a subsequent update.
Check the source before applying a Candy update.
[Manual installation and updates in Home Assistant](https://contributors.home-assistant.io/marketplace/guides/integrations/#on-your-own-home-assistant)

## Marketplace and HACS

Home Assistant 2026.11 and later use Marketplace. Earlier supported versions
use HACS. On upgrade from HACS, Marketplace carries over installed
repositories and their tracked sources. Moving from upstream Candy to
VZ-Candy is a separate change of source.
[Home Assistant migration notes](https://www.home-assistant.io/integrations/marketplace/#coming-from-hacs)

Adding the fork as a custom repository on HA 2026.12.3 was verified.
The Marketplace offered `f479b93`, the default-branch revision at the
time of the check. The installation was cancelled. When a repository has no
GitHub releases, Marketplace uses the default branch and identifies the
available version by commit. A candidate in a different branch or an open
pull request is unavailable through that path.
[Marketplace version selection](https://contributors.home-assistant.io/marketplace/guides/releases/#publish-github-releases)

[Hassfest and HACS](ci.md#package-checks) validate the integration package
and repository metadata. The upstream-to-fork Marketplace migration is
still unverified. If Marketplace offers **Delete and uninstall**, stop
before confirming. The action removes the corresponding configuration,
devices and entities.
[Repository removal in Home Assistant](https://www.home-assistant.io/integrations/marketplace/#uninstalling-a-repository)

### Migration acceptance checks

Use an isolated Home Assistant instance with an upstream Candy entry and
representative entity IDs, automations and dashboards. Take a verified
backup and identify both repository sources and the selected VZ-Candy
revision. Record whether Marketplace can transfer the source while
preserving the config entry, device and entity IDs. Verify dashboard and
automation references, a restart, the new update source and recovery from
backup. Record a blocking same-domain prompt as the outcome if a supported
transfer cannot proceed without deleting the entry.
