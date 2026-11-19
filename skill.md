# Skills used in The Watchlist

This document records the assistant skills used while building and learning this project. Each skill provides instructions for the assistant. The original `SKILL.md` files remain in the local skills or plugin directories; this file is a project reference.

## Learning

| Skill | Purpose | How we use it |
| --- | --- | --- |
| `socratic-tutor` | Teach through questions, diagnostic placement, a skill map, spaced review, and assessment. | Our current teaching approach. Learn one concept at a time using The Watchlist, explain reasoning, and check understanding before advancing. Direct questions can still receive direct answers. |

Socratic Tutor was installed from [Jane Street's agent skills repository](https://github.com/janestreet/agent_skills/tree/master/socratic-tutor). Its local instructions are at `~/.codex/skills/socratic-tutor/SKILL.md`.

During lessons, useful commands include **show progress**, **harder**, **easier**, **just tell me**, and **save state**. Continue learning the existing implementation before adding features unless a new change is explicitly requested.

## Development and architecture

| Skill | Purpose | How we use it |
| --- | --- | --- |
| `ponytail:ponytail` | Make the smallest complete change that solves the requested problem. | Reuse existing code, keep dependencies and abstractions justified, and check meaningful behavior when changing implementation. |
| `karpathy-guidelines` | Keep coding focused through explicit assumptions, clear outcomes, and surgical changes. | Read the affected code, preserve existing work, and connect each change to the request. |
| `understand-anything:understand` | Analyze the codebase and generate an interactive architecture graph. | Produces the saved knowledge graph and tour under `.ua/`. Refresh the analysis after substantial code changes before relying on it. |
| `understand-anything:understand-dashboard` | Launch the dashboard for exploring the generated graph. | Visualize architecture and relationships on port **5173**. The Watchlist app uses port **8000**. |
| `openai-docs` | Consult official OpenAI documentation for API and SDK work. | Used for the original OpenAI integration and SDK guidance. OpenRouter-specific behavior is checked against OpenRouter's own documentation. |

These skills apply when their task is relevant; they do not all run during every lesson or change.

## Setup utilities used in this project

| Skill | Purpose | Use so far |
| --- | --- | --- |
| `skill-installer` | Install reusable assistant skills from supported repositories. | Installed `socratic-tutor` locally from Jane Street's repository. |
| `plugin-management:plugin-management` | Determine whether an external plugin or connection is needed. | Checked the tutoring setup; following Socratic Tutor requires no extra service connection. |

## Earlier interface work

`sites:sites` provided local website implementation guidance during the earlier interface build. It is not listed among the skills available in the current session. The local app does not require that plugin to run.

## Skills versus application dependencies

FastAPI, SQLite, OpenRouter, LangChain, LangGraph, LangSmith, Pinecone, and Neo4j are application libraries, services, or databases. Their setup belongs in `requirements*.txt`, `.env.example`, and [docs/integrations.md](docs/integrations.md).

This inventory documents the skills already used. Adding a name here does not install or activate a skill.
