# AI assistant

The assistant is an **OpenAI-compatible tool-calling agent** grounded in this portfolio’s published content, optional open-data connectors, and an allowlisted slice of the project source. It is not a generic chatbot with open web browse.

## Where it appears

- **Floating bubble** — site-wide when the agent `NavSection` is visible and **Agent configuration → enabled** is on. Opens a large panel; hydrates prior session messages from the server.
- **Full page** — `/assistant/` with the same session conversation, examples, and reset.

Session key: one conversation per browser session. **Start a new conversation** clears it.

## Request lifecycle

1. Visitor submits a question (rate-limited per IP; configurable, default `20/h`).
2. Backend creates user + assistant message rows, builds the **system prompt** from the admin template (placeholders filled: owner, persona, sections, language, data sources, routing, kinds).
3. Prior turns are attached (`history_messages`, default 12 ≈ 6 Q&A pairs). Empty text answers get a short plaintext fallback so non-text-only replies stay in context.
4. The model may call tools in a loop up to **max tool iterations** (default 6). Each call is logged (`ToolCallLog`) and shown as a chip in the UI (friendly label + duration; errors highlighted).
5. Final reply must be JSON `{"blocks":[...]}` (text / resources / chart / table). Invalid JSON triggers one repair pass. External links are filtered to URLs that appeared in tool results.
6. Blocks are rendered with the same artifact pipeline as studies ([artifacts.md](artifacts.md)).

Waiting copy in the UI rotates through translated strings (searching CV, open data, docs, writing).

## Tool groups

### Site (portfolio content)

Search and read **published** CV / stories / studies / tags / sections. The model must not invent employers, dates, or URLs — only tool results.

### Data (connectors)

Enabled **Data sources** register tools (CIS, INE, datos.gob.es, or a remote MCP). Use these for public statistics / open-data questions. Prefer charts + source citation in the answer.

### Project (this software)

Allowlisted reads of `docs/**/*.md`, README, curated app modules, deploy templates — **never** `.env`, `var/`, secrets, or arbitrary paths. Used when visitors ask how the site works.

## Routing instructions = the “skill”

There is no separate skill file on disk. Behaviour for navigate / answer / **data analysis** / project questions is controlled by:

1. **Routing instructions** (admin) — the playbook the model should follow (modes, when to search vs read vs call data tools, how to iterate).
2. **System prompt template** — overall role, tool overview, output format.
3. **Persona** (translated) — tone.
4. **Example questions** (translated) — chips that fill the input.
5. **Max tool iterations / temperature / max tokens** — how hard it can hunt and how verbose it is.

To teach multi-step open-data analysis, expand the `data` section of **routing instructions** (clarify metric → list/search → fetch series → check units/period → retry → chart + cite). Raise iterations if hunts need more rounds.

Defaults ship in `apps/agent/models.py` (`DEFAULT_SYSTEM_PROMPT`, `DEFAULT_ROUTING`). Editing admin overrides the DB copy; code defaults apply to fresh installs.

## Provider setup

1. Put the API key in the **environment** (`DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, or a custom name).
2. Admin → Agent configuration → **provider preset** (DeepSeek / OpenAI / Custom).
3. Enable the assistant; confirm the admin status line sees the env var.
4. Optional: daily **token budget** (0 = unlimited) and retention for old conversations (`purge_conversations`).

## Safety and limits

- Published content only for site tools.
- External resource URLs must appear in tool output.
- Project tools are path-allowlisted.
- Rate limit + token budget + disable flag.
- Contact form is separate (not the LLM).

## Debugging

- Public UI: tool chips under each assistant answer.
- Admin: Conversations → message → tool calls (arguments + result preview + errors).
- Logs: application logger on tool failures / provider errors.

## Related

- [overview.md](overview.md) — where the bubble sits in the site
- [admin.md](admin.md) — which fields to edit
- [adding-a-connector.md](adding-a-connector.md) — new data tools
- [artifacts.md](artifacts.md) — answer block format
