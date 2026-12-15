# PCB-JLC-Design · PCB Design with JLCEDA Pro

[简体中文](README.md) | **English**

A reusable AI-assisted workflow from board requirements and interactive schematics to native JLCEDA Pro projects.

Author: 春之雪 (C29999) · [MIT License](LICENSE)

#嘉立创EDA AI生态热身赛

`pcb-jlc-design` is a Codex Skill for development boards, controllers, interface boards, and sensor boards. It organizes requirements analysis, MCU and component selection, pin and power budgeting, schematic design, PCB implementation, verification, and handoff into a reusable workflow, with Python tools, HTML/SVG templates, and a complete example project.

The current development repository is [C29999/pcb-jlc-design.2.0](https://github.com/C29999/pcb-jlc-design.2.0). The skill invocation name is `pcb-jlc-design`.

Most detailed guides and demo pages are currently in Chinese. This README provides the English overview and usage instructions; existing file names are preserved in links and commands.

## What it provides

| Capability | Main deliverables |
| --- | --- |
| Requirements and hardware architecture | Peripheral list, editable SVG system diagram, HTML architecture page, MCU selection rationale |
| Pin and power planning | GPIO/interface allocation, power tree, load budgets, and open questions |
| Interactive schematics | One full-board SVG, left navigation, functional sections, actual wires, cross-module net highlighting, endpoint inspection, and copying |
| Native JLCEDA implementation | Native project operations through an available CLI/MCP connection, component and footprint mapping, placement, routing, saving, and readback |
| Consistency checks | Pin-by-pin JSON netlist comparison, SVG wire geometry checks, and HTML delivery checks |
| Verification and handoff | Static checks, revision-specific simulations, native rule checks, execution records, and outstanding work |
| Soldering and staged tests | Two-sided component navigation, assembly order, separate soldering/test records, and evidence-based purchasing traceability |

Start with a new board or continue from an existing stage:

Requirements and peripherals → SVG architecture → Pin and power budgets → Components and footprints → Schematic → Verification → PCB → Manufacturing outputs → Prototype testing.

MCUs, pin numbers, voltages, components, mechanical dimensions, and manufacturing rules must be confirmed for each board. The generator packages existing drawings and connection data; it does not select a circuit or automatically produce a fabrication-ready design.

## Quick start

### 1. Get the project

Use a checkout directory that matches the skill name:

```sh
git clone https://github.com/C29999/pcb-jlc-design.2.0.git pcb-jlc-design
cd pcb-jlc-design
```

### 2. Explore the complete demo (optional)

Open the [boat controller demo homepage](demos/boat-controller/index.html) in a local browser to explore the architecture, schematic, component selection, and PCB pages. Viewing the generated pages requires no server, Node.js, or Python. GitHub displays HTML source in its file viewer, so clone or download the repository and open the files locally.

See the [demo README](demos/boat-controller/README.md) for revisions, dependencies, rebuild instructions, and known issues.

### 3. Run the three offline cases (optional)

Requires **Python 3.10+** and its standard library only. No EDA installation, model API key, or third-party Python package is needed. Run from the repository root:

```sh
python -X utf8 scripts/run_contest_cases.py --case all --out ../pcb-contest-cases
```

The output directory must not already exist. Choose a new directory for each run. Replace `python` with your system's Python 3 command if needed.

| Case | What it checks | Expected result |
| --- | --- | --- |
| 01: Complete schematic | Generate a full-board reader from synthetic SVG/JSON inputs | Produce HTML with left navigation and pass the drawing checks |
| 02: Pin/net change | Change test pin `J1.1` from `3V3` to `INPUT_CHANGED` | Identify exactly one changed pin and the two affected nets |
| 03: Disconnected wire | Move a wire start away from the `U1.3` pin endpoint | Detect `unwired_pin` and reject the invalid HTML delivery |

All three cases are expected to report `passed`. For case 03, passing means the fault was detected correctly. Results are written to `../pcb-contest-cases/summary.json`; the case 01 page is at `../pcb-contest-cases/01/site/schematic.html`.

These cases use synthetic circuits and verify tool behavior only. They do not call a model or EDA, validate a real circuit, or exercise browser interactions. See the [case guide](competition/README.md) for individual commands and criteria.

## Use as a Skill

Place the complete repository in your Codex skills directory with the following structure. You can also point a task directly to this repository's `SKILL.md`:

```text
skills/
└── pcb-jlc-design/
    ├── SKILL.md
    ├── agents/
    ├── assets/
    ├── references/
    ├── scripts/
    ├── tests/
    ├── competition/
    └── demos/
```

Example invocation after installation:

```text
Use $pcb-jlc-design to continue from the current stage of this board project.
```

For a new board:

```text
Use $pcb-jlc-design to define the requirements, architecture, and power budget
for a new sensor board. Follow the demo's HTML/SVG delivery format, select the
MCU and allocate pins based on this board's peripherals, and list missing
parameters as open questions.
```

For an existing project, specify a scope such as reviewing schematics and footprint mappings, completing placement only, or comparing netlists after a particular change. Create a [project record](assets/project-record.md) for each board to track scope, input revisions, constraints, decisions, evidence, and open items.

Documentation, HTML generation, and netlist comparison can run offline. Editing native projects requires a local JLCEDA Pro installation and a working CLI/MCP connection. This repository does not distribute the EDA application or connection bridge. See [JLCEDA operations](references/lceda-operations.md) for connection, saving, and readback procedures.

### Two PCB delivery modes

Copy one prompt and replace the three bracketed fields.

**Mode 1 — Review the design before opening EasyEDA Pro**

```text
Use $pcb-jlc-design to design a board for [purpose and functions], powered by [voltage and source], with [dimensions, connector locations, or reference image]. First work offline and send me an HTML schematic of the whole board and a PCB placement sketch. Show the board outline, mounting holes, connectors, and orientation of key components. Wait for my explicit approval before opening EasyEDA Pro. Then create the native schematic and PCB, finish placement, assign the trace width rules, and check the board. Hand it over for me to route manually.
```

**Mode 2 — Complete the board in one pass**

```text
Use $pcb-jlc-design to design a board for [purpose and functions], powered by [voltage and source], with [dimensions, connector locations, or reference image]. Start directly in EasyEDA Pro. Use subagents for part selection, schematic design, and placement. Set the preferred width of ordinary signals to 6 mil and assign widths to other nets from their design conditions. I will route the board manually. Save and reopen the project, verify the netlist, and review the DRC results. Deliver the editable native project, HTML schematic, BOM, and check results.
```

### What does a one-sentence board request deliver?

A request such as "Make an 8051 LED chaser board" starts a workflow whose default endpoint is **a completed schematic and placed PCB, ready for routing**. The agent selects a documented MCU variant for the actual requirements and resolves critical power, interface and programming ambiguities. Resistors and capacitors still prefer 0603; the 8051 family name does not establish a package or pinout.

The handoff includes an editable native project with schematic, placed PCB and library dependencies; HTML architecture and interactive schematic pages; SVG and connection data; BOM and pin-to-pad mapping; native netlists, placement screenshots, reports, source and operation logs. Board outline, rules, footprints, networks and placement must be implemented and independently reopened before declaring this stage complete. Expected unrouted nets remain; routing, copper pours, final DRC and manufacturing review are still required.

New CLI templates support first import into an empty PCB, placement with baseline checks, native pad/ratline/DRC readback, and saving every schematic page plus the PCB before whole-project export. See the [routing-stage handoff guide](references/ready-for-routing.md) for parameters and acceptance criteria. Circuit decisions and placement planning still require actual engineering work.

This update has offline software checks only. No LED chaser board was tested; previously observed export-permission and independent-reopen failures remain pending validation. Reliable end-to-end native delivery has not yet been demonstrated.

### Placement and routing methods

New boards follow the user's mechanical preference: **make the outline as compact as practical and place one M3 screw mounting hole at each of the four corners**. Reserve fastener and tool clearance before reducing the outline, while preserving electrical, thermal, routing and assembly requirements. Record final dimensions, area and the constraints preventing further reduction. Choose finished hole diameter and tolerance from the actual hardware and fabrication conditions; M3 does not directly specify a 3.0 mm hole. Existing enclosure, outline and hole-position requirements take precedence. See the [mechanical placement workflow](references/pcb.md#紧凑板框与四角m3固定孔) for native-hole readback and handoff requirements. This change updates instructions and record templates; actual board validation remains pending.

The [PCB workflow](references/pcb.md) now includes methods distilled from an inspected board: use actual pins and nets to choose component orientation and routing corridors, place decoupling around supply pins and return paths, verify net-class/differential-pair/timing-group membership and effective rules, then fan out, route by group and layer, tune lengths, and read back within the authorized scope. The [routing-plan template](assets/routing-plan.md) records constraint sources, plans, actual results, and length/delay measurement coverage.

Simple controllers use only relevant steps. Resistors and capacitors still prefer 0603; reference-board layer counts, fine tracks, and small packages are not defaults. The default ready-for-routing handoff stops after placement and corridor planning. These changes improve instructions and record templates; they add no autorouting algorithm and have not undergone new native-board or hardware validation.

The workflow and planning template also cover assembly processes, termination placement, thermal and sensitive regions, test access, coupling checks, and verification after copper fill. Article-based trace, hole, and spacing values require board-specific justification. See [sources and applicability](references/layout-routing-sources.md) for reading status, manufacturer references, and heuristics that were not adopted as defaults.

Selected sections and key figures from ten user-provided PDFs inform two conditional guides: [power loops and sensing](references/pcb-power-layout.md) and [high-speed channels](references/pcb-high-speed.md). They cover switching loops versus SW nodes, feedback/Kelvin pickup and thermal paths, channel budgets, local skew compensation, via stubs and pad discontinuities. Optional planning fields record the evidence. Simple LED boards do not inherit PCIe rules; 0603 imperial remains the passive preference, with documented exceptions for specific high-speed parts.

The [reading record](references/layout-routing-library.md) lists page coverage, versions, SHA-256 fingerprints, translation discrepancies and scope limits. One CAJ file remains unread. Source PDFs/CAJ are not redistributed. That literature review changed instructions and record templates only; its checks covered format, links and installation consistency, with no demo, native EDA, simulation or hardware tests.

### Placement and selection improvements from the FOC case

The user's FOC transcript and existing R05/R06/R08 reports inform a [case review](references/cases/2026-12-10-foc-layout-selection.md) and these changes:

- **Selection:** distinguish the full orderable MPN, manufacturer package and EDA binding. The [BOM template](assets/bom.csv) separates identity, mapping, electrical and mechanical status from expected/actual PCB presence. A [pin-to-pad table](assets/pin-pad-map.csv) covers merged pads and standalone wire pads. Passives still prefer 0603; case-specific power parts and operating conditions are not defaults.
- **Placement:** plan against the current user-defined outline and actual pins; validate one repeated channel before replicating it. Compare critical endpoints, individual long ratlines, crossings/congestion and passive alignment separately, including regressions. Space underneath modules needs height and through-hole evidence; direct wire connections need real nets and soldering access.
- **Code:** `place-pcb.js` now requires `baseline.document/source` and stops stale plans when source-visible constraints such as the outline or fixed neighbours change. Partial failures retain attempt records without replay. Existing argument files must follow the [updated contract](references/ready-for-routing.md#模板参数); source checks are not an atomic concurrency lock.

All 26 PCB-template offline checks passed, including six new regression tests. Format, links and CSV structure are checked; installed files are hash-checked after synchronization. No FOC project edits, demos, native EDA, simulations or hardware tests were performed. Historical reports do not count as new native or competition acceptance; actual placement results await user retesting.

### Improve the Skill through user testing

You can specify: "Only update the Skill; I will test and report problems." The agent updates instructions, templates, or scripts, performs agreed offline checks, and delivers the revised version. Native EDA, browser, or hardware checks assigned to the user remain pending user retest. Describe the action, expected behavior, and observed result; include any available error, screenshot, or log without having to complete a reporting form.

See the [feedback workflow](references/feedback.md). A small board such as an LED chaser can be the user's test project, with its own confirmed components and electrical parameters. Running the full demo or competition cases is optional. Software regression results, user reports, and native/hardware acceptance are recorded separately.

### Two-sided soldering assistance and staged tests

The [soldering guide](references/soldering-assistant.md) covers both board faces, part and pin details, polarity, net navigation, assembly order and progress recovery. Inspect each part with power off. After a group is complete, check the test prerequisites and record measurements separately from assembly progress.

To find a part bag or supplier, match the designator, full MPN, package and LCSC part number across the BOM, supplier lists and order records. Report allocation, ordering, payment, shipment and receipt separately. Use the [prompts](assets/prototype-review-prompts.md) and [record template](assets/prototype-test-record.md) for either workflow.

Use these instructions and templates with the project’s existing data and page generator. Hardware results require measurements on the actual board.

## Tools

Run the following commands from the repository root. Replace `../my-board/`, `before.json`, and `after.json` with actual project paths. The linked guides define the input formats and check coverage.

### Drive the native CLI directly

The Python entry point calls the installed desktop CLI without an MCP server:

```sh
python -X utf8 scripts/lceda_cli.py detect --out ../eda-log/01-detect
python -X utf8 scripts/lceda_cli.py doctor --out ../eda-log/02-doctor
python -X utf8 scripts/lceda_cli.py sessions --out ../eda-log/03-sessions
```

Use `--cli` with the detected executable when it is not on PATH or when multiple editions exist. The runner records commands, frozen JavaScript/arguments, raw output and hashes; it checks explicit canvas or Source targets and never automatically retries writes. See the [CLI guide](references/cli-runner.md).

Resistors and capacitors prefer **0603 imperial (1608 metric)** unless an existing design, an explicit choice, or electrical/thermal requirements dictate otherwise. The [preferred-parts index](references/preferred-parts.md) contains three historically queried passives and a read-only JavaScript template that deduplicates C codes and checks library identities and listed properties in batches. Reuse results for repeated parts within a task; this index is not an importable offline library or proof of electrical suitability or pin-to-pad mapping.

The [December 9, 2026 native smoke test](competition/evidence/cli-smoke-20261209/README.md) verified resistor placement, Source wires, two expected pin/net changes and native region rendering. Project export failed with a permission error, independent reopening failed, and two dangling-wire warnings remain. This is not a completed board or an A/B/C model acceptance run.

### Connect JLC Open Platform (business queries)

The Python read-only adapter implements official JOP signing, Windows user-bound encrypted credentials, explicit business-result checks, and redacted receipts. This is separate from EDA CLI footprint selection and drawing. Only two observed PCB order-query paths are currently allowed; product, inventory, and SMT endpoints are not included.

Enter the AppID, AccessKey, and matching SecretKey in your own terminal. Input is hidden and credentials are stored outside the repository:

```sh
python -X utf8 scripts/jlc_open.py configure
python -X utf8 scripts/jlc_open.py doctor
```

`doctor` checks configuration only and does not claim a connection. Obtain request fields and the success code from the authorized API's current documentation before the first call; see [Open Platform integration](references/jlc-open-platform.md). Thirteen offline checks passed on December 9, 2026, including the official signing vector and Windows encrypted storage. Live authentication and business calls remain pending local configuration.

### Generate an interactive schematic

Prepare a single full-board SVG and connection JSON that follow the input contract, then check and package them:

```sh
python -X utf8 scripts/check_schematic_delivery.py --svg ../my-board/board.svg --data ../my-board/connections.json --report ../my-board/drawing-check.json
python -X utf8 scripts/build_html_schematic.py --svg ../my-board/board.svg --data ../my-board/connections.json --out ../my-board/site/schematic.html
```

The output includes HTML, CSS/JS, a standalone SVG, connection JSON, and a check report. Keep the companion files together when sharing or moving the page. The generator rejects inputs that fail the drawing checks. Use `--overwrite` explicitly when rebuilding confirmed derived files.

The reader supports zooming, panning, module navigation, reference/net search, net highlighting, endpoint inspection, and copying net names, endpoint tables, component information, and existing LCSC C codes. Optional `--scheme` and `--pcb` arguments link to architecture and PCB pages; each path must reference an existing HTML file within the output directory.

See [HTML delivery](references/html-delivery.md) for fields, SVG annotations, templates, and interaction acceptance checks.

### Compare logical netlists

```sh
python -X utf8 scripts/compare_netlists.py before.json after.json --out audit.json
```

The tool leaves its inputs unchanged and compares added/removed components, supported identity/property fields, pin names and nets, and net endpoint sets. Exit code `0` means no differences in the compared fields, `1` means differences were found, and `2` means an input or output error.

Matching uses references by default. Add `--match-by stable-id` when both inputs share an identity system and every component has an explicit stable ID. Renames are then reported separately without false component or network changes; missing, duplicate, or conflicting IDs are errors.

It accepts JSON netlists using the documented schema. Other EDA formats require an explicit field mapping first. See [netlist auditing](references/netlist-audit.md) for input examples, field coverage, and report structure.

## Complete example project

The [boat controller demo](demos/boat-controller/README.md) includes architecture, pin planning, component selection, HTML/SVG schematics, JSON/TEL/BOM outputs, a PCB placement illustration, simulations, and a native JLCEDA `.epro` snapshot. Use it to learn the workflow or continue an existing design stage.

Keep its two revisions separate:

| Item | Rev F pages, generators, and simulations | Later native project snapshot |
| --- | --- | --- |
| Power component U902 | TPS62132RGT | TPS563201DDCR |
| PCB state | Placement illustration without routing | Actual placement, tracks, vias, and copper areas |
| Verification coverage | Static checks and behavioral/DC simulations for Rev F | Historical DRC report contains 233 entries; production acceptance is incomplete |

The older simulations do not cover the later native power circuit replacement. The example is not ready for fabrication. See the [native project notes](demos/boat-controller/native/README.md) and [handoff gaps](demos/boat-controller/docs/handoff.md).

To rebuild the demo, install **Node.js 24+** and **Python 3.10+**, then run from the repository root:

```sh
cd demos/boat-controller
npm ci --ignore-scripts
npm run build
npm test
python -X utf8 scripts/check_native_archive.py
```

The build uses the lockfile's `jsdom` development dependency. Simulations additionally require ngspice 47; plotting dependencies and execution steps are described in the [simulation guide](demos/boat-controller/docs/simulation.md). Example board parameters are not defaults for other projects.

## Repository guide

| Path | Contents |
| --- | --- |
| [SKILL.md](SKILL.md) | Skill entry point, stage routing, and delivery requirements |
| [agents/openai.yaml](agents/openai.yaml) | Codex display name and default prompt |
| [references/architecture.md](references/architecture.md) | Architecture, MCU selection, pin and power budgets |
| [references/schematic.md](references/schematic.md) | Component evidence, footprints, and schematics |
| [references/html-delivery.md](references/html-delivery.md) | HTML/SVG templates, data contract, and acceptance checks |
| [references/lceda-operations.md](references/lceda-operations.md) | Native EDA connection, editing, saving, and readback |
| [references/pcb.md](references/pcb.md) | Placement, stackup, rules, routing, and silkscreen |
| [references/pcb-power-layout.md](references/pcb-power-layout.md) | Switching loops, feedback, thermal paths and Kelvin sensing |
| [references/pcb-high-speed.md](references/pcb-high-speed.md) | High-speed channels, local matching, vias and pad discontinuities |
| [references/layout-routing-library.md](references/layout-routing-library.md) | Local reading coverage, fingerprints and applicability |
| [references/verification.md](references/verification.md) | Static checks, simulations, hardware tests, and handoff |
| [references/prototype-validation.md](references/prototype-validation.md) | Manufacturing revisions, checks on both assembly sides, first-board tests, and issue closure; includes a [record template](assets/prototype-test-record.md) and [maintenance/review prompts](assets/prototype-review-prompts.md) |
| [references/soldering-assistant.md](references/soldering-assistant.md) | Two-sided soldering UI, assembly/test state, progress backups, measurement guidance and purchasing evidence |
| [references/netlist-audit.md](references/netlist-audit.md) | JSON netlist comparison tool |
| [references/agent-evidence.md](references/agent-evidence.md) | Input preparation and evidence checks for real model runs |
| [assets/](assets/) | HTML reader, project records, pin tables, BOM, and handoff templates |
| [scripts/](scripts/), [tests/](tests/) | Python tools, synthetic circuits, and regression checks |
| [competition/](competition/README.md) | Competition objectives, offline cases, real agent cases, and video outline |
| [demos/boat-controller/](demos/boat-controller/README.md) | Complete boat controller example |

## AI competition and execution evidence

The project plans to enter the **AI Agent track (Agent Skill / Workflow)** of the JLCEDA AI ecosystem warm-up competition. The demonstration follows requirements and architecture → a single interactive schematic → a native JLCEDA project → save/readback and net verification. Tools and offline cases are available; real model/native EDA end-to-end evidence and the demonstration video remain outstanding. No completed competition acceptance or full model-provider validation is claimed.

Use the following helpers for real runs. `probe` requires an installed CLI. Before `prepare`, create a dedicated input directory following the [preparation guide](references/agent-evidence.md) and [agent cases](competition/agent-cases.md). Output directories must not already exist:

```sh
python -X utf8 scripts/agent_evidence.py probe --out ../eda-probe
python -X utf8 scripts/agent_evidence.py prepare --case A --inputs ../board-case-a --out ../openai-case-a
```

After the model actually executes the task, saves the native project, and the run details are recorded in `run.json`, check the materials:

```sh
python -X utf8 scripts/agent_evidence.py check ../openai-case-a/run.json
```

`prepare` only freezes inputs and creates a `not_run` record. `check` verifies fields, references, and hashes; it does not certify electrical correctness. Ordinary board development does not require competition records.

See the [acceptance checklist](competition/acceptance.md) for objectives and gaps, and [competition adaptation](references/competition.md) for rule sources and development history. Historical examples, work added during the competition, and actual model runs are recorded separately, with the real commit history preserved.

## Development checks

Run the Python regression checks from the repository root:

```sh
python -X utf8 -m unittest discover -s scripts -p "test_*.py" -v
python -X utf8 -m unittest discover -s tests -p "test_*.py" -v
```

Automated reader browser checks additionally require Playwright for Python and a local Chrome/Edge installation. Replace the browser path with the actual executable and use a separate output directory:

```sh
python -X utf8 tests/check_reader_browser.py --browser "/path/to/chrome-or-edge" --out ../reader-browser-check
```

The browser checks use synthetic circuits and stub clipboard APIs; they do not verify the operating system clipboard. Viewing and generating normal HTML deliverables does not require these browser test dependencies.

Before submitting changes, check local documentation links and Skill reference paths, and review changes for private project files, account details, tokens, or purchasing information. If `skill-creator` is available in your environment, its `scripts/quick_validate.py` can also validate the skill format.

## Verification boundaries

HTML/SVG expresses a design, JSON/TEL describes logical connections, and SPICE evaluates behavior under the chosen models. These artifacts alone do not prove that a native project was saved, footprints were bound, or hardware works. Production handoff still requires native save/readback, pin-to-pad mapping, ERC/DRC, manufacturing outputs, and the necessary hardware tests for the same revision.

Each delivery records actual check coverage, input revisions, and unfinished work, distinguishing static checks, simulations, and hardware measurements.

## License

Original code and documentation are provided under the [MIT License](LICENSE). Bundled official CLI detectors retain their [Apache-2.0 license and provenance](third_party/easyeda-cli/UPSTREAM.md). See the demo's [third-party notices](demos/boat-controller/THIRD_PARTY_NOTICES.md) and [provenance record](demos/boat-controller/docs/provenance.json) for third-party materials and sources.

Copyright (c) 2026 春之雪 (C29999)
