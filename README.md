# Jiro Execution Skill

A reusable execution skill for AI coding agents working on Jiro-managed tasks. It provides the task lifecycle, context and skill loading, Git branch conventions, pull request evidence, and the human review handoff.

## Install

Use the repository URL in an agent harness that supports importing Git repositories as skills:

```text
https://github.com/ilhamasy/jiro-execution-skill.git
```

The skill entrypoint is [skills/jiro-execution/SKILL.md](skills/jiro-execution/SKILL.md). If your harness imports a single Markdown file or folder, select that entrypoint or folder instead. Import support and automatic skill selection depend on the agent client.

For a harness with local skill discovery, clone the repository and copy or link the `skills/jiro-execution` directory into its configured skill directory.

```bash
git clone https://github.com/ilhamasy/jiro-execution-skill.git
```

## Connect Jiro MCP

From the intended project in Jiro Web, open **Jiro AI → Agent Harness**, create an agent credential with the required reporting permission, and copy the displayed token into the agent client's secret configuration.

Configure the MCP connection using Streamable HTTP:

| Setting | Value |
| --- | --- |
| Endpoint | `https://<your-jiro-host>/api/agent/mcp` |
| Authentication | `Authorization: Bearer <JIRO_AGENT_TOKEN>` |
| Permission | Report assigned work or Report any project work, as appropriate |

Use the actual Jiro host and a secure token store. The repository contains no credentials. You can optionally assign project-specific skills in Jiro Web, such as Anti AI Slop, Design System, or Coding Standards. The execution skill fetches their currently pinned versions for each task.

## Use

Ask the connected agent to execute a Jiro task:

> Implement JIRO-1001 using the Jiro Execution Skill.

The agent loads the project context, skills, task and approved requirements, claims exclusive execution ownership, prepares the Git branch when applicable, updates the task to In Progress, implements and verifies the change, creates or updates a PR, reports evidence to Jiro, and hands the task to a human reviewer.

```mermaid
flowchart TD
    A[User assigns Jiro task] --> B[Fetch Jiro context and active skills]
    B --> C[Read task and acceptance criteria]
    C --> D{Git repository available?}
    D -->|Yes| E[Create or resume task branch]
    D -->|No| F[Mark In Progress]
    E --> F
    F --> G[Implement and test]
    G --> H[Commit and prepare PR when Git applies]
    H --> I[Report evidence and mark In Review]
    I --> J{Human review}
    J -->|Accepted| K[Human marks Done]
    J -->|Changes requested| L[Return to In Progress with revision notes]
    L --> M[Revise same task branch and PR]
    M --> G
```

## Execution leases

Use a distinct Jiro credential for each agent harness. Claim the work with `jiro_claim_work` before coding and keep its returned execution ID. Send `jiro_execution_heartbeat` every 60 seconds; leases last five minutes. Every progress report must carry the execution ID. In Review submission releases the lock, and abandoned work can be released with `jiro_release_work`.

Expired or invalidated ownership can be recovered atomically with a new claim. Each recovery creates a new execution ID and increments the attempt. Agents stop editing and publishing when ownership is lost. The harness must arrange heartbeat scheduling to cover long-running tools. This workflow requires migration `0042_agent_execution_leases.sql`.

## Git conventions

| Item | Example |
| --- | --- |
| Jiro task | JIRO-1001 |
| Branch | `JIRO-1001-implement-login-page` |
| Commit | `JIRO-1001 Implement login page` |
| PR title | `JIRO-1001 - Implement Login Page` |
| PR base | `development-master` |
| Jiro link | `https://<your-jiro-host>/browse/JIRO-1001` |

Each PR links to its Jiro task and includes actual verification results, screenshots where appropriate, and review notes. Jiro records the implementation, commit, PR link, and evidence in its activity history.

Jiro supports Open → In Progress → In Review and Request Changes (In Review → In Progress) with mandatory revision notes for authorized human users and agents. For requested changes, keep the same task branch and PR, record reviewer feedback in Jiro, revise and retest, and submit updated evidence for re-review. The Request Changes operation requires Jiro migration 0041 or later. Done and Drop remain human-controlled.

## Repository structure

```text
jiro-execution-skill/
├── README.md
└── skills/
    └── jiro-execution/
        └── SKILL.md
```
