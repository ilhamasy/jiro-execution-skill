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

The agent loads the project context, skills, task and approved requirements, prepares the Git branch when applicable, updates the task to In Progress, implements and verifies the change, creates or updates a PR, reports evidence to Jiro, and hands the task to a human reviewer.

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
    J -->|Changes requested| L[Revise same task branch and PR]
    L --> G
```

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

Current Jiro supports forward AI transitions from Open to In Progress and then In Review. During review feedback, rework stays in In Review and updated evidence is recorded in comments. Returning an item from In Review to In Progress requires a future supported Jiro rework transition. The skill handles this current limitation without losing the review history.

## Repository structure

```text
jiro-execution-skill/
├── README.md
└── skills/
    └── jiro-execution/
        └── SKILL.md
```
