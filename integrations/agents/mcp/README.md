# Connect an AI agent app to DocSearch (MCP)

DocSearch can act as a **tool server** for AI agent apps on the same PC. The standard for this is
the *Model Context Protocol* (MCP): the agent app starts DocSearch and asks it to search. The
tool server is read-only, talks only over the program's own input and output (no network port),
and is **off until you turn it on**.

Read this first: DocSearch works offline and never sends your documents anywhere. An agent app
that uses a **cloud AI model** does send what it receives to its AI provider. The warning below
is shown before you can turn the tool server on, and again before any app may read document text.

> DocSearch works offline and never sends your documents anywhere. An AI agent you connect is different: if it uses a cloud AI model (for example Claude, ChatGPT or Gemini), everything DocSearch gives it is sent over the internet to that AI provider. This includes file names, folders, pages and dates, and document text if you allow it. DocSearch cannot see, control or delete what the provider receives. Connect only agent apps you trust. Allow document text only for agents that run a local model or that your company has approved.

The program is called `docsearch-cli` when installed (in `%LOCALAPPDATA%\Programs\DocSearch`). In a
developer setup it is named `docsearch` instead. The examples below use `docsearch-cli`.

## 1. Turn it on

Either in the app, or in a terminal:

- **App:** open **Settings → Connected AI apps**, click **Turn on…**, read the warning and tick **I understand**.
- **Terminal:** run `docsearch-cli mcp enable`, read the warning and type `yes`. IT scripts can use
  `docsearch-cli mcp enable --accept-warning` after they have shown the warning to the user.

If the warning text changes in a later version, access turns off until you accept it again.

## 2. Add DocSearch to your agent app

Run `docsearch-cli mcp config` to print the setup for this PC. It writes the full path of the
program for you, so you do not need to look it up. The three kinds of setup look like this.

**Claude Desktop.** Open the settings file `claude_desktop_config.json` and add the `docsearch`
entry under `mcpServers`. Replace the path with the one `mcp config` prints. In JSON, each `\` in a
Windows path is written as `\\`.

```json
{
  "mcpServers": {
    "docsearch": {
      "command": "<full path to docsearch-cli.exe>",
      "args": ["mcp", "serve"]
    }
  }
}
```

**Claude Code.** Run this in a terminal (the path is the one `mcp config` prints, in quotes):

```text
claude mcp add docsearch -- "<full path to docsearch-cli.exe>" mcp serve
```

**Other MCP clients.** Add a stdio server with the command and arguments below. The transport is
`stdio`; there is no URL and no port.

```json
{
  "command": "<full path to docsearch-cli.exe>",
  "args": ["mcp", "serve"],
  "transport": "stdio"
}
```

If you start the program with `--config <file>`, `mcp config` adds that option to the command, so
the agent app reads the same settings file.

## 3. Start the agent app once

Start (or restart) the agent app and let it connect. DocSearch then lists the app as
**Waiting for approval**, with the app's name and version. Until you approve it, every search from
that app is refused.

## 4. Approve the app

Choose one of the two levels:

| Level | What the app may see |
| --- | --- |
| **Approve** (file details) | File names, folders, pages, dates, text source and OCR confidence. No document text. |
| **Allow text…** (with document text) | The same, plus highlighted snippets and whole pages. You confirm a second warning first. |

- **App:** in **Settings → Connected AI apps**, select the app and click **Approve** or **Allow text…**.
  The app shows a badge in the top bar while any app waits for approval.
- **Terminal:** `docsearch-cli mcp approve "<name>"`, or `docsearch-cli mcp approve "<name>" --allow-text`
  for document text. `docsearch-cli mcp clients` lists the apps and their state.

Approve with **file details** unless you have a reason to allow text, and only for an agent that
runs a local model or that your company has approved.

**The app name is self-declared.** An agent app tells DocSearch its own name. Approval therefore
means "I agree that this app may use DocSearch", not "this app is who it says it is". Any program
that runs as your Windows user can already read the index, so approval is a consent step, not a
security boundary.

## 5. Revoke, disable or change

- **Revoke one app:** in **Settings → Connected AI apps**, select it and click **Revoke**. Terminal:
  `docsearch-cli mcp revoke "<name>"`. Revoking also removes its document text access. The change
  applies to the next call.
- **Turn off all agent access:** in **Settings → Connected AI apps**, click **Turn off**. Terminal:
  `docsearch-cli mcp disable`. The approvals are kept, so turning access on again does not ask
  for them again.
- **Change an app's level:** approve it again with the other level.

## Troubleshooting

When a call is refused, the agent shows the reason. These are the texts and what to do:

| Message the agent shows | What to do |
| --- | --- |
| DocSearch access for AI agents is off. Turn it on in DocSearch → Settings → AI agents, or run: docsearch-cli mcp enable | Turn access on (step 1). The name in the message may read `docsearch` in a developer setup. |
| The DocSearch warning about AI agents has changed. Read and accept it again in DocSearch → Settings → AI agents, or run: docsearch-cli mcp enable | Accept the new warning (step 1). |
| This agent app is waiting for approval. Open DocSearch → Settings → AI agents, or run: docsearch-cli mcp approve "&lt;name&gt;" | Approve the app (step 4). The name is the one the app sent. |
| Access for this agent app was revoked. Approve it again in DocSearch → Settings → AI agents, or run: docsearch-cli mcp approve "&lt;name&gt;" | Approve the app again if you want it back. |
| This agent app did not send its name, so DocSearch cannot ask you to approve it. Use an agent app that sends its name (MCP clientInfo). | Use an app that sends its name. DocSearch cannot approve an app that has no name. |
| Too many calls. Wait a few seconds and try again. | DocSearch allows at most 30 calls in 10 seconds for each session. Wait and retry. |
| DocSearch could not run this tool. See the DocSearch log. | Open the log file in the DocSearch data folder; it names the error class only. |
| The result is too large. Ask for fewer results. | Ask for fewer results per call (up to 50). |

Other tips:

- The agent app must start the program itself. Do not run `docsearch-cli mcp serve` in a terminal
  and expect it to answer; it waits for an agent app on its input.
- After you change the setup in the agent app, restart the app.
- A broken settings file makes `mcp serve` stop with exit code 3 and a short message on the error
  output. Fix or remove the file named by `--config`, or the default settings file in the app data
  folder.
