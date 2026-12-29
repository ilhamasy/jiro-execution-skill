# Jiro Execution Skill

The official installation and execution guide for agents working on Jiro tasks. This repository is the single source of truth for agent setup, MCP configuration, workflow, Git conventions, and human review handoff. Jiro Web keeps a connection quickstart and a short execution prompt linking here; the full execution instructions are maintained in this repository.

## 1. Install the skill

Paste this URL into an agent harness that supports GitHub skill imports:

```text
https://github.com/ilhamasy/jiro-execution-skill
```

The entrypoint is [skills/jiro-execution/SKILL.md](skills/jiro-execution/SKILL.md). If your harness imports a Markdown file or folder, use that entrypoint or its `skills/jiro-execution` folder. Import and automatic skill activation depend on the client; a repository link alone does not connect MCP or start a task.

For clients with local skill discovery:

```bash
git clone https://github.com/ilhamasy/jiro-execution-skill.git
```

Copy or link `skills/jiro-execution` into the client's configured skill directory. Update the imported checkout when you want newer guidance; installed copies and project-pinned versions do not automatically track `main`.

## 2. Create an agent credential

Open **Jiro Agent AI → Agent Harness** in Jiro Web. Select one or more authorized projects, choose the permission and expiry, and generate a credential. Copy the token once into your agent client's secret configuration.

- Use a distinct credential for each agent harness so Jiro can identify the executor.
- Use **Read only** for inspection; choose **Create and report assigned work** or **Create and report any project work** for execution, as appropriate.
- **Select All** captures only the projects currently selected. Future projects are not granted automatically.
- Never commit tokens, put them in skill files, or include them in screenshots and PR evidence.

## 3. Connect Jiro MCP

| Setting | Hosted Jiro value |
| --- | --- |
| Transport | Streamable HTTP |
| MCP endpoint | `https://jiro.ilhamasy.site/api/agent/mcp` |
| Authentication header | `Authorization: Bearer <JIRO_AGENT_TOKEN>` |
| REST alternative | `https://jiro.ilhamasy.site/api/agent/v1` |

For self-hosted Jiro, replace the origin with the trusted public URL of your installation. These are agent endpoints; the skill repository does not host the MCP server.

Example configuration for a client that uses `mcpServers` (adapt field names to your harness):

```json
{
  "mcpServers": {
    "jiro": {
      "url": "https://jiro.ilhamasy.site/api/agent/mcp",
      "headers": {
        "Authorization": "Bearer <JIRO_AGENT_TOKEN>"
      }
    }
  }
}
```

Replace the placeholder through your client's secure credential mechanism. Environment interpolation varies by client; do not assume the literal placeholder will work.

For a Claude Code client with HTTP MCP support, the equivalent connection is:

```bash
claude mcp add --transport http jiro https://jiro.ilhamasy.site/api/agent/mcp --header "Authorization: Bearer <JIRO_AGENT_TOKEN>"
```

Use your client's secret manager when available and avoid leaving a real token in shell history. Reconnect or reload MCP tools after configuration.

## 4. Confirm the project context

Ask the connected agent to call `jiro_list_projects` with `{}`. Select the intended project from that response, then call `jiro_context` with its explicit `projectId`:

```json
{"projectId":"<authorized project UUID>"}
```

Pass that same `projectId` on every project read, task creation, claim, heartbeat, release, and progress report. For MCP progress reports, it belongs alongside the report fields. For REST, it is outside the nested `report` object:

```json
{
  "operation": "report",
  "projectId": "<authorized project UUID>",
  "report": {
    "executionId": "<active execution UUID>",
    "requestId": "<unique request UUID>",
    "itemId": "<work item UUID>",
    "kind": "TASK",
    "expectedStatus": "IN_PROGRESS",
    "expectedUpdatedAt": "<current item timestamp>",
    "nextStatus": null,
    "comment": "Implementation update and actual verification results."
  }
}
```

Project context is per request, not a global switch. Multi-project credentials require an explicit context. Existing single-project credentials can continue using their implicit project default. Access is checked against both the credential's selected projects and the authorizing user's current permissions on every operation; removal of access takes effect on the next request.

On an older Jiro installation without `jiro_list_projects`, use its existing single-project `jiro_context` flow. Multi-project credentials require the server's multi-project migration. A client should stop and report an authorization or context error rather than guessing a project or trying other write endpoints.

## 5. Execute work

Ask the agent:

> Implement JIRO-1001 using the Jiro Execution Skill in the authorized project.

Follow the full [execution skill](skills/jiro-execution/SKILL.md), including existing-work detection, human confirmation for new tasks, execution leases, Git conventions, testing, and review evidence.

```mermaid
flowchart TD
    A[Choose authorized project] --> B[Read context, pinned skills and exact work item]
    B --> C[Claim execution ownership]
    C --> D[Prepare or resume task branch]
    D --> E[Mark In Progress]
    E --> F[Implement and verify with heartbeats]
    F --> G[Commit and prepare PR]
    G --> H[Report evidence and mark In Review]
    H --> I{Human review}
    I -->|Accepted| J[Human marks Done]
    I -->|Changes requested with notes| K[Return to In Progress and claim a fresh execution]
    K --> F
```

## Image evidence

For work with a visible result, the agent captures and uploads screenshots to the exact task or subtask before submitting In Review. Follow the [visual evidence workflow](skills/jiro-execution/SKILL.md#upload-visual-evidence-to-the-exact-work-item): discover the upload endpoint with `jiro_prepare_image_upload`, send binary files through the credential-scoped multipart HTTP endpoint, then verify them with `jiro_list_attachments`. Images attached to a comment also appear in Attachments. The server's attachment migration must be installed; older agents and `jiro_get_skill` remain compatible.

## Existing agents and project skills

Importing this execution skill is separate from connecting an agent credential. Existing credentials and MCP tools continue working. `jiro_get_skill` remains the tool for reading immutable project-pinned skill versions and their supporting files; this repository does not replace that tool or silently update pinned versions.

The agent must call `jiro_context` and read applicable assigned versions with `jiro_get_skill` for each task and review iteration. Server permissions, leases, workflow validation, and human-only Done/Drop remain enforced by Jiro. Updating guidance never expands a credential's access.

## Maintaining the guide

Change installation and connection instructions here and execution rules in [SKILL.md](skills/jiro-execution/SKILL.md). Keep Jiro Web's execution prompt limited to a short instruction ending at this repository link. The separate collapsible connection quickstart remains available in Jiro Web. Keep examples aligned with the supported server tools; never remove backend enforcement as part of a documentation change.
