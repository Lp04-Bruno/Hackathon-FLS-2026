# Aline AI Core

**Aline AI Core** is an AI collaboration assistant for business and engineering teams, built for the **Finanz Informatik hackathon**. It helps non-developers understand an existing codebase, refine feature ideas into developer-ready work, and decide whether the outcome should be handed over as Jira ticket(s) or implemented directly as a pull request.

## Hackathon Context

This project was created for the challenge **"AI as a Collaboration Booster between Business & Tech"**.  
The demo scenario focuses on a loan-calculation repository and shows how AI can reduce friction between product, finance, and development teams.

In practice, that means:

- business stakeholders can ask repository questions in plain English
- Aline explains code and workflows in a more accessible way
- feature requests are refined through short follow-up questions
- the system turns the result into developer-ready Jira tickets or an implementation PR
- documentation can be generated and exported as Markdown or PDF

## What The Prototype Does

### 1. Repository-aware chat

Users connect a GitHub repository and interact with the indexed codebase through a chat interface. The assistant can answer questions about files, features, architecture, recent changes, and implementation status.

### 2. Business-friendly code explanations

For code understanding requests, Aline explains logic in simpler language and can generate Mermaid diagrams to visualize how a workflow moves through the system.

### 3. Task refinement for business stakeholders

When a user requests a new feature, the system starts a guided refinement flow. It asks short, targeted follow-up questions one by one, keeping the conversation understandable for finance and business users while still producing implementation-ready detail for developers.

### 4. Jira ticket generation

After refinement, Aline can generate one or more Jira tickets with structured developer handoff content, including:

- implementation goal
- requirements
- acceptance criteria
- risks and dependencies
- contextual notes for engineering teams

### 5. Direct implementation path

Instead of only creating tickets, the user can choose to let the system implement the feature in a new branch and create a pull request.

### 6. Documentation generation

The assistant can generate polished Markdown documentation in a README-style structure and allow exports as:

- `.md`
- `.pdf`

### 7. Branch-aware workspace

After connecting a repository, users can switch branches directly from the UI. The workspace reconnects and refreshes the active code context for the selected branch.

## Demo Story

The strongest demo path for the hackathon is:

1. Connect the sample GitHub repository.
2. Ask Aline to explain the current loan calculation logic.
3. Request a new feature such as loan-term calculation.
4. Answer the short follow-up questions.
5. Choose the final delivery mode:
   - create Jira ticket(s) for developers
   - implement the feature and open a pull request

This demonstrates the full collaboration bridge between business context and technical delivery.

## Architecture Overview

### Frontend

- React
- TypeScript
- Vite

The frontend provides the chat experience, repository connection workflow, branch switching, follow-up answer UI, document export, Mermaid rendering, and voice input.

### Backend

- FastAPI
- Pydantic
- Google Gemini SDK
- Google ADK
- PyGithub

The backend handles orchestration, intent classification, repository analysis, prompt management, Jira handoff generation, PR creation, and transcription endpoints.

### External integrations

- GitHub for repository access and PR operations
- Jira via MCP for issue creation
- Gemini models for classification, explanation, refinement, documentation, and transcription

## Main User Flows

### Explain existing code

- connect a repository
- ask a code or architecture question
- receive a business-friendly explanation
- optionally receive a Mermaid diagram in chat

### Refine a new feature

- ask for a new feature or capability
- answer concise follow-up questions
- let Aline gather enough context for implementation
- choose Jira delivery or direct implementation

### Generate documentation

- ask for docs about a module, feature, or repository area
- receive formatted Markdown content
- download the result as Markdown or PDF

## Repository Structure

- [backend](./backend) - FastAPI app, orchestration, services, models, tests
- [frontend](./frontend) - React/Vite client
- [prompts](./prompts) - prompt assets loaded at runtime
- [docs](./docs) - supporting challenge and project documents
- [assets](./assets) - chat persona and UI assets
- [discord-bot](./discord-bot) - optional Discord integration experiment

## Quick Start

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

The frontend runs on `http://localhost:5173` and communicates with the backend on `http://localhost:8000`.

## Environment Setup

Create `backend/.env` from `backend/.env.example`.

Required values:

- `GEMINI_API_KEY`
- `GITHUB_TOKEN`

Common optional values:

- `GEMINI_FAST_MODEL`
- `GEMINI_REASONING_MODEL`
- `TARGET_DEMO_REPO`
- Jira MCP connection settings

## Docker Development

You can also run the project with Docker Compose:

```bash
docker compose -f docker-compose.dev.yml up --build
```

Services:

- frontend: `http://localhost:5173`
- backend: `http://localhost:8000`
- jira mcp: `http://localhost:9000`

## Suggested Demo Prompts

- `Explain how the current loan calculator works.`
- `Do we already support loan term calculation?`
- `Create a feature for loan term calculation with finance-safe edge cases.`
- `Write documentation for the calculator module.`
- `Show what changed recently in this repository.`

## Why This Matters

Aline AI Core is not just a coding assistant. It is designed as a collaboration layer between business and engineering. The main value for the hackathon is showing how AI can:

- reduce translation effort between stakeholders and developers
- make codebases more accessible to non-developers
- improve requirement quality before implementation starts
- accelerate delivery through structured handoff or direct implementation

## Third-Party Licenses

For an overview of the main third-party libraries, SDKs, and external tools used in this project, see [THIRD_PARTY_LICENSES.md](./THIRD_PARTY_LICENSES.md).

## Submission Note

This repository contains a working hackathon prototype focused on clarity, fast iteration, and demonstrable end-to-end flows rather than production hardening in every area.
