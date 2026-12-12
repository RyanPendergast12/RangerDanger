# Third-party notices

RangerDanger is licensed under [Apache-2.0](LICENSE). It uses the projects below, which keep their own licences. They are installed from
PyPI and npm and are not copied into this repository. Versions and licences were read from installed package metadata and
`package-lock.json` on 2026-12-12; the lock files are authoritative.

## Python, runtime

| Package | Version | Licence |
|---|---|---|
| [fastapi](https://github.com/fastapi/fastapi) | 0.168.0 | MIT |
| [uvicorn](https://github.com/Kludex/uvicorn) | 0.56.0 | BSD-3-Clause |
| [pydantic](https://github.com/pydantic/pydantic) | 2.14.4 | MIT |
| [pyserial](https://github.com/pyserial/pyserial) | 3.5 | BSD |
| [PyYAML](https://pyyaml.org/) | 6.0.4 | MIT |
| [httpx](https://github.com/encode/httpx) | 0.29.0 | BSD-3-Clause |
| [mcp](https://github.com/modelcontextprotocol/python-sdk) | 2.3.0 | MIT |

## Python, development and build

| Package | Version | Licence |
|---|---|---|
| [pytest](https://github.com/pytest-dev/pytest) | 9.2.0 | MIT |
| [ruff](https://docs.astral.sh/ruff) | 0.17.7 | MIT |
| [pip-audit](https://github.com/pypa/pip-audit) | 2.10.1 | Apache-2.0 |
| [hatchling](https://github.com/pypa/hatch) | not pinned | MIT |

## Dashboard, included in the built files

| Package | Version | Licence |
|---|---|---|
| [react, react-dom](https://github.com/facebook/react) | 19.3.1 | MIT |
| [uplot](https://github.com/leeoniya/uPlot) | 1.6.32 | MIT |
| [@fontsource/barlow, @fontsource/barlow-semi-condensed](https://fontsource.org/fonts/barlow) | 5.3.1 | OFL-1.1. Copyright 2017 The Barlow Project Authors |

## Dashboard, build and test only

| Package | Version | Licence |
|---|---|---|
| [vite](https://github.com/vitejs/vite) | 8.4.2 | MIT |
| [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react) | 6.3.1 | MIT |
| [tailwindcss, @tailwindcss/vite](https://github.com/tailwindlabs/tailwindcss) | 4.3.5 | MIT |
| [typescript](https://github.com/microsoft/TypeScript) | 7.0.2 | Apache-2.0 |
| [@playwright/test](https://github.com/microsoft/playwright) | 1.66.0 | Apache-2.0 |
| [@types/node, @types/react, @types/react-dom](https://github.com/DefinitelyTyped/DefinitelyTyped) | 26.6.12, 19.3.3, 19.3.0 | MIT |

## Indirect dependencies

Python: MIT, BSD, Apache-2.0, PSF, MIT-0 and MPL-2.0 (`certifi`). npm: MIT, Apache-2.0, OFL-1.1, ISC, 0BSD, BSD-3-Clause, BlueOak-1.0.0 and MPL-2.0 (12 packages, used
only at build time). No GPL, AGPL or LGPL licence was found in the metadata. On Linux, `uvicorn[standard]` also installs
`uvloop`, which was not installed on the Windows machine where this list was made.

**If you publish a built copy** (the `dist` folder or an installer), include the full licence texts of the packages it contains.
Outside sources of facts are listed in [docs/research/SOURCES.md](docs/research/SOURCES.md). Product and company names belong to their owners;
RangerDanger is not connected with Ford, OBDLink or any other company named here.
