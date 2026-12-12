# Sources

Consolidated from the research logs in [agents/](agents/). Everything was accessed on 2026-12-11. Each log gives the claim, the confidence and whether the source was
read in full. Facts were cited, not copied. SAE J1850, J1979 and J2178 are paywalled and **were not read**.

## Cited by detection rules

These keys are used in [`rules/sources.yaml`](../../rules/sources.yaml), which holds the links.

| Key | Source | Type |
|---|---|---|
| `FORD-OBDSM404` | Ford 2004 model year OBD system operation summary | Manufacturer; typical values, not this truck's calibration |
| `FORD-OWNER` | 2004 Ford Ranger owner guide | Manufacturer, hosted copy |
| `CARB-OBD2` | California OBD II regulation (2003 text) | Regulation |
| `DTC-LIST` | Delaware DMV trouble code list | Government list with a few scan errors |
| `ELM327-DS` | ELM327 data sheet | Manufacturer; true for genuine chips, less so for clones |
| `AA1-CHARGING`, `AA1-TRIM`, `AA1-MAF`, `AA1-O2`, `AA1-CAT`, `AA1-ECT`, `AA1-P17` | AA1Car articles | Trade |
| `MOTOR-TRIM`, `VSP-TRIM`, `GEARS-MAF` | Motor, Vehicle Service Pros and Gears magazines | Trade |
| `RANGERSTATION-CHARGING` | The Ranger Station charging guide | Enthusiast community |

## Vehicle and protocol

Full list with paths, S1 to S35: [agents/01-vehicle.md](agents/01-vehicle.md).

| Source | Used for |
|---|---|
| [NHTSA vPIC](https://vpic.nhtsa.dot.gov/api/) and [recalls](https://api.nhtsa.gov/recalls/recallsByVehicle?make=ford&model=ranger&modelYear=2004) | VIN patterns (wildcards only, no real VIN was sent), recall components |
| [Owner guide](https://www.therangerstation.com/resources/manuals/2004_ford_ranger_owners_manual.pdf) | Engines, towing tables, fuses |
| [charm.li service manual archive](https://charm.li/Ford/2004/) | Networks, connector, PID lists, reference values, charging. **Unofficial hosting, licence not established: cite facts only** |
| [Ford OBD summary](https://www.fordtechservice.dealerconnection.com/vdirs/diagnostics/pdf/OBDSM404.pdf) | Monitors, Mode `$06`, limits |
| [13 CCR 1968.2, 2003 text](https://arb.ca.gov/regact/obd02/fro1968-2.pdf) and [current text](https://www.law.cornell.edu/regulations/california/13-CCR-1968.2) | What a 2004 vehicle had to support |
| [OBD-II PIDs, Wikipedia](https://en.wikipedia.org/wiki/OBD-II_PIDs) | PID numbers, readiness bits |
| Owner forum posts, a 1995 Mustang project, and other secondary pages | Cross-checks only |

## Adapter protocol and simulator

| Source | Used for |
|---|---|
| ELM327 data sheets: [v2.2](https://www.elmelectronics.com/wp-content/uploads/2017/01/ELM327DS.pdf), [another copy](https://cdn.sparkfun.com/assets/learn_tutorials/8/3/ELM327DS.pdf) | Commands, errors, timing |
| [OBDLink reference manual, rev F](https://www.scantool.net/scantool/downloads/682/obdlink_frpm_f.pdf) | ST commands |
| [freediag](https://github.com/fenugrec/freediag), [python-OBD](https://github.com/brendan-w/python-OBD) | Read for facts. No code was taken |

## Hardware

Prices, stock and product links: [HARDWARE-COMPARISON.md](HARDWARE-COMPARISON.md). Main sources are the OBDLink product pages, its
[EX fault notice](https://www.obdlink.com/support/ex/obdlink-ex-can-error-7-2-1/) and FORScan's [site](https://forscan.org/) and forum.

## Software, MCP and AI

| Source | Used for |
|---|---|
| [MCP specification 2026-07-28](https://modelcontextprotocol.io/specification/2026-07-28), [Python SDK 2.3.0 docs](https://github.com/modelcontextprotocol/python-sdk/tree/v2.3.0/docs) | MCP server |
| [Claude Code MCP docs](https://code.claude.com/docs/en/mcp) | Client configuration |
| [llama.cpp server docs](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) | Local AI endpoint |
| [OWASP LLM01](https://genai.owasp.org/llm2026/llm012026-prompt-injection/), [prompt injection cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) | Prompt-injection defences |
| [Sigma rule](https://github.com/SigmaHQ/sigma-specification/blob/main/specification/sigma-rules-specification.md) and [correlation](https://github.com/SigmaHQ/sigma-specification/blob/main/specification/sigma-correlation-rules-specification.md) specifications, [Elastic detection rules](https://github.com/elastic/detection-rules) | Ideas for the rule format |

Other projects and their licences: [UPSTREAM-REPOSITORIES.md](UPSTREAM-REPOSITORIES.md).

## Weak or missing

- **Search snippets only, page not opened:** Edge 4x4 trims (cars.com), cranking voltage figures (Bosch, AutoSuccess), clone adapters that lack J1850 PWM wiring, refurbished laptop prices.
- **Summary only:** a 2003 Ranger bulletin; the bulletin itself was not available.
- **Not found:** a Ford copy of bulletin 03-16-1 (intake leaks), a Ford overheat limit, a FORScan licence agreement.
- **Not used:** a 2002 Ranger thermostat page that contradicts itself, and the 2007 owner guide.
