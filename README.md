# VZ-Candy — Candy Simply-Fi community fork

**Independent community fork of Candy Simply-Fi for Home Assistant.** This project is based on [bigmoby/home-assistant-candy](https://github.com/bigmoby/home-assistant-candy).

- **Original authors:** [Olivér Falvai (@ofalvai)](https://github.com/ofalvai) and [Fabio Mauro (@bigmoby)](https://github.com/bigmoby). Their original work, copyright notices and [MIT license](LICENSE.md) are retained.
- **Fork maintainer:** [Vittorio Zacca (@Victtor968)](https://github.com/Victtor968).
- **Fork support:** [VZ-Candy issues](https://github.com/Victtor968/VZ-Candy/issues). For the original integration, use the [upstream repository](https://github.com/bigmoby/home-assistant-candy).

> **🇮🇹 VZ-Candy — fork indipendente:** mantenuto da Vittorio Zacca, a partire dal lavoro originale di Olivér Falvai e Fabio Mauro. [Guida italiana all'installazione e all'utilizzo](docs/VZ-Candy-IT.md).
>
> **Development and testing only.** No stable fork release has been published. VZ-Candy and the original integration share the `candy` domain. Install one implementation per Home Assistant instance.
>
> **The Candy CBDO485TWME/1-S (`3D_DUAL`) is the only model VZ-Candy has tested on real hardware.** Compatibility with other models is inherited from the original Candy Simply-Fi integration and comes without a compatibility guarantee from VZ-Candy. [Hardware test record by revision](docs/collaudo-cbdo.md)

[![Fork CI (develop)](https://github.com/Victtor968/VZ-Candy/actions/workflows/lint.yml/badge.svg?branch=develop)](https://github.com/Victtor968/VZ-Candy/actions/workflows/lint.yml?query=branch%3Adevelop)
[![Upstream CI](https://github.com/bigmoby/home-assistant-candy/actions/workflows/lint.yml/badge.svg)](https://github.com/bigmoby/home-assistant-candy/actions/workflows/lint.yml)
[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)

The fork CI badge tracks `develop`. For a candidate, check the workflow
run attached to that commit or pull request.

[![Support original author Fabio Mauro](https://img.shields.io/badge/donate-BuyMeCoffee-yellow.svg)](https://www.buymeacoffee.com/bigmoby)

VZ-Candy integrates compatible Candy, Haier and Hoover Simply-Fi appliances
with Home Assistant. The [CI matrix](docs/ci.md) tests Home Assistant 2025.10.4
and 2026.12.3. The [CBDO485TWME/1-S hardware record](docs/collaudo-cbdo.md)
covers a completed wash-and-dry cycle and separate delayed-start tests.
The [validation history](docs/storico-collaudi.md) records earlier appliance
tests and CI runs.
---

## ✨ Features

- **Supported appliances**:
  - 🧺 Washing Machine — with optional **Full Remote Control** (see below)
  - 🔄 Washer Dryer combo — with optional **Full Remote Control** (see below)
  - 🌫️ Tumble Dryer - with optional **Full Remote Control** (see below)
  - 🔪 Dishwasher — with **Full Remote Control** (see below)
  - 🍳 Oven
  - 🍷 Wine Cooler / Cellar
- **Full Remote Control:** Interactive controls for compatible **washing machines**, **washer-dryer combos**, **tumble dryers** and **dishwashers**. Available program settings and cycle actions depend on the appliance and interface. See the [compatibility matrix](#compatibility-note).
- **Strict HA Compatibility:** Type checked with [ty](https://github.com/astral-sh/ty) in both Home Assistant CI jobs.
- Status reads and cycle commands use the **local device API**. Initial Full Control setup uses Simply-Fi sign-in to retrieve the program catalog. An explicit catalog update can use the cloud again.
- Creates dedicated, native semantic sensors (e.g., remaining time, current status, machine cycle) and exposes granular information cleanly as sensor attributes.
- **Intelligent Fault Notifications & Error Handling:** Intercepts appliance error codes and shows persistent Home Assistant notifications with authentic vendor troubleshooting steps
- **Automated Maintenance Notifications:** Show reminders when check-up, descaling, or filter cleaning are due, provides preparation advice on cycle start, and automatically resets baselines upon completion. Full Check-up requires a newly confirmed cycle counter before its maintenance baseline advances.

---

## 🎛️ Full Control Features

Full Control adds program controls for compatible washing machines,
washer-dryers, tumble dryers and dishwashers.

*Washing Machine Example*
<p float="left">
  <img src="docs/images/dashboard_washing_machine.png" width="300" />
  <img src="docs/images/dashboard_maintenance.png" width="300" />
</p>

### What it provides

- **Cycle controls:** Select localized programs, change available settings and use the cycle actions supported by the appliance and reported state.
- **Proactive Maintenance & Diagnostics:** Cycle-based reminders for washing machines (Full Check-up, Limescale cleaning, Filter care), live hardware alerts for tumble dryers (lint filter and water tank full), and electronic self check-up.
- **Vendor Troubleshooting:** Automatic Home Assistant notifications with authentic step-by-step guidance when the appliance encounters a fault.
- **Ready-to-Use Dashboards:** Pre-built Lovelace cards using [Mushroom Cards](https://github.com/piitaya/lovelace-mushroom) ready to control your appliance (see [`dashboard/`](dashboard/README.md)).
- **Remote availability:** The controls use the reported appliance state. Telemetry and command checks vary by family. See [the Remote Control Guide](docs/remote-control.md#telemetry-and-command-failures).

📖 **For detailed instructions, appliance workflows, and safety rules, see the [Remote Control Guide](docs/remote-control.md).**


### Key Improvements Over the Official App

- **Direct Dashboard Control:** Monitor and run cycles directly from Home Assistant without opening the mobile app.
- **Native Polling:** Polling and command settling depend on the appliance. The verified CBDO485TWME/1-S uses a 20-second interval during running, paused and delayed-start states.
- **Persistent Error Guidance:** Troubleshooting instructions appear right in Home Assistant and clear automatically once the machine fault is resolved.
- **Cycle Tracking:** Remaining time is the appliance's estimate. When a firmware rejects a statistics request, Candy can retain the last confirmed counters.

### Compatibility Note

The following tables describe the original integration's appliance families,
interfaces and hardware tests. For an unlisted appliance or unexpected
behavior, open a fork issue with the exact model and the information requested
under [Diagnostics and support](#diagnostics-and-support). [Fork issues](https://github.com/Victtor968/VZ-Candy/issues)

#### Washing Machines & Washer-Dryers

| Series / Platform | Type | Interface / Family | Tested upstream | Notes |
|---|---|---|---|---|
| Candy RapidÓ | Washing Machine | `RAPIDO`, `RAPIDO_4DIG_STM_NEL` | Yes | Reference hardware (`RO41274DWMSE/1-S`). |
| Candy RapidÓ | Washer-Dryer | `ROW` series | Yes | Reference hardware (`CSOW 4963TWCE-80`). |
| Hoover AXI / H-WASH 700 | Washing Machine / Washer-Dryer | `red_devil_axi*`, `hwash700` | Yes | Reference hardware (`AWMPD 410LH8/1-S` and `AWDPD4138LHR/1`). |
| Candy & Hoover DualTech / One-Fi | Washing Machine / Washer-Dryer | `3D_DUAL`, `4D_DUAL`, `DUALTECH` | Yes | Tested on `3D_DUAL` hardware (`HBDOS 695TAME-80`). Remote pause is unsupported by hardware. |
| Candy Bianca | Washing Machine / Washer-Dryer | `BIANCA`, `BWD` series | No | Implemented from cloud catalog and protocol specifications. Remote pause/resume is unsupported by hardware. |
| Candy Smart Pro / Hoover H-WASH 300 / X-Care | Washing Machine | `SMARTPRO`, `HWASH300`, `XCARE` | No | Implemented from protocol specifications. |

#### Tumble Dryers

| Series / Platform | Interface / Family | Tested upstream | Notes |
|---|---|---|---|
| Candy & Hoover DualTech | `TD_DIGIT_*`, `TD_LED_*`, `3D_DUAL` | Yes | Reference hardware `GVS H9A2TCE-80`, `GVSH9A2DCE-80`, `GVSF H10A2TCE-19`. |

#### Dishwashers

| Series / Platform | Interface / Family | Tested upstream | Notes |
|---|---|---|---|
| Candy Brava / Hoover H-DISH 300 & 500 | `DW_WIFI_*`, `BRAVA_*` | Yes | Reference hardware `CDIN 1D360PB`, `CDPN 4D620PX` and `HDIN 2L360PB`. |
| Hoover AXI / H-DISH 700 | `AXI_FS_SMOOTH_OD`, `AXI_FS_SMOOTH`, `AXI_HI_DIGIT`, `AXI_BI_LED` | Yes | Statistics are not supported by `AXI_BI_LED`. |
| Legacy Touch & Built-in | `DishwasherInterfaceTypeFSTouch`, `DishwasherInterfaceTypeBuiltIn`, `DW_NFC_DIGIT_FS` | No | Implemented from protocol specifications (`CandyDishWasherCommand`). Hardware settings and diagnostic self-tests are not supported. |

---

## 🛠️ Installation

### VZ-Candy development builds

Use a specific commit and a separate Home Assistant instance for initial
testing. The [distribution guide](docs/distribution.md) covers build identity,
backup, manual installation and rollback. VZ-Candy and the upstream
integration both use the `candy` domain and report version `1.8.0` for the
current development build. Keep the commit and the update source in your
installation record.

Home Assistant 2026.11 and later use the built-in Marketplace. Earlier
versions use HACS. The upstream listing installs upstream Candy Simply-Fi.
Adding the fork as a custom Marketplace repository was verified. Transferring
an existing upstream installation to the fork through Marketplace is still
unverified. See the [distribution and migration notes](docs/distribution.md#marketplace-and-hacs).

## Diagnostics and support

Open a [fork issue](https://github.com/Victtor968/VZ-Candy/issues) with your
appliance model, Home Assistant version, VZ-Candy commit and steps to
reproduce the behavior. Include what the physical display shows when it
differs from Home Assistant.

For a configured appliance, open **Settings → Devices & Services → Candy**
and choose **Download diagnostics** from the integration menu. Network and credential fields and free-text values in device responses are redacted; known numeric and protocol values remain available. Review the file and remove personal data before attaching it to a public issue. Share
only relevant, redacted log lines if setup failed before a diagnostics export
was available. Use your router's device list to find the appliance's local
address.

## Development

[Contributing](CONTRIBUTING.md) covers local setup and test commands.
The [CI and release guide](docs/ci.md) documents workflow triggers, the
coverage threshold, the package validators and the release gate.

---

## Support the original project

The following donation link belongs to Fabio Mauro (@bigmoby), an original author. It does not fund VZ-Candy.

<a href="https://www.buymeacoffee.com/bigmoby" target="_blank"><img src="https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png" alt="Buy Me A Coffee" style="height: 41px !important;width: 174px !important;box-shadow: 0px 3px 2px 0px rgba(190, 190, 190, 0.5) !important;-webkit-box-shadow: 0px 3px 2px 0px rgba(190, 190, 190, 0.5) !important;" ></a>

Many Thanks,

Fabio Mauro
