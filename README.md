# OpenELIS Global: Papua New Guinea distribution

This repository is the deployment package for OpenELIS Global in Papua New
Guinea. It is a Docker Compose stack that brings up the full OpenELIS system
(database, web application, FHIR API, front end, HTTPS proxy and analyzer
bridge) with the PNG configuration already in place.

It is written for the National Department of Health ICT staff who install and
run OpenELIS servers. Developer and release notes are at the end.

- [What you need](#what-you-need)
- [Choosing a version](#choosing-a-version)
- [Installing a server](#installing-a-server)
- [Administrator initialization](#administrator-initialization)
- [HTTPS with Let's Encrypt](#https-with-lets-encrypt)
- [Day-to-day operation](#day-to-day-operation)
- [Loading the PNG test catalog](#loading-the-png-test-catalog)
- [PNG configuration included](#png-configuration-included)
- [Analyzers](#analyzers)
- [For maintainers](#for-maintainers)

## What you need

| Item | Requirement |
|---|---|
| Operating system | Ubuntu Server LTS (22.04 or 24.04), 64-bit x86 (`amd64`) |
| CPU / memory | 4 cores and 8 GB RAM minimum |
| Disk | 50 GB free to start; plan for growth in results and backups |
| Software | Docker Engine with the Compose v2 plugin (`docker compose`), `git` |
| Network | Internet access during install to pull images; ports 80 and 443 reachable by users |
| Hostname | A DNS name for the server (for example `lab.health.gov.pg`) pointing at its public IP, for the Let's Encrypt certificate |
| Access | A user with `sudo` rights |

Check Docker is ready before you start:

```bash
docker --version
docker compose version
```

### Ports

The stack publishes these ports on the host. Only 80 and 443 need to be
reachable by lab users; firewall the rest.

| Port | Used by | Who needs it |
|---|---|---|
| 80, 443 | Web interface (HTTPS proxy); port 80 also answers Let's Encrypt checks | All users, and the internet for port 80 |
| 12000 | Analyzer bridge: the one shared ASTM listener every TCP analyzer connects to | Analyzers only |
| 8442 | Analyzer bridge API | Bound to 127.0.0.1 |
| 8080, 8443 | Web application (behind the proxy) | Bound to 127.0.0.1 |
| 8081, 8444 | FHIR API | Bound to 127.0.0.1 (set `LOCAL_BIND` in `.env` if a consolidated server must reach it) |

## Choosing a version

The Compose files pin exact image digests. Pulling again cannot silently change
what a checkout installs. This branch is a candidate until its fresh-install
validation and review are complete; there is no published PNG release yet.

For a released installation, select a reviewed tag from the
[Releases page](https://github.com/DIGI-UW/openelis-distro-png/releases).
Record the tag or commit used by each server. The instructions below describe
an **empty target**, not an in-place upgrade of an existing database.

## Installing a server

### 1. Get the release

```bash
git clone --branch <release-tag> https://github.com/DIGI-UW/openelis-distro-png
cd openelis-distro-png
```

Each release also has a downloadable tarball on the Releases page if the
server cannot reach GitHub directly.

### 2. Set site passwords

```bash
cp .env.example .env
nano .env
```

Set these four values for every real site:

| Variable | What it is |
|---|---|
| `OE_DB_PASSWORD` | Database password for the OpenELIS schema |
| `ADMIN_PASSWORD` | PostgreSQL superuser password (used at first start) |
| `OE_ADMIN_PASSWORD` | Password for the OpenELIS `admin` login |
| `ANALYZER_BRIDGE_PAIRING_CODE` | One-time code OpenELIS and the analyzer bridge pair with. Generate one: `openssl rand -hex 16` |

`OE_ADMIN_PASSWORD` must meet the OpenELIS password policy: 8 to 72
characters, only `A-Z a-z 0-9 _ $ # !`, at least one of `$ # !`, and two of
lowercase, uppercase and digit, for example `Lab#Pass2026`. A hyphen (`-`),
`@`, `%` or `*` will be rejected: OpenELIS does not start with an
administrator password its rule refuses. Prefer `#` or `!`. Docker Compose
and the HA scripts read a `$` in `.env` as the start of a variable, so a
password with `$` goes in single quotes: `OE_ADMIN_PASSWORD='Lab$Pass2026'`.

`.env` holds passwords. Never commit it or copy it anywhere unprotected.

### 3. Prepare folders

```bash
./scripts/fix-config-permissions.sh
```

Run it before the first start. It is safe to run again at any time.
Skipping it makes OpenELIS log `Failed to save checksums file` and reload
the whole catalog on every start.

Everything else is prepared automatically: the `init` service runs before
the other services on every `up` and creates `./data` (see
[Where the data lives](#where-the-data-lives)) with the right owners, and the
first time it generates this site's private internal certificate, keystores
and a separate random database-secret encryption key. Back up `data/tls` with
the database. The initializer never adopts an old database key or replaces
unknown TLS material; migration is a separate operation.

### 4. Start the stack

```bash
docker compose up -d
docker compose ps
```

Wait until `oe.openelis.org` shows `healthy`. The first start can take more than
20 minutes on a slower host while the database is created and the full PNG catalog is loaded. The health check allows
one hour for the first full standards import; do not restart a progressing import. OpenELIS
pairs with the analyzer bridge by itself on that first start, using
`ANALYZER_BRIDGE_PAIRING_CODE`.

### 5. Confirm startup and set up HTTPS

`init-admin` applies the configured administrator password once. `verify-admin`
must confirm that it works and that the published default is rejected before
the proxy starts. Both services should show `Exited (0)` in `docker compose ps -a`.

Follow [HTTPS with Let's Encrypt](#https-with-lets-encrypt). Until then the
proxy uses the site's private self-signed certificate and browsers show a
warning. Sign in at `https://<your-hostname>/` as `admin` with the password
configured in `.env`.

## Administrator initialization

Plain `docker compose up -d` initializes and verifies the administrator on a
fresh target. Later starts retain its password. Check it at any time with:

```bash
./scripts/set-admin-password.sh --check
```

If you change the password in Administration > Users, update `OE_ADMIN_PASSWORD`
in `.env` to match. To deliberately reset it to the configured value, run
`./scripts/set-admin-password.sh`. The Bridge uses its paired identity and
does not use the administrator's password.

## HTTPS with Let's Encrypt

The Ministry uses Let's Encrypt for server certificates. The distro includes
an overlay (`compose.letsencrypt.yaml`) and a script
(`scripts/generate-letsencrypt-certs.sh`) that request, install and renew
the certificate. Full reference: [docs/letsencrypt.md](docs/letsencrypt.md).

### Before you start

- The hostname (for example `lab.health.gov.pg`) has a DNS `A` record
  pointing at this server's public IP address.
- **Port 80** is open to the internet. Let's Encrypt checks it to prove you
  control the hostname. Port 443 is open to users.
- The stack is running (`docker compose ps` shows the proxy up).

### 1. Add the Let's Encrypt settings to `.env`

Uncomment the `LETSENCRYPT_*` block in `.env` and fill it in, and add the
`COMPOSE_FILE` line so every `docker compose` command uses the overlay:

```dotenv
LETSENCRYPT_EMAIL=ict-team@health.gov.pg
LETSENCRYPT_DOMAINS=lab.health.gov.pg
LETSENCRYPT_PRIMARY_DOMAIN=lab.health.gov.pg
LETSENCRYPT_CERT_NAME=lab.health.gov.pg

COMPOSE_FILE=docker-compose.yml:docker-compose.analyzers.yml:compose.letsencrypt.yaml
```

If a certbot already runs on the server itself and keeps a certificate under
`/etc/letsencrypt`, point the overlay at it instead of requesting a new one:
add `LETSENCRYPT_DIR=/etc/letsencrypt` and `CERTBOT_WEBROOT=` set to the
certbot's webroot, skip steps 2 and 3, and make sure its deploy hook runs
`docker restart openelisglobal-proxy`.

Use a shared team mailbox for `LETSENCRYPT_EMAIL`; expiry warnings go there.
To put more than one name on the certificate, list them in
`LETSENCRYPT_DOMAINS` separated by commas.

The `COMPOSE_FILE` line matters. Without it, a later plain
`docker compose up -d` (for example during an upgrade) starts the proxy
without the overlay and it falls back to the self-signed certificate.

### 2. Test without using up the quota

```bash
./scripts/generate-letsencrypt-certs.sh --dry-run
```

Let's Encrypt limits how many real certificates a hostname can get per week.
The dry run checks DNS, port 80 and the settings without counting against
that limit. Fix any error before going on.

### 3. Request the certificate

```bash
./scripts/generate-letsencrypt-certs.sh
```

### 4. Switch the proxy to the new certificate

```bash
docker compose up -d --force-recreate proxy
```

### 5. Check it

```bash
curl -I http://lab.health.gov.pg        # should redirect to https
curl -v https://lab.health.gov.pg/ 2>&1 | grep -i "issuer\|expire"
```

In a browser the padlock should show a valid certificate with no warning.

### Renewal

Let's Encrypt certificates last 90 days. Run the same script regularly; it
renews only when the certificate is close to expiry, and does nothing
otherwise. Add a weekly job to root's crontab (`sudo crontab -e`), adjusting
the folder to where you cloned the distro:

```cron
0 3 * * 1 cd /opt/openelis-distro-png && ./scripts/generate-letsencrypt-certs.sh >> /var/log/oe-letsencrypt.log 2>&1 && docker compose restart proxy
```

The proxy restart makes nginx load a renewed certificate. It takes a few
seconds and is scheduled for 03:00 on Mondays to avoid working hours. Check
`/var/log/oe-letsencrypt.log` after the first run.

## Day-to-day operation

### Status and logs

```bash
docker compose ps                                # is everything running?
docker compose logs -f oe.openelis.org           # web application log
docker compose logs -f openelis-analyzer-bridge  # analyzer bridge log
```

### Stop and start

```bash
docker compose stop        # stop, keeping all data
docker compose up -d       # start again
```

### Where the data lives

Everything the site must keep is in `./data` (the `DATA_ROOT` setting in
`.env`), not in Docker volumes:

| Folder | Contents |
|---|---|
| `data/db` | PostgreSQL database |
| `data/bridge` | Analyzer bridge: saved connections, profile revisions, undelivered results, pairing |
| `data/webapp` | Uploaded logos and attachments, report exports, search index, effective settings |
| `data/tls` | This site's internal certificate and keystores (browsers see the Let's Encrypt one) |
| `data/logs` | Web application and Tomcat logs |

Never delete `./data`. `docker compose down` (even with `-v`) leaves it alone.

### Updating the pinned installation

`./scripts/update.sh` fast-forwards the checkout when possible, backs up the
database, pulls the committed image digests and restarts. It does not resolve
new images behind moving tags. Review the target revision before updating.

This fresh-target candidate refuses unrecognized older TLS directories.
Do not use it as an automatic migration of a running installation.

### Backups

```bash
sudo ./scripts/backup.sh                    # writes ./backups/<timestamp>/
sudo ./scripts/backup.sh /srv/oe-backups    # or to a folder you choose
```

It must run with `sudo`, or the backup silently misses the analyzer bridge
state. The backup contains `.env`, so treat it as sensitive. Copy backups off
the server as part of the Ministry's disaster recovery plan.

Read [docs/backup-restore.md](docs/backup-restore.md) **before** restoring.
Restoring the database as the wrong user takes the site down.

### Upgrading to a new release

1. Take a backup: `sudo ./scripts/backup.sh`
2. Fetch and switch to the new tag:

   ```bash
   git fetch --tags
   git checkout <new-release-tag>
   ```

3. Pull the new images and restart:

   ```bash
   docker compose pull
   docker compose up -d
   ```

4. Wait for `healthy`, then log in and spot-check a recent order.

To roll back, check out the previous tag and run the same `pull` and
`up -d`. If the new version changed the database, restore the backup from
step 1.

### Troubleshooting

| Symptom | Fix |
|---|---|
| `Failed to save checksums file` in the log, catalog reloads every start | `./scripts/fix-config-permissions.sh`, then restart |
| Analyzer bridge fails to open its state store | `docker compose up -d init`, then `docker compose restart openelis-analyzer-bridge` |
| Analyzers page says OpenELIS is not paired | Enter `ANALYZER_BRIDGE_PAIRING_CODE` from `.env` on Admin > Analyzers |
| `admin` / `adminADMIN!` still works | `./scripts/set-admin-password.sh` |
| Browser shows a certificate warning after an upgrade | `COMPOSE_FILE` line missing from `.env`; add it, then `docker compose up -d --force-recreate proxy` |
| Let's Encrypt dry run fails | Check the DNS record points at this server and port 80 is open from the internet |
| A service keeps restarting | `docker compose logs <service>` and read the last error |

## Loading the PNG test catalog

The test catalog (tests, sample types, test sections, result options,
dictionary entries, panels) is loaded from CSV files at start-up. The files
live in:

```
configs/configuration/backend/<domain>/png-*.csv
```

The PNG catalog files are prepared by the catalog team (CPHL and DIGI). To
load a new or updated set on a server:

1. Take a backup.
2. Copy each file into its folder, replacing the existing `png-*.csv`
   (for example `tests/png-tests.csv`, `sample-types/png-sample-types.csv`,
   `panels/png-panels.csv`).
3. Fix permissions and restart the web application:

   ```bash
   ./scripts/fix-config-permissions.sh
   docker compose restart oe.openelis.org
   ```

4. Check the log for each file:

   ```bash
   docker compose logs oe.openelis.org | grep -i "configuration"
   ```

   You should see `Successfully loaded ...` for changed files and
   `unchanged (checksum matches). Skipping.` for the rest. Any error names
   the file and row; send it back to the catalog team rather than editing
   the file on the server.

Loading is safe to repeat: existing entries are updated, not duplicated.

**Units of measure on the pinned build.** The result components name 16
units (`copies/mL`, `x10^6/L`, `parasites/µL`, `Ratio` and others), shipped in
`backend/units-of-measure/`. OpenELIS loads that folder from builds with
OGC-1752 on; the pinned build does not. A server running on CPHL's database
already has these units. On a new database the log shows `unit of measure '...'
not found`, and the 39 result components that use those units are skipped
with their 15 limits and 4 terminology rows. They belong to 21 tests: Xpert
HIV-1 Viral Load XC, Urine Microscopy, Malaria Blood Film Examination, Malaria
Density Count, CSF Cell Count, CSF Glucose, CSF Protein, the EUROIMMUN and
InBios IgM tests, Blood Culture, and the water and food tests (coliform,
E. coli and HPC counts, free chlorine, turbidity). The log then reports 54
of the 4,371 result rows skipped, all on nine of those tests (Urine
Microscopy, Malaria Blood Film Examination, Xpert HIV-1 Viral Load XC, CSF
Cell Count, the four IgM tests and Blood Culture), because their component is
missing. This is resolved when the OpenELIS pin moves to a build with
OGC-1752.

### What ships in this repository

The distro includes the **CPHL test catalog**, generated from the CPHL test
workbook:

| File | Contents |
|---|---|
| `tests/png-tests.csv` | 394 tests |
| `sample-types/png-sample-types.csv` | 57 sample types |
| `test-sections/png-test-sections.csv` | 6 test sections |
| `test-results/png-test-results.csv` | 1,856 result definitions |
| `dictionaries/png-dictionary-entries.csv` | 734 result options, plus analyzer result options and demographic settings |
| `microbiology-cultures/png-microbiology-cultures.csv` | CPHL's culture atmosphere, quantity, reading and incubation-extension lists; OpenELIS then leaves out its own built-in lists |
| `panels/png-panels.csv` | 71 panels |
| `eqa-programs/png-eqa-programs.csv` | 13 EQA programmes CPHL runs or takes part in (malaria and AFB microscopy, HIV serology and viral load, measles and rubella serology, Xpert MTB/RIF and others) |

OpenELIS loads an EQA programme only when it names a provider. CPHL's export
names none for these three, so they are skipped with "Provider is required"
until CPHL adds their provider to `png-eqa-programs.csv`:

- Bacteriological Proficiency Testing
- HIV Viral Load Proficiency Testing
- HIV EID Proficiency Testing

> **Pending CPHL review.** This catalog has not yet been signed off by CPHL
> and must be reviewed before go-live. In particular:
>
> - LOINC codes and units of measure are blank (they are not in the source
>   workbook and were not guessed).
> - Sample type abbreviations, result types (numeric / text / select list)
>   and normal flags were generated and need checking.
> - Test names with brackets were simplified for the loader
>   (for example `Amikacin (AK)` is loaded as `Amikacin AK`).
>
> `roles/png-lab-roles.csv` is empty; lab roles use the OpenELIS defaults.

## External metadata packages

The existing initializer can install independently released metadata from
digest-pinned GHCR artifacts or checksum-pinned HTTPS packages. It verifies the release and places ordinary
files into the existing configuration tree; OE2 uses its normal catalog loading
and import reporting. The adapter is shared across metadata publishers and does
not require an application ZIP loader. Verified archives are cached under
`DATA_ROOT/webapp/reference-packages` for reuse on subsequent starts.

See [the release-pin instructions](configs/configuration-packages/README.md) for
the format and update procedure. The checked-in AMR pin selects package 2026.4,
which carries WHONET's organism, antibiotic and breakpoint tables for CLSI and
EUCAST 2024 to 2026, and downloads anonymously from public GHCR. Package loading and a local workflow acceptance
run must be verified against the selected application image before UAT.

The default image set includes AMR on top of the merged analyzer baseline.
No separate AMR Compose overlay is needed. The first full standards import can
exceed 30 minutes under amd64 emulation, so the application has a one-hour
startup grace period. A successful health check ends that grace immediately.
Subsequent starts skip unchanged configuration files. Imported standards remain inactive until an
administrator activates the edition for testing in Microbiology reference data.
The default is EUCAST `2026-2026.4`, the standard named in CPHL's AMR data
management procedure (G_90_SOP_26), supplied by
`configs/configuration/backend/microbiology-settings/png-amr.csv`. In **Admin →
Microbiology reference data → Breakpoint standards**, activate that exact edition
and use **Use as default** to change the preference later. Activation and default
selection are separate; loading both publishers does not choose between them.
The configuration file uses portable authority/version values and is reapplied
only when its contents change; ordinary restarts preserve administrator changes.
Existing tests retain their saved standard. CPHL confirms the standard and its
year before go-live.
Unsupported source rules remain explicitly unavailable for automatic interpretation.

**Sites on the 2026.2 pins.** This release supports new installations only.
Applying it to a site that already loaded the 2026.2 tables is not supported.

### Microbiology setup

The distribution ships:

| File | Contents |
|---|---|
| `microbiology-ast-panels/png-ast-panels.csv` | The 16 CPHL AST panels, one row per drug, with each disk drug's EUCAST disk content and the organisms each panel is the default for |
| `microbiology-organism-groups/png-organism-groups.csv` | The members of the organism groups that panels name as defaults |
| `tests/zz-png-amr-workflow.csv` | A **Blood culture** test that opens a microbiology case and is collected in sets, and a **Urine culture** test on Urine, MSU and In/Out Urine that opens a microbiology case |
| `dictionaries/png-amr-containers.csv` | Aerobic and anaerobic blood culture bottles as sample containers |
| `sample-types/png-sample-types.csv` | The `whonetCode` column gives the WHONET specimen code: `bl` for Whole Blood and Blood Culture, `sf` for CSF, `ur` for In/Out Urine, MSU and Urine. The `microbiologyIsolate` column marks Isolate as the sample type an isolate is referred out as |
| `program-reporting-tracks/png-program-reporting-tracks.csv` | Microbiology and Routine Testing orders show on microbiology cases and use the Bacterial reporting track, which the WHONET export takes. The **Water Quality Testing** programme (`WATER_QUALITY`, Environmental) is created if the site has no programme with that code, and shows on microbiology cases; an existing programme with that code keeps its name and domain |
| `organizations/png-organizations.csv` | **Queensland Pathology** as the reference laboratory (organization type `referralLab`), offered when a specimen or an isolate is referred out from a microbiology case |
| `tests/zz-png-referral.csv` and `test-results/zz-png-referral-test-results.csv` | An **Isolate referral** test on the Isolate sample type, the request sent with an isolate to the reference laboratory, with a text result for the reference laboratory's report |

A panel's default organisms are a species, a genus or an organism group; the
most specific match wins, so *Staphylococcus aureus* gets "AST - STAPH S.aureus"
and other staphylococci get "AST-Staph other". "AST-B.cepacia cx" and
"AST-MDR GN" are not defaults for any organism and are added by hand.

Do these once per laboratory, in the admin screens:

1. **Breakpoints**: activate the EUCAST `2026-2026.4` edition (Admin →
   Microbiology reference data → Breakpoint standards).
2. **Media**: in Inventory, add each culture medium (for example the aerobic
   and anaerobic blood culture bottles) as a Microbiology medium that tracks
   lots, receive its lots, and link it to the Blood culture and Urine culture
   tests in the Test Catalog with its incubation defaults.
3. **Gram stain**: choose the Gram stain test for the Microbiology lab unit
   (Admin → Lab Units Editor).

To check before go-live:

- **Disk content.** A disk-specific zone breakpoint requires matching disk content.
  A breakpoint without a disk constraint remains general. The panels use EUCAST
  disk contents: penicillin 1 unit, ceftazidime 10 mcg, piperacillin/tazobactam
  30/6 mcg, vancomycin 5 mcg, nitrofurantoin 100 mcg, and ampicillin 2 mcg and
  amoxicillin/clavulanic acid 2/1 mcg where EUCAST sets them (enterococci,
  *H. influenzae*, viridans streptococci). CPHL must confirm it stocks these disks.
  Amoxicillin has no disk content, so its zone results show No breakpoint.
- **Clinical indication.** When a technician starts an AST run, they choose the
  indication from the request under **Clinical indication**: **Meningitis**,
  **Endocarditis**, **Neither**, or **Not stated**. EUCAST sets different
  breakpoints by indication for some panel drugs. With **Not stated**, these show
  No breakpoint: ceftriaxone, ciprofloxacin and meropenem for Enterobacterales
  (including *Salmonella* and *Shigella*), meropenem for *Pseudomonas* and
  *Acinetobacter*, ampicillin and ceftriaxone for *H. influenzae*, and ampicillin
  for viridans streptococci. Spinal fluid always uses the meningitis breakpoints.
  The indication cannot be changed on a run; to correct it, start a new run.
- **Drugs without a EUCAST disk breakpoint.** These show No breakpoint whatever
  is read: chloramphenicol for Enterobacterales, staphylococci and
  *S. pneumoniae*; vancomycin disks for staphylococci; penicillin for
  coagulase-negative staphylococci; ceftriaxone and the oxacillin screen for
  *S. pneumoniae*; nitrofurantoin except for *E. coli* and enterococci in urine;
  azithromycin for *Salmonella* and *Shigella*; gentamicin for *Pseudomonas*;
  ceftazidime and piperacillin/tazobactam disks for *Acinetobacter*; every drug
  on "AST-B.cepacia cx". CPHL decides whether to test these by MIC or change the
  panels.
- **Package version.** The pinned 2026.4 package carries WHONET's breakpoints
  with their disk contents. Unsupported contexts still show No breakpoint. The
  default edition in `microbiology-settings/png-amr.csv` matches the package:
  `2026-2026.4`.
- **Streptococcus groups.** `png-organism-groups.csv` lists 12 of WHONET's 32
  viridans streptococci and 8 of its 20 beta-haemolytic streptococci. The
  others, such as *S. vestibularis* and beta-haemolytic groups E and F, get no
  default panel; the technologist chooses one when starting AST. These lists,
  the AST-GN rods genera, and the urine culture test are starting defaults for
  CPHL to adjust. A panel's organisms are under **Default for** in Admin →
  Microbiology reference data → AST panels.
- **Culture tests.** Blood culture and Urine culture open a microbiology case.
  The existing "Microbiology Culture Result" test does not.

## PNG configuration included

| Setting | Value | File |
|---|---|---|
| Patient address | Province and District as dropdowns (22 provinces, 90 districts), then LLG and Village / Ward as free text | `address-hierarchy/png-levels.csv`, `png-values.csv` |
| Phone numbers | Optional `+675`, then 8-digit mobile (`7XXX XXXX`, `8XXX XXXX`) or 7-digit fixed line (`XXX XXXX`); international numbers accepted in `+CC` form | `site-information/png-site-information.csv`, `configs/properties/SystemConfiguration.properties` |
| Interface language | English (Papua New Guinea) as the default, plus English | `locales/png-locales.csv` |

Address and phone settings can be adjusted later in the application under
Administration.

## Analyzers

The Bridge is included, pinned to the image published with the pinned
OpenELIS build, so the two share one activation contract.
It reads analyzer messages, interprets values and controls, and sends an
unambiguous FHIR bundle. OpenELIS owns local test/answer mapping, specimen
placement, review and import. PNG adds no second parser or hash gate.

TCP analyzers share port 12000. It is bound to loopback until the operator sets
`ANALYZER_LISTEN_ADDRESS` to the server's analyzer-network address and
`ANALYZER_ALLOWED_SOURCES` to the instruments' source IPs or CIDRs. A saved
connection's host or sender name selects the instrument; it does not grant
network access. Start with observed source addresses and confirm admission
with a test message before connecting instruments for routine use.

The shipped [PNG catalog](configs/analyzer-catalog/README.md) contains GeneXpert,
BD EpiCenter and Bruker MALDI Biotyper types, with results upload only. Pair
through the one-time `ANALYZER_BRIDGE_PAIRING_CODE`, or enter the Bridge's
generated code in OpenELIS. Saved connections and the pairing identity remain
under `data/bridge` across restarts. With images that support verified
pairing, OpenELIS reads the bundled Bridge's public certificate from the
read-only `bridge-public` volume before sending the code. After a certificate
replacement, a Global Admin must confirm the replacement and pair again.

File-based analyzers are optional. For one, set `ANALYZER_HOST_MOUNT` to an
existing absolute directory and append `compose.analyzer-files.yaml` to
`COMPOSE_FILE`, then configure a FILE-capable profile and connection to read
`/data/analyzer-drops`. The three shipped PNG profiles use TCP/IP. Only the
Bridge sees this read-only directory. The ordinary TCP setup needs no `/mnt`
sharing or host file-drop directory.

Clinical mapping gaps and instrument acceptance remain explicit in the
[catalog notes](configs/analyzer-catalog/README.md). Synthetic tests verify
software behavior; they do not certify a physical instrument.

## For maintainers

### Versioning

Every default image reference includes its registry digest. The Analyzer
Bridge is the image published with the pinned OpenELIS build and carries its
tag: OpenELIS activates analyzers only on the Bridge of its own build, and
`check-release-pins.sh` refuses any other Bridge. To move to a published Docker
Hub release, resolve a proposed set before review (this replaces both combined
candidate application images, the Bridge and the support-service pins):

```bash
./scripts/pin-versions.sh <oe-tag>
./scripts/check-release-pins.sh
git diff docker-compose.yml docker-compose.analyzers.yml
```

Update [image provenance](docs/image-provenance.md), validate the proposed set,
and commit it. With no arguments, `pin-versions.sh` only checks existing pins.

The Release workflow takes `distro_version`, `base_ref`, `draft` and
`prerelease`. It validates and tags exactly that commit, builds its archive
and prepares notes containing the exact images. It never refreshes pins or
creates an unreviewed release-only commit.

### Catalog loading details

`ConfigurationInitializationService` loads every `*.csv` in each domain
folder (the `png-` prefix is a naming convention, not a filter) and records a
SHA-256 checksum per file name so unchanged files are skipped on later
starts. OpenELIS also supports instance-scoped overlays via
`OPENELIS_CONFIGURATION_INSTANCE_ID`
([source](https://github.com/I-TECH-UW/OpenELIS-Global-2/blob/develop/src/main/java/org/openelisglobal/configuration/service/ConfigurationInitializationService.java#L125-L145));
this distro does not use them.

### Development and testing

Run the distro checks locally (Docker and Java 21 are required for runtime checks):

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
PNG_TEST_SECURITY=1 python3 -m unittest discover -s tests -p test_install_security.py -v
./scripts/check-analyzer-profiles.sh
./scripts/check-release-pins.sh
```

The profile check executes the exact pinned Bridge's catalog, parser and FHIR
renderer against synthetic normal, control and failed-run messages. The
security checks create isolated temporary Docker volumes and remove them
afterward. Full fresh-install acceptance additionally requires startup,
administrator verification, pairing, result delivery and restart retention.

[docs/template-source-inventory.md](docs/template-source-inventory.md)
classifies which files are generic and which are country-specific, for
extracting a shared distro template.
