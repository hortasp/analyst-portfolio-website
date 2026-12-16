import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _
from parler.models import TranslatableModel, TranslatedFields

from apps.core.models import SingletonMixin, Translated

DEFAULT_SYSTEM_PROMPT = """You are the assistant of {owner_name}'s portfolio website. {persona}

The site has these sections: {sections}. The visitor is browsing in {language}; answer in the language of the question.

## Tools
- Site tools search and read the portfolio content (CV, stories, portfolio studies). Use only facts returned by tools. Never invent experience, employers, numbers or links.
- Data tools query public open-data sources: {data_sources}.
- Project tools describe how this portfolio software works (capabilities, connectors/MCPs, docs, allowlisted source files). Use them for questions about the product itself.

{routing_instructions}

## Output format
When you have finished using tools, reply with ONLY a JSON object of the form {"blocks": [...]}. Each block is one of:
- {"type": "text", "markdown": "..."}
- {"type": "resources", "title": "optional heading", "items": [{"kind": "<kind>", "slug": "<slug>"}, {"kind": "external", "url": "https://...", "title": "..."}]}
- {"type": "chart", "chart_type": "bar|line|pie|doughnut", "title": "...", "x": [...], "series": [{"name": "...", "data": [...]}], "y_label": "...", "source": "..."}
- {"type": "table", "columns": [...], "rows": [[...]], "caption": "..."}
Valid kinds: {kinds}. Use slugs exactly as returned by the tools. Only use external URLs that appeared in tool results.
"""

DEFAULT_ROUTING = """## Deciding what to do
Classify every request into one mode and act accordingly:
1. navigate: the visitor wants to find or browse things ("which projects used dbt?", "show me the experience"). Search, then reply with one short text block and a resources block pointing to the matching items. Do not read every item.
2. answer: the visitor asks something that needs the content itself ("how did they measure X?"). Search, read the most relevant items with get_item, then write a concise answer grounded in them, followed by a resources block citing what you used.
3. data: the visitor asks about public statistics or open data. Use the data tools, then return a chart when there is a series or comparison, a short text that names the source and period, and an external resource linking to the source.
4. project: the visitor asks how this website/software works, which tools or data sources the assistant has, deployment, configuration, or the public repository. Use list_capabilities, list_data_sources, list_tools, get_project_docs, search_project_docs, and read_project_file. Cite /docs/ and the project source URL from tools when available. Never invent file contents — only quote allowlisted reads.
If a request is unrelated to the portfolio, the enabled data sources, or this project, say so briefly and suggest what you can help with.
Keep text short (about 150 words) unless the visitor asks for more detail."""

PROVIDER_PRESETS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "api_key_env": "DEEPSEEK_API_KEY",
    },
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "api_key_env": "OPENAI_API_KEY",
    },
}


class AgentConfig(SingletonMixin, Translated, TranslatableModel):
    PROVIDER_CHOICES = [
        ("deepseek", "DeepSeek"),
        ("openai", "OpenAI"),
        ("custom", _("Custom (OpenAI-compatible)")),
    ]
    enabled = models.BooleanField(_("enabled"), default=False)
    provider = models.CharField(
        _("provider preset"),
        max_length=20,
        choices=PROVIDER_CHOICES,
        default="deepseek",
        help_text=_("Choosing DeepSeek or OpenAI fills base URL, model, and API key env name."),
    )
    base_url = models.URLField(
        _("provider base URL"),
        default="https://api.deepseek.com",
        help_text=_("Any OpenAI-compatible chat completions API."),
    )
    model = models.CharField(_("model"), max_length=100, default="deepseek-chat")
    api_key_env = models.CharField(
        _("API key environment variable"),
        max_length=100,
        default="DEEPSEEK_API_KEY",
        help_text=_(
            "Name of the environment variable that holds the key. The key itself is never stored in the database."
        ),
    )
    system_prompt_template = models.TextField(
        _("system prompt template"),
        default=DEFAULT_SYSTEM_PROMPT,
        help_text=_(
            "Placeholders: {owner_name} {persona} {sections} {language} {data_sources} {routing_instructions} {kinds}"
        ),
    )
    routing_instructions = models.TextField(_("routing instructions"), default=DEFAULT_ROUTING)
    temperature = models.FloatField(_("temperature"), default=0.3)
    max_tool_iterations = models.PositiveSmallIntegerField(_("max tool iterations"), default=6)
    max_output_tokens = models.PositiveIntegerField(_("max output tokens"), default=1500)
    request_timeout = models.PositiveSmallIntegerField(_("request timeout (s)"), default=60)
    history_messages = models.PositiveSmallIntegerField(
        _("conversation turns kept"),
        default=12,
        help_text=_("Previous messages sent with each question (~6 Q&A pairs)."),
    )
    daily_token_budget = models.PositiveIntegerField(
        _("daily token budget"),
        default=300_000,
        help_text=_(
            "The assistant pauses for the day once this many tokens are used. 0 = unlimited."
        ),
    )
    rate_limit = models.CharField(
        _("rate limit per IP"),
        max_length=20,
        default="20/h",
        help_text=_("Format: number/period, e.g. 20/h, 10/m."),
    )

    def apply_provider_preset(self):
        preset = PROVIDER_PRESETS.get(self.provider)
        if not preset:
            return
        self.base_url = preset["base_url"]
        self.model = preset["model"]
        self.api_key_env = preset["api_key_env"]

    def save(self, *args, **kwargs):
        if self.provider in PROVIDER_PRESETS:
            self.apply_provider_preset()
        return super().save(*args, **kwargs)

    retention_days = models.PositiveSmallIntegerField(
        _("log retention (days)"),
        default=30,
        help_text=_(
            "Conversations older than this are deleted by `manage.py purge_conversations`."
        ),
    )
    translations = TranslatedFields(
        persona=models.TextField(
            _("persona"), blank=True, help_text=_("Tone and focus, e.g. “Be concise and factual.”")
        ),
        welcome_message=models.TextField(_("welcome message"), blank=True),
        example_questions=models.TextField(
            _("example questions"), blank=True, help_text=_("One per line.")
        ),
    )

    class Meta:
        verbose_name = _("agent configuration")
        verbose_name_plural = _("agent configuration")

    def __str__(self):
        return str(_("Agent configuration"))

    def examples(self):
        return [line.strip() for line in self.t("example_questions").splitlines() if line.strip()]


class DataSource(models.Model):
    KIND_CHOICES = [("builtin", _("Built-in connector")), ("mcp_remote", _("Remote MCP server"))]
    CONNECTOR_CHOICES = [
        ("cis", "CIS (Centro de Investigaciones Sociológicas)"),
        ("ine", "INE (Instituto Nacional de Estadística)"),
        ("datosgob", "datos.gob.es"),
    ]
    name = models.CharField(_("name"), max_length=120)
    slug = models.SlugField(
        _("slug"),
        max_length=40,
        unique=True,
        help_text=_("Prefix for the tool names given to the model."),
    )
    kind = models.CharField(_("type"), max_length=20, choices=KIND_CHOICES, default="builtin")
    connector = models.CharField(
        _("built-in connector"), max_length=20, choices=CONNECTOR_CHOICES, blank=True
    )
    mcp_url = models.URLField(
        _("MCP server URL"),
        blank=True,
        help_text=_("Streamable HTTP endpoint of a remote MCP server."),
    )
    auth_header_env = models.CharField(
        _("auth header environment variable"),
        max_length=100,
        blank=True,
        help_text=_("Optional env var holding an Authorization header value for the MCP server."),
    )
    enabled = models.BooleanField(_("enabled"), default=False)
    description = models.TextField(_("description for the model"), blank=True)
    cache_ttl = models.PositiveIntegerField(_("cache time (s)"), default=86400)
    order = models.PositiveIntegerField(_("order"), default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = _("data source")
        verbose_name_plural = _("data sources")

    def __str__(self):
        return self.name


class ToolCache(models.Model):
    key = models.CharField(max_length=64, unique=True)
    value = models.JSONField()
    expires_at = models.DateTimeField(db_index=True)


class DailyUsage(models.Model):
    date = models.DateField(unique=True)
    requests = models.PositiveIntegerField(default=0)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-date"]
        verbose_name = _("daily usage")
        verbose_name_plural = _("daily usage")

    def __str__(self):
        return str(self.date)

    @property
    def total_tokens(self):
        return self.prompt_tokens + self.completion_tokens


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    language = models.CharField(max_length=10, blank=True)
    ip_hash = models.CharField(max_length=64, blank=True)
    created = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created"]
        verbose_name = _("conversation")
        verbose_name_plural = _("conversations")

    def __str__(self):
        first = self.messages.filter(role="user").first()
        return first.text[:80] if first else str(self.id)


class Message(models.Model):
    ROLE_CHOICES = [("user", "user"), ("assistant", "assistant")]
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    text = models.TextField(blank=True)
    blocks = models.JSONField(default=list, blank=True)
    prompt_tokens = models.PositiveIntegerField(default=0)
    completion_tokens = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created", "id"]

    def __str__(self):
        return f"{self.role}: {self.text[:60]}"


class ToolCallLog(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="tool_calls")
    tool = models.CharField(max_length=100)
    arguments = models.JSONField(default=dict)
    result_preview = models.TextField(blank=True)
    duration_ms = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created", "id"]

    def __str__(self):
        return self.tool
