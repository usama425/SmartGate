<div align="center">

<img src="smart_gate/public/images/smartgate-logo.svg" width="72" alt="SmartGate logo">

# SmartGate

**Visitor and facility management on Frappe**

QR Visitor Passes · Reception Desk with Scanning · Watchlist Screening · Agreements & Inductions · Host Alerts · Overstays · Evacuation Roll Calls · Contractor Work Permits · Gate Access Logs & Occupancy · Room, Desk & Parking Bookings · Parcels

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-optional-2F9E44)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

SmartGate runs the front door and the shared spaces of an office, plant or campus.

- **Visitors**:
  - Hosts pre-register visitors, and each visitor gets an email with a **QR pass**.
  - On the pass page they can enter their ID details and accept the visitor agreement before they arrive.
  - At the **Reception** page the guard scans the pass (or types its badge code). SmartGate screens the visitor against the **watchlist**, records the ID, checks the agreement, any induction the visit needs and the site's capacity, prints a **badge** and tells the host.
  - Everybody inside is visible at a glance, overstays are flagged, and one button starts an **evacuation roll call**.
- **Contractors** work under **permits to work** with safety checklists and approval. Each worker must hold a valid **safety induction** to sign in.
- **Facilities**: meeting rooms, desks, parking and equipment are booked on a **Room Board**, with:
  - conflict checks that include cleaning buffers, opening hours, maximum lengths and approval
  - daily or weekly repeats, and visitors pre-registered from the booking
  - check-in, and automatic release of rooms nobody claims
- **Parcels** at reception are logged and their recipients told.

ERPNext is optional: when it is installed, external bookings of chargeable rooms become draft Sales Invoices.

## Table of contents

- [Features](#features)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Passes and check-in](#passes-and-check-in)
- [Screening](#screening)
- [Contractors](#contractors)
- [Bookings](#bookings)
- [Roles](#roles)
- [Reports, pages and print formats](#reports-pages-and-print-formats)
- [Automation](#automation)
- [Demo data](#demo-data)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [License](#license)

## Features

### Visitors
- **Visitors** are a register with company, contact, ID document, photo and a blacklist flag.
- **Visits**:
  - host, purpose, site, expected arrival and departure
  - group guests, escort, vehicle registration
  - a calendar view
- **Visit purposes** decide whether the visitor must accept the agreement, be escorted or hold a valid safety induction, and set the badge colour.
- **QR passes**:
  - each one is signed (HMAC) with the visit and an expiry, so the desk can verify it without trusting the code
  - a six-character **badge code** works when a QR cannot be scanned
  - the pass page link carries a random token, and only its keyed hash is stored
- **Pre-check-in**: on their pass page the visitor gives their ID details, phone and car registration and accepts the agreement.
- **Check-in**:
  - by QR, badge code, visit number or the expected list
  - ID capture, with only a masked number on the visit
  - checks for the agreement, the induction and the site capacity
  - guests checked in with the visit
  - the host gets a bell notification and an email
- **Walk-ins** are registered and checked in from the desk in one step. **No-shows** and **overstays** are flagged automatically.
- **Parcels** are received with the carrier, tracking number and shelf. The recipient is told, reminded, and the collection is recorded.

### Access and safety
- **Gate access log**: every movement in and out, with site, gate, method (QR scan, badge code, manual, kiosk) and who recorded it.
- **Live occupancy** for each site against its capacity.
- **Roll calls** list everyone on site (visitors, guests and contractors) with their company and host. They are marked *Safe* or *Missing* and printed as an evacuation sheet.
- **Work permits** for general work, hot work, work at height, electrical, confined space and excavation:
  - default safety checks for each type
  - workers on the permit, approval, suspension and closing
  - sign-in only while the permit is active and the worker's induction is valid
- **Inductions** with a completion date, trainer and score, valid for a set number of months.

### Facilities
- **Resources**:
  - meeting rooms, desks, parking spaces, equipment and event spaces
  - capacity, opening hours, longest booking, buffer between bookings, approval and an hourly rate
- **Bookings**:
  - conflict detection that includes the buffers
  - opening-hour, length, capacity and how-far-ahead rules
  - approval for resources that need it
  - daily (optionally weekdays only) or weekly repeats, where clashing repeats are skipped and listed
  - cancelling one booking or the rest of a series
- **Booking visitors** are pre-registered as visits with passes when the booking is confirmed.
- **Check-in and release**: check-in opens 15 minutes before the start. A booking nobody checks in to is released as a no-show after a set time.
- **Utilisation** for each resource this month, and **free slots** for any day.

## Modules and DocTypes

19 DocTypes in 4 modules, all prefixed **SG**.

| Module | DocTypes |
|---|---|
| **SG Setup** | SmartGate Settings, SG Site, SG Gate, SG Visit Purpose |
| **SG Visitors** | SG Visitor, SG Visit (+ Guest), SG Watchlist Entry, SG Parcel |
| **SG Access** | SG Access Log, SG Induction, SG Work Permit (+ Worker, Check), SG Roll Call (+ Person) |
| **SG Facilities** | SG Resource, SG Booking (+ Booking Visitor) |

## Installation

| Branch | Frappe | Python |
|---|---|---|
| [`version-16`](https://github.com/usama425/SmartGate/tree/version-16) | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/SmartGate/tree/version-15) | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/SmartGate/tree/version-14) | v14 | 3.10 or newer |

```bash
cd ~/frappe-bench
bench get-app https://github.com/usama425/SmartGate --branch version-16   # or version-15 / version-14

bench --site your-site.local install-app smart_gate
bench --site your-site.local migrate
```

On install, SmartGate adds:
- **Roles**: SG Manager, SG Receptionist, SG Host and SG Facilities.
- **A site**, *Head Office*.
- **Visit purposes**: Meeting, Interview (escorted), Delivery, Maintenance (escorted, induction needed) and Audit.
- **With ERPNext installed**: a company and a room-hire item in settings, and *External Customer* and *Sales Invoice* fields on bookings.

QR codes use PyQRCode, which Frappe already depends on. Camera scanning uses Frappe's own scanner. There are no other dependencies.

## Getting started

1. Add your **sites** (with capacity) and **gates**, and check the **visit purposes**.
2. Give employees who invite visitors the **SG Host** role, and the reception team **SG Receptionist**.
3. Add **resources** (rooms, desks, parking) with their opening hours and rules.
4. Hosts create **visits**, and visitors receive their pass. Reception works from the **Reception** page, and everyone books rooms from the **Room Board**.

## Passes and check-in

| Step | What happens |
|---|---|
| Visit saved | a pass link token (hash stored), a badge code and a signed QR payload `SG1.<visit>.<expiry>.<mac>` |
| Pass window | from 60 minutes before the arrival to 4 hours after the departure (settings) |
| Scan | the signature is checked with the site's secret key, which also catches expired or altered passes |
| Check-in | screening, then ID, agreement, induction and capacity checks, then the status changes, the gate is logged, the visitor's history is updated and the host is told |
| Check-out | logged at the gate; guests are checked out with the visit |

## Screening

Every check-in compares the visitor with active watchlist entries:
- **ID match**: the same ID number once spaces and punctuation are removed.
- **Name match**: names at least 88% alike once titles and word order are ignored.

| Result | Effect |
|---|---|
| A *Refuse Entry* match (or a blacklisted visitor) | the visit is *Denied*, the reason is recorded and managers are alerted |
| An *Alert Only* match | the visitor goes in, and the match is shown on the visit |

## Contractors

A permit is **active** only while it is approved and today is within its dates.
- **Approval** needs every mandatory safety check done.
- **Signing a worker in** needs an active permit and a valid induction (completion date plus the validity in settings).
- **Closing** a permit needs every worker signed out.

## Bookings

Two bookings clash when they overlap once each is padded by the resource's buffer.

| Rule | Check |
|---|---|
| Hours | starts and ends on the same day within the opening hours |
| Length | at least the minimum (15 min) and at most the resource's longest booking |
| Size | attendees no more than the capacity |
| Ahead | no further ahead than the advance window (60 days) |
| Approval | resources that need it hold new bookings as *Requested* until SG Facilities approves |

Utilisation is the minutes booked inside opening hours as a share of the open minutes in the period.

## Roles

| Role | Can |
|---|---|
| SG Manager | everything: settings, the watchlist |
| SG Receptionist | the reception desk, visitors and visits, parcels, roll calls, signing contractors in and out |
| SG Host | invite visitors, book resources, request permits |
| SG Facilities | resources, approving bookings and permits, inductions, roll calls |

## Reports, pages and print formats

**Pages**
- **Reception**:
  - the scan box (keyboard or camera)
  - KPIs: expected today, on site against capacity, overstaying, parcels waiting
  - the expected list, and who is on site with their host, time in and overstay
  - walk-ins, parcels and roll calls
  - it refreshes every minute
- **Room Board**: every resource across the day in half-hour cells, showing booked, requested and closed periods. Clicking a free cell books it.

**Reports**
| Report | Shows |
|---|---|
| SG Visitor Log | every visit with times, minutes on site, gate, masked ID, walk-ins and agreements |
| SG Overstays | visits that stayed past their expected departure |
| SG Parcel Turnaround | hours parcels waited and the average time to collect |
| SG Site Occupancy | people on site in each hour of a day, from the access log |
| SG Permits Expiring | permits ending soon with workers still on site |
| SG Room Utilisation | hours used, utilisation %, seats filled, no-shows and cancellations per resource |
| SG Booking No Shows | no-show rate by organiser |

**Print formats**
- SG Visitor Badge (purpose colour band, host, date, QR code and badge code)
- SG Evacuation Roll Call
- SG Permit to Work

**Workspace**: six number cards, four charts, shortcuts and links to every list and report. On Frappe v16, a dock with one sidebar per module.

## Automation

| Every | Job |
|---|---|
| 15 minutes | release unclaimed bookings, complete finished ones (and invoice external ones), alert hosts and reception about overstays |
| Day | mark no-shows, remind people about uncollected parcels, refresh site occupancy |

Settings has a *Run Scheduled Checks Now* button.

## Demo data

*SmartGate Settings → Load Demo Data* creates:
- two gates and seven resources
- a watchlist entry
- two weeks of visits checked in and out through the real code, one of them refused by the watchlist
- four visitors expected today, one already inside, plus a group visit
- an approved electrical permit with two inducted workers, one signed in
- ten days of past bookings, a weekly team meeting, a boardroom request with a visitor, and a parking booking
- three parcels

## Running tests

```bash
# pure logic: passes, screening, bookings, occupancy, permits (no database)
bench --site your-site.local run-tests --app smart_gate --module smart_gate.tests.test_calculations

# integration: passes, pre-check-in, screening, capacity, no-shows, permits, roll calls, bookings
bench --site your-site.local run-tests --app smart_gate --module smart_gate.tests.test_smart_gate
```

## Project structure

```
smart_gate/
├── api.py                  # reception desk, room board, the visitor pass page, settings buttons
├── hooks.py · install.py · tasks.py
├── utils/
│   ├── passes.py           # signed QR payloads, badge codes, pass windows, masked IDs (pure)
│   ├── screening.py        # watchlist matching (pure)
│   ├── booking.py          # overlaps, rules, free slots, repeats, release, utilisation (pure)
│   ├── occupancy.py        # on site, hourly peaks, overstays (pure)
│   ├── permits.py          # induction validity, permit states, checklists (pure)
│   ├── visits.py · access.py · facilities.py
│   ├── badges.py           # QR codes for badges (jinja)
│   ├── erpnext.py          # optional invoices for external bookings
│   └── notify.py · reports.py · demo.py · settings.py · roles.py
├── sg_setup/ sg_visitors/ sg_access/ sg_facilities/
├── www/visit.html          # the visitor's pass and pre-check-in
├── templates/emails/       # invitation, host arrival, parcel
└── tests/
```

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/SmartGate/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT. See [license.txt](license.txt).
