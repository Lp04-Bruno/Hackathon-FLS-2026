# Third-Party Software and License Overview

This document summarizes the main third-party libraries, SDKs, frameworks, and external services used in **Aline AI Core**.

It is intended as a practical hackathon submission overview, not as legal advice.  
Before commercial distribution or long-term productization, all licenses and upstream notices should be verified again against the original projects.

## Scope

This list focuses on:

- direct backend dependencies
- direct frontend dependencies
- important runtimes and external services used by the project

## Backend Dependencies

| Component | Version in current environment / repo | Purpose | License |
| --- | --- | --- | --- |
| Python | project runtime | backend runtime | PSF License |
| FastAPI | 0.135.3 | web API framework | MIT |
| Uvicorn | 0.44.0 | ASGI server | BSD-3-Clause |
| google-genai | 1.71.0 | Gemini API SDK | Apache-2.0 |
| google-adk | 1.28.1 | agent tooling / orchestration support | Apache-2.0 |
| PyGithub | 2.9.0 | GitHub API access | LGPL-3.0 |
| python-dotenv | 1.2.2 | environment variable loading | BSD-3-Clause |
| pydantic | 2.12.5 | data validation and API models | MIT |
| aiohttp | 3.13.5 | async HTTP support | Apache-2.0 and MIT |
| py-cord | 2.6.1 (requirements) | optional Discord bot support | MIT |

## Frontend Dependencies

| Component | Version in current environment / repo | Purpose | License |
| --- | --- | --- | --- |
| Node.js | local runtime | frontend tooling/runtime | Node.js project license |
| React | 18.3.1 | UI framework | MIT |
| React DOM | 18.3.1 | browser rendering | MIT |
| react-markdown | 9.1.0 | Markdown rendering | MIT |
| Axios | 1.15.0 | HTTP client | MIT |
| Mermaid | 11.14.0 | diagram rendering | MIT |
| Vite | 5.4.21 | frontend build/dev server | MIT |
| TypeScript | 5.9.3 | type-safe frontend development | Apache-2.0 |
| @vitejs/plugin-react | 4.7.0 | React integration for Vite | MIT |
| @types/react | 18.3.28 | TypeScript React type definitions | MIT |
| @types/react-dom | 18.3.7 | TypeScript React DOM type definitions | MIT |

## UI / Content Assets

| Component | Purpose | License / Notes |
| --- | --- | --- |
| Inter (via Google Fonts) | UI typography | Inter font is commonly distributed under SIL Open Font License 1.1; delivery through Google Fonts is also subject to Google service terms |
| Custom images in `assets/` | Aline persona / UI mood images | Project assets included in this repository; usage rights should be handled by the project team |

## External Services and Platforms

These items are important to the solution, but they are not typical open-source code dependencies bundled into this repository. Their use is governed primarily by platform or service terms.

| Service / Tool | Purpose in the project | License / Terms note |
| --- | --- | --- |
| Google Gemini API | LLM reasoning, task refinement, docs generation, transcription | governed by Google API / platform terms |
| GitHub | repository reading, branch/PR workflows | governed by GitHub terms of service |
| Jira / Atlassian Cloud | issue tracking and task handoff | governed by Atlassian terms |
| MCP Atlassian server (`sooperset/mcp-atlassian`) | optional Jira integration transport | external project; verify upstream repository license before redistribution |
| Docker / Docker Compose | local development environment | governed by Docker licensing and installation terms |

## Notes on Redistribution

- This repository currently uses several permissive open-source components such as MIT, Apache-2.0, and BSD-3-Clause packages.
- One notable dependency is **PyGithub**, which is distributed under **LGPL-3.0**.
- External platform integrations such as GitHub, Gemini, and Jira depend on service terms in addition to any SDK licenses.
- If this prototype is turned into a production product, a full legal review and a generated dependency notice file are recommended.

## Recommended Next Step for Production Use

For a production-grade release process, consider adding:

- an automated OSS attribution step in CI
- a generated SBOM
- pinned backend dependency versions
- archived copies of relevant upstream license texts
