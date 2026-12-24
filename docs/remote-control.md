# Remote Control Guide

This guide explains how to use **Full Control mode** in Home Assistant to monitor, configure, and operate your Candy and Hoover connected appliances.

---

## Table of Contents

- [Quick Start: Enabling Remote Control](#quick-start-enabling-remote-control)
- [How Remote Control Works](#how-remote-control-works)
  - [Safety & Physical Dial Priority](#safety--physical-dial-priority)
- [Common Cycle Controls](#common-cycle-controls)
- [Appliance-Specific Controls](#appliance-specific-controls)
  - [Washing Machines](#washing-machines)
  - [Washer-Dryer Combos](#washer-dryer-combos)
  - [Tumble Dryers](#tumble-dryers)
  - [Dishwashers](#dishwashers)
- [Maintenance & Care](#maintenance--care)
  - [Washing Machines & Washer-Dryers](#washing-machines--washer-dryers)
  - [Tumble Dryers](#tumble-dryers-1)
  - [Dishwashers](#dishwashers-1)
- [Troubleshooting & Fault Alerts](#troubleshooting--fault-alerts)
- [Dashboards & Automations](#dashboards--automations)
  - [Ready-Made Dashboards](#ready-made-dashboards)
  - [Automations](#automations)
- [Frequently Asked Questions (FAQ)](#frequently-asked-questions-faq)

---

## Quick Start: Enabling Remote Control

To control your appliance from Home Assistant, remote operation must be activated on the physical machine:

1. **Prepare the machine:** Load your laundry, add detergent, and **ensure the door is firmly closed**.
2. **Turn on the machine.**
3. **Enable remote operation** using the position or control specified in your appliance's manual. The label and procedure depend on the model.

After a successful read, check that **Remote Control** is on. Verify the
appliance state and the selected program and options before pressing **Start**.

---

## How Remote Control Works

### Safety & Physical Dial Priority

The appliance's physical controls and firmware determine whether it accepts a remote command.

- Switching the appliance to a local program gives its physical controls priority. Home Assistant can still display telemetry if the appliance responds.
- Cycle controls depend on the remote state last reported by the appliance and the checks below. Treat the physical controls and indicators as authoritative.
- Dashboard fields used only to prepare a program may remain editable independently of the controls that send it.

---

## Common Cycle Controls

The following controls are available on supported models, depending on appliance state and telemetry.

| Control | Action | Description |
|---|---|---|
| **Start** | Run cycle | Starts the cycle with your currently selected program and options. |
| **Pause** | Pause cycle | Pauses an active cycle without losing remaining time or resetting settings. |
| **Resume** | Continue cycle | Resumes a paused cycle from where it left off. |
| **Stop** | Cancel cycle | Requests cancellation. The appliance controls draining and the door lock. Check the physical display before opening the door. |
| **Delay Start** | Schedule start | Selects a delay for a supported program. Pressing Start requests the delayed program. Check the subsequent device state for confirmation. |

### Telemetry and command failures

| Controls | Checks and errors |
| --- | --- |
| Regular remote cycle buttons on washers, washer-dryers, standalone dryers and dishwashers | Require remote control, confirmed telemetry at most 90 seconds old, and no statistics read or write pending. The buttons recheck availability before sending and surface a firmware rejection as a Home Assistant error. |
| Stop on those appliance families | Can use the last known remote state for less than six minutes when that state permits cancellation. On washers, washer-dryers and dishwashers it can wait behind a statistics read. Confirm that the appliance has stopped. |
| Washer autodose | Requires confirmed telemetry at most 90 seconds old and an enabled remote state. |

The 90-second age limit is a shared VZ-Candy command policy for the regular
remote cycle buttons and washer autodose. It also applies to appliances
that use the original project's protocol and have no dedicated model
profile. If the last confirmed reading expires, the affected controls can
become unavailable until a successful poll confirms remote control is enabled.
Tests for standalone dryers and dishwashers exercise this behavior with
simulated replies. The fork's physical appliance results are recorded per
revision in the [CBDO485TWME/1-S test record](collaudo-cbdo.md).

The shared client treats HTTP 200 with an explicit `ERROR` or `NO GET` reply
as a rejected write for these families. Confirm the result from a new
appliance reading or its display. A successful HTTP exchange alone cannot
confirm that the requested cycle or drying option was accepted. If the
connection or result is uncertain, check the appliance before retrying.
Persistent `NO GET` on status reads expires the cached state after about
six minutes from the last successful read when the coordinator polls again.

> [!TIP]
> **Pause & Resume Support:** The integration exposes these buttons for interfaces it supports. Candy Bianca and DualTech washing interfaces lack these remote controls.

---

## Appliance-Specific Controls

Each appliance family provides tailored controls matching its capabilities:

### Washing Machines

- **Wash Programs:** Select from your machine's full list of localized cycles (e.g., *Cottons*, *Eco 40-60*, *Delicates*, *Rapid cycles*).
- **Wash Adjustments:** Customize temperature, spin speed, soil level, and wash options (such as Pre-wash, Extra Rinse, or Steam).
- **Dynamic Time Estimates:** Estimated finish times update dynamically as you adjust soil level or enable optional wash stages.

### Washer-Dryer Combos

Washer-dryers combine standard washing controls with dedicated drying management:

- **Program Type:** Easily switch between **Washing Only**, **Wash & Dry** (continuous cycle), or **Drying Only**.
- **Dry Settings:** Choose an automatic target dry level (*Iron dry*, *Cupboard dry*, *Extra dry*) or select a timed drying duration.
- **Built-in Safeguards:**
  - Available drying settings depend on the selected program and its catalog profile. Check the care label before selecting a drying program.
  - Starting a dry-only program automatically clears wash temperature and spin settings to ensure smooth operation.
  - Dry settings are locked while a cycle is running to prevent accidental mid-cycle changes.

#### Candy CBDO485TWME/1-S

On the verified `3D_DUAL` model, the reported remaining time is in minutes
and a confirmed `DelVal=2` represents two hours of delay. In standby
`DelVal=255` represents no scheduled delay on this model. An editable delay
is a preview until the firmware reports a programmed start. Home Assistant
estimates the start clock time from the first confirmed reading with a
positive programmed delay. The estimated cycle duration comes from the
firmware and can change. Read-only setup can enable the exact-model telemetry
profile for eligible washer-dryers with missing model metadata. Remote cycle
controls require Full Control. [Hardware results](collaudo-cbdo.md)

### Tumble Dryers

- **Drying Programs:** Select from your dryer's full range of localized cycles.
- **Target Dry Level vs. Timed Drying:** Choose between sensor-based dryness targets (*Iron Dry*, *Hang Dry*, *Store Dry*, *Bone Dry*) or set a fixed timed drying duration (e.g., 30, 45, 60, 90, or 120 minutes).
- **Rapid Dry Option:** On programs that support rapid cycles (e.g. Whites, Mix & Dry, Synthetics), quickly select a rapid dry duration (30, 45, or 59 minutes).
- **Delay Start & Countdown Tracking:** Schedule a supported delay and read the value reported by the firmware in the **Dryer delay start** sensor.
- **Anti-Crease Tumbling:** After drying completes, a supported dryer may tumble intermittently. Use **Cancel Anti-Crease** when the appliance reports that phase and the button is available.
- **Door Safety:** Check that the door is closed. Start checks the reported door state when that information is available. The appliance enforces its physical interlocks.

### Dishwashers

- **Wash Programs:** Select from your machine's full range of localized cycles (e.g. *Eco 45°C*, *Intensive 75°C*, *Universal 60°C*, *Auto Daily*, *Zoom 39'*, *Rapid 24'*, *Prewash*).
- **Wash Options:** Toggle tailored wash stages including **Eco**, **Half Load**, **Extra Dry**, and **3-in-1** tablet detergent mode.
- **Motorized Door Opening:** On supported models, enable automatic door opening during drying. **Open Door** requests physical opening when the dishwasher is idle or finished and the firmware allows it.
- **Hardware User Settings:** Modern dishwashers persist customizable hardware settings that can be configured directly from Home Assistant without the vendor app:
  - **Water Hardness:** Set your local water hardness level. This updates the machine's ion-exchange regenerator and dynamically adapts the limescale cleaning reminder.
    - **LED Displays** (e.g. `AXI_BI_LED`): 6 levels (`0` to `5`, corresponding to 0–90 °fH).
    - **DIGIT / SMOOTH Displays** (e.g. `BRAVA_BI_DIGIT_OD`, `AXI_FS_SMOOTH`): 8 levels (`0` to `7`, corresponding to 0–90 °fH).
  - **Acoustic Signal (Buzzer):** Enable or mute the end-of-cycle chime.
  - **Remember Last Cycle (Program Memo):** Choose whether the dishwasher powers on with the last used program selected.
  - *How to configure:* These settings are available during initial onboarding and can be modified at any time via **Settings > Devices & Services > Candy > Configure**. Changes are transmitted immediately to the machine over local Wi-Fi.
- **Live Diagnostic Sensors:** Real-time hardware settings are exposed as diagnostic entities on your device page:
  - `sensor.<device>_water_hardness`: Current hardware hardness register (`r7`).
  - `sensor.<device>_buzzer_volume`: End-of-cycle acoustic chime status (`r6`).
  - `binary_sensor.<device>_remember_last_cycle`: Last cycle memory status (`r8`).
- **Delay Start:** Program start delays in minutes or hours to run dishes during cheaper off-peak electricity hours.
- **Door Safety & Interlocks:** Check the physical door and remote control setting before starting. The firmware remains responsible for interlocks.

---

## Maintenance & Care

Regular maintenance keeps your appliance running efficiently and extends its lifespan. The integration provides proactive guidance tailored to each appliance type:

### Washing Machines & Washer-Dryers

Washing appliances track usage with cycle counters that mirror official maintenance routines:

- **Full Check-up:** Periodic self-test to verify all internal components. Start it with one tap. The reminder resets after successful completion and a newly confirmed cycle counter.
- **Limescale Cleaning:** Descaling and drum-clean cycle. A notification provides preparation advice (such as adding descaler to an empty drum), and the reminder resets upon completion.
- **Filter Cleaning:** Reminds you when it is time to inspect and clean the debris filter. Once cleaned, tap the filter reset button on your dashboard to restart the counter.

### Tumble Dryers

Dryers use real-time hardware alerts rather than software cycle counters:

- **Lint Filter Alert:** Alerts you when the lint filter mesh needs to be cleaned to maintain optimal airflow.
- **Water Tank Alert:** Alerts you when the condensate collection drawer is full and needs emptying.
- **Clear Warnings:** After cleaning the filter or emptying the tank, tap **Reset Warnings** to clear the machine's warning indicator.
- **Electronic Self Check-up:** Tap the **Self Check-up** button to run an automated hardware diagnostic test on the dryer's internal components.

### Dishwashers

Dishwashers combine real-time consumable monitoring with periodic tub care, software maintenance counters, and diagnostics:

- **Special Salt Reservoir:** Warns you as soon as the ion-exchange water softener salt is depleted, preventing mineral deposits and water spots on glassware.
- **Rinse Aid Reservoir:** Warns you when rinse aid needs refilling to maintain optimal drying and sheet-off performance.
- **Tub Maintenance Clean:** Alerts you when an auto-clean maintenance cycle is recommended by the machine to clear grease and food residue.
- **Filter Cleaning Reminder:** Cycle-based countdown reminding you to inspect and clean the debris filter (calibrated to the 30-cycle vendor recommendation).
- **Limescale Cleaning Reminder:** Descaling reminder scaled dynamically according to your configured water hardness and display family.
- **Electronic Self Check-up:** Tap the **Check-up** button to run an on-demand hardware diagnostic self-test verifying inlet valves, heating elements, and wash/drain circulation pumps. Unlike washing machines, dishwashers execute checkups on demand and do not have an automated scheduled countdown. The maintenance baseline advances after a newly confirmed cycle counter. Automatic reset commands require Full Control mode.

---

## Troubleshooting & Fault Alerts

If an appliance encounters an operational fault or hardware issue:

- **Plain-Language Guidance:** Instead of displaying an obscure code, Home Assistant displays a persistent notification with official, step-by-step troubleshooting instructions translated into your language (e.g., checking the water inlet tap, clearing a drain pump block, or balancing an uneven load).
- **Live Updates:** If the machine's status or diagnostic code changes, the notification automatically updates with the newest information.
- **Automatic Dismissal:** As soon as you resolve the problem and the appliance clears the fault, Home Assistant dismisses the notification automatically.

---

## Dashboards & Automations

### Ready-Made Dashboards

Pre-configured Lovelace dashboard cards using [Mushroom Cards](https://github.com/piitaya/lovelace-mushroom) are available in the [`dashboard/`](../dashboard/) directory:

<p float="left">
  <img src="images/dashboard_washing_machine.png" width="300" alt="Washing Machine Dashboard Card" />
  <img src="images/dashboard_maintenance.png" width="300" alt="Maintenance Dashboard Card" />
</p>

- **[Washing Machine Card](../dashboard/washing-machine.yaml):** Operational control panel for standard washing machines (program selection, spin/temp adjustments, start/pause/stop buttons, and time estimates).
- **[Washer-Dryer Card](../dashboard/washer-dryer.yaml):** All-in-one panel featuring wash-and-dry mode selection, drying settings, and live status icons.
- **[Tumble Dryer Card](../dashboard/tumble-dryer.yaml):** Complete dryer panel with dry level selectors, timed drying controls, filter and water alerts, and anti-crease management.
- **[Dishwasher Card](../dashboard/dishwasher.yaml):** Operational control panel for dishwashers with program selection, wash options (Eco, Half Load, Extra Dry, 3-in-1, Auto Open Door), delay start, progress telemetry, and start/pause/resume/stop/open door controls.
- **[Maintenance Card](../dashboard/maintenance.yaml):** Companion card strictly for **washing machines** and **washer-dryers** (tracks cycle-based countdowns for Full Check-up, Limescale cleaning, and Filter care). Not needed for tumble dryers, which already include live hardware alerts directly on their card.
- **[Dishwasher Maintenance Card](../dashboard/dishwasher-maintenance.yaml):** Dedicated companion card for **dishwashers** (monitors salt and rinse aid reservoir levels, tub maintenance clean warning, cycle-based counters for filter, limescale, and check-up, total cycles, water hardness, buzzer volume, program memo, and provides electronic diagnostic self-tests and counter resets).

#### Requirements & Setup

1. **Install Mushroom Cards:** Install [Mushroom Cards](https://github.com/piitaya/lovelace-mushroom) from Marketplace on Home Assistant 2026.11 and later, or through HACS on older versions. The [card setup guide](../dashboard/README.md) lists the dependencies.
2. **Add Manual Card:** Edit your dashboard, click **Add Card**, and choose **Manual** at the bottom.
3. **Paste & Configure `<machine_name>`:** Copy the card YAML, replace `<machine_name>`, and compare each referenced entity ID with those in your installation. IDs can vary with language and Home Assistant settings.

For complete card details and setup instructions, see the [`dashboard/`](../dashboard/README.md) directory.

### Automations

The integration provides native Home Assistant device triggers for automations. You can set them up easily via the UI (**Settings > Devices & Services > Candy > your device > Automations (+)**) or in YAML:

- **Cycle Progress:** Trigger automations when cycles start or complete (e.g., `washing_completed`, `drying_completed`).
- **Maintenance Reminders:** Trigger alerts when a washing machine needs cleaning (`maintenance_limescale_due`, `maintenance_filter_due`) or when a dryer's lint filter or water tank requires attention (`clean_filter_needed`, `water_tank_full`).
- **Error Alerts:** Trigger urgent notifications if a machine reports an error (`error_reported`).

#### Example: Notify when laundry is complete

```yaml
alias: "Laundry: Notify when cycle is finished"
trigger:
  - domain: candy
    device_id: <YOUR_CANDY_DEVICE_ID>
    type: washing_completed
    trigger: device
action:
  - action: notify.<your_notify_target>
    data:
      title: "Washing Machine"
      message: "The laundry cycle has finished! 🧺"
```

---

## Frequently Asked Questions (FAQ)

#### Why are the controls greyed out or unavailable?
Check power, the physical remote-control setting, the door and the last confirmed
status. The [telemetry and command checks](#telemetry-and-command-failures) vary
by appliance family and button.

#### Why does the dashboard briefly pause after I press Start or Stop?
The integration waits for the appliance to settle before refreshing status. The settling delay is normally 5 seconds and is 15 seconds on DualTech.

#### Can I control my appliance without internet access?
Cycle commands and status reads use the local network. Initial Full Control setup or an explicit catalog update may require the vendor cloud.
