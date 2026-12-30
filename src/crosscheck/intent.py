"""Turn a plain-English question into the structured filters the agents use."""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

from .dataset import REGIONS, SEGMENTS, Dataset
from .metrics import WAREHOUSE_PACK, MetricDefinition, custom_metrics

# Questions that ask for analysis the single-metric protocol cannot do: grouping,
# ranking, trends, rates or relative dates. Refusing beats certifying a wrong number.
_UNSUPPORTED = re.compile(
    r"\b(which|why|how are|how is|how do|trend|rate|highest|lowest|best|worst|compare|"
    r"forecast|predict|last year|this year|last quarter|previous quarter|this quarter|"
    r"next quarter|last month|this month|next month|last week|this week|year to date|"
    r"month to date|quarter to date|ytd|mtd|yesterday|today|lately|recently|per|by|"
    r"largest|smallest|top|bottom|excluding|except|only|more than|less than|at least|"
    r"gross|profit|margin|"
    # Temporal granularity the single-metric protocol cannot compute: silently
    # answering "monthly revenue" with an annual total would be a wrong answer
    # certified by both methods.
    r"monthly|annual|yearly|quarterly|weekly|daily|"
    # Month and season words are not understood, so they must not be dropped.
    # 'may' is included deliberately: over-refusing beats certifying the wrong period.
    r"january|february|march|april|may|june|july|august|september|october|november|"
    r"december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec|"
    r"spring|summer|autumn|fall|winter|"
    r"at most|greater than|fewer than)\b"
)

# How each metric is named in a question. One table, so "which metrics does this
# question name?" has a single answer for the parser and the planner.
METRIC_PATTERNS = {
    "mrr": r"\bmrr\b|monthly recurring|recurring revenue|subscription revenue",
    "aov": r"\baverage\s+order\s+value\b|\baov\b",
    "refund_rate": r"\brefund\s+rate\b",
    "order_count": (
        r"\b(?:how many|number of|count of) "
        r"(?:(?:completed|complete|cancelled|canceled|refunded|enterprise|midmarket|smb|"
        r"mid[ -]market|small[ -]business|na|emea|apac) )?orders\b|\border count\b|\borders were\b"
    ),
    "revenue": (
        r"\b(?:net\s+)?(?:revenue|sales)\b|\bnet\b|\bsell\b|\bsold\b"
        r"|how much .*?\b(?:make|made)\b"
        r"|how much .*?\bbring(?:s)? in\b|how much .*?\bbrought in\b"
    ),
}


class UnsupportedQuestion(ValueError):
    """The question does not name a metric the dataset can verify."""


# What a person may type for each segment. Dropping an unrecognised segment word
# would silently answer a different question, so every common spelling is listed.
SEGMENT_ALIASES = {
    "enterprise": ("enterprise",),
    "midmarket": ("midmarket", "mid-market", "mid market"),
    "smb": ("smb", "small business", "small-business"),
}

# Order status words, mapped to the dataset's canonical values.
STATUS_ALIASES = {
    "completed": ("completed", "complete"),
    "cancelled": ("cancelled", "canceled"),
    "refunded": ("refunded",),
}

SPELLED_QUARTERS = {
    "first": "q1",
    "1st": "q1",
    "second": "q2",
    "2nd": "q2",
    "third": "q3",
    "3rd": "q3",
    "fourth": "q4",
    "4th": "q4",
}

# Dimensions a user may name that the protocol cannot filter. Dropping them would
# answer a different question, so they are refused instead.
# Places the data might name that are not the NA / EMEA / APAC regions the
# protocol can filter. Dropping them would answer a different question.
OTHER_REGIONS = re.compile(
    r"\b(latam|eu|usa|uk|europe|asia|africa|americas|middle east|nordics|apj|"
    r"india|china|japan|australia|canada|mexico|brazil|germany|france|spain|italy|"
    r"netherlands|singapore|uae|ksa)\b",
    re.IGNORECASE,
)

UNSUPPORTED_STATUSES = re.compile(
    r"\b(pending|shipped|paid|open|closed|processing)\b", re.IGNORECASE
)

QUARTERS = {
    "q1": ("01-01", "03-31"),
    "q2": ("04-01", "06-30"),
    "q3": ("07-01", "09-30"),
    "q4": ("10-01", "12-31"),
}

MONTHS = {
    "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
    "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
    "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
}
_MONTH_YEAR = re.compile(
    r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\s+(20\d\d)\b",
    re.IGNORECASE,
)
_MONTH_TOKEN = re.compile(
    r"\b(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Intent:
    metric: str
    segment: str | None
    start: str | None
    end: str | None
    raw: str
    status: str | None = None
    region: str | None = None

    def filters(self) -> dict[str, str]:
        out: dict[str, str] = {}
        if self.segment:
            out["segment"] = self.segment
        if self.start:
            out["start"] = self.start
        if self.end:
            out["end"] = self.end
        if self.status:
            out["status"] = self.status
        if self.region:
            out["region"] = self.region
        return out


def _declared_definitions() -> list[MetricDefinition]:
    """Metrics loaded from a contract file, i.e. not the built-in four."""
    return [d for d in custom_metrics() if d.requires or d.pack_name]


def _declared_vocab() -> tuple[set[str], set[str]]:
    words: set[str] = set()
    statuses: set[str] = set()
    for definition in _declared_definitions():
        for phrase in (definition.name, definition.label, definition.unit, *definition.keywords):
            words.update(re.findall(r"[a-z0-9]+", phrase.lower()))
        statuses.update(definition.statuses)
        words.update(definition.statuses)
    return words, statuses


_IS_CONTRACTION = re.compile(r"\b(what|where|who|how|that|it|there|here)['’]s\b")
_SEGMENT_CUSTOMERS = "|".join(
    re.escape(alias) for aliases in SEGMENT_ALIASES.values() for alias in aliases
)


def _normalize_phrasing(question: str) -> str:
    text = _IS_CONTRACTION.sub(r"\1 is", question.lower())
    text = re.sub(r"\bwhats\b", "what is", text)
    # A passive verb with a named customer segment is a filter, not a grouping.
    text = re.sub(
        rf"\b(earned|generated|placed)\s+by\s+(?=(?:{_SEGMENT_CUSTOMERS})\s+customers\b)",
        r"\1 for ", text,
    )
    # In 'bring in during Q3', 'in' belongs to the verb, not the filter.
    return re.sub(r"\b(bring|brings|brought)\s+in\s+(?=during\b)", r"\1 ", text)


_CUSTOMER_SEGMENT = re.compile(
    r"^(\s*(?:which|what)\s+)customer\s+(?=segment\s+had\s+the\b)", re.IGNORECASE
)


def normalize_question(question: str) -> str:
    """Shared phrasing normalization for CLI, API, MCP and direct orchestrator runs."""
    text = unicodedata.normalize("NFKC", question)
    # NFKC folds fullwidth digits but not all decimal scripts. Period matching
    # and the unconsumed-token check must see the same ASCII representation.
    text = re.sub(r"\d", lambda m: str(unicodedata.decimal(m[0])), text)
    # Normalize separators only inside known aliases. In particular a dash
    # elsewhere could be subtraction, exclusion or a date separator.
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\b(mid|small)[‐–—](?=market\b|business\b)", r"\1-", text, flags=re.I)
    return _CUSTOMER_SEGMENT.sub(r"\1", text)


def _check_aggregations(text: str, named: list[str]) -> None:
    # Only specific metric phrases bind an operation. Check before broad aliases
    # such as 'how much ... make' can swallow an intervening 'on average'.
    if "aov" in named or "refund_rate" in named:
        # In a metric list, 'total net revenue and average order value' is valid.
        additive = r"(?:net\s+)?(?:revenue|sales)|order count|number of orders"
        probe = re.sub(rf"\b(?:total|sum of)\s+(?:{additive})\b", " ", text)
        if re.search(r"\b(?:total|sum)\b", probe.replace("_", " ")):
            raise UnsupportedQuestion("I cannot sum averages or rates. Ask separately.")
    # A compound receipt replays one metric at a time against the full question.
    for metric in ("aov", "order_count"):
        text = re.sub(METRIC_PATTERNS[metric], " ", text)
    words = text.replace("_", " ")
    if re.search(r"\b(?:average|avg|mean|per|each|every)\b|[/÷⁄∕]", words):
        raise UnsupportedQuestion(
            "Did you mean per customer or per order? I can verify average order value "
            "(net revenue per order), not an arbitrary average or denominator."
        )
    if re.search(r"\b(?:count|number)\b", words) or (
        re.search(r"\bhow\s+many\b", words)
        and not any(name not in METRIC_PATTERNS for name in named)
    ):
        raise UnsupportedQuestion("Please specify a supported count, such as order count.")


def _metric_mentions(q: str, named: list[str]) -> list[tuple[int, int]]:
    """Keep occurrence boundaries before one-part-per-metric planning loses them."""
    patterns = {name: METRIC_PATTERNS[name] for name in named if name in METRIC_PATTERNS}
    for definition in custom_metrics():
        if definition.name in named:
            keywords = sorted(definition.keywords, key=len, reverse=True)
            patterns[definition.name] = "|".join(rf"\b{re.escape(k)}" for k in keywords)
    mentions: list[tuple[int, int]] = []
    for pattern in patterns.values():
        matches = list(re.finditer(pattern, q))
        if len(matches) > 1:
            raise UnsupportedQuestion(
                "Please ask for each occurrence of the same metric separately, with its scope."
            )
        mentions.extend(match.span() for match in matches)
    return sorted(mentions)


def check_supported(
    question: str, metrics: tuple[str, ...], allow_relative: bool = False
) -> None:
    lowered = _normalize_phrasing(normalize_question(question))
    if "mrr" not in metrics and re.search(r"\b(?:subscriptions?|recurring|saas|mrr)\b", lowered):
        raise UnsupportedQuestion("This dataset cannot verify subscription metrics or MRR.")
    if "mrr" not in metrics and re.search(r"\b(?:current|currently|latest|snapshot)\b", lowered):
        raise UnsupportedQuestion("Please specify the order creation period explicitly.")
    if re.search(r"\bnet\b(?!\s+(?:revenue|sales)\b)", lowered):
        raise UnsupportedQuestion("Please specify net revenue or another supported metric.")
    # Recognize whole metric phrases, not a vocabulary of their component
    # nouns. A refund row is neither an order status nor a refund-rate request.
    residual = re.sub(METRIC_PATTERNS["refund_rate"], " ", lowered)
    for definition in custom_metrics():
        if definition.name in metrics:
            for keyword in definition.keywords:
                residual = re.sub(rf"\b{re.escape(keyword.lower())}\b", " ", residual)
    if re.search(r"\b(?:refunds?|items?|quantity|qty|price|units?)\b", residual):
        raise UnsupportedQuestion(
            "I cannot verify refund existence, refund amounts or item-level constraints. "
            "Refunded orders means order status; refund rate measures refunded dollars."
        )
    relative_year = bool(
        allow_relative and re.search(r"\b(?:last|this|previous)\s+year\b", lowered, re.I)
    )
    if allow_relative:
        lowered = _RELATIVE.sub(" ", lowered)
    if relative_year:
        # "March of last year" is a precise month inside a relative year.
        lowered = _MONTH_TOKEN.sub(" ", lowered)
    declared_words, _ = _declared_vocab()
    if declared_words:
        # Contract keywords are domain vocabulary, not unsupported analyses.
        for phrase in sorted(
            {
                phrase
                for d in _declared_definitions()
                for phrase in (d.name, d.label, *d.keywords)
            },
            key=len,
            reverse=True,
        ):
            lowered = lowered.replace(phrase.lower(), " ")
    named = named_metrics(question, metrics)
    _metric_mentions(normalize_question(question).lower(), named)
    _check_aggregations(lowered, named)
    # Recognised metric aliases (e.g. "monthly recurring" for MRR) are domain
    # vocabulary, not an unsupported temporal granularity.
    for metric in metrics:
        pattern = METRIC_PATTERNS.get(metric)
        if pattern:
            lowered = re.sub(pattern, " ", lowered)
    # An explicit "<month> <year>" is a precise period, not an unsupported month
    # name or relative date.
    lowered = _MONTH_YEAR.sub(" ", lowered)
    unsupported = _UNSUPPORTED.search(lowered)
    if unsupported:
        if unsupported.group(0).lower() in {"excluding", "except", "only"}:
            raise UnsupportedQuestion(
                "This question asks for an exclusion I cannot verify; I can filter one "
                "segment, region, order status and period, but I cannot exclude values."
            )
        raise UnsupportedQuestion(
            "This question asks for an analysis or qualifier outside what this run can "
            "verify (for example a forecast, a numeric threshold, or an unsupported "
            "aggregation/period). I can verify a single metric or a supported "
            "decomposition (group by segment/region/status, ranking, monthly series, "
            f"period/entity comparison): {', '.join(metrics)}."
        )


def named_metrics(question: str, metrics: tuple[str, ...]) -> list[str]:
    """Every metric the question names, in the pack's order (never silently one)."""
    q = normalize_question(question).lower()
    declared = [
        definition.name
        for definition in custom_metrics()
        if definition.name in metrics
        and any(re.search(rf"\b{re.escape(keyword)}", q) for keyword in definition.keywords)
    ]
    if declared:
        # An explicitly declared metric keyword takes precedence over a generic
        # built-in verb ("How many units did we sell?" is units, not revenue).
        return declared
    return [
        metric
        for metric in metrics
        if metric in METRIC_PATTERNS and re.search(METRIC_PATTERNS[metric], q)
    ]


# Words that may follow a filter preposition. Anything else would have to be
# dropped to answer, so it is refused instead.
_FILTER_POSITION = re.compile(
    r"\b(?:in|for|from|with|excluding|except)\s+(?:the\s+|our\s+|a\s+|an\s+|their\s+)?"
    r"([a-z0-9][a-z0-9_-]*)"
)
_FILTER_WORDS = frozenset(
    """
    the a an our their all each every
    customers customer accounts account orders order subscriptions subscription users user
    segments segment regions region status data dataset warehouse demo
    quarter quarters average mean total value number count
    mrr aov revenue sales net recurring monthly saas refund rate
    completed complete cancelled canceled refunded
    enterprise midmarket smb mid-market mid small business small-business
    na emea apac
    q1 q2 q3 q4 first second third fourth 1st 2nd 3rd 4th
    how many
    """.split()  # noqa: SIM905 - a word list is easier to extend as text
)


def _check_filter_words(question: str) -> None:
    """Refuse a filter value the parser does not understand (it would be dropped)."""
    for match in _FILTER_POSITION.finditer(question.lower()):
        word = match.group(1)
        if word.isdigit() or re.fullmatch(r"20\d\d(?:-\d\d(?:-\d\d)?)?", word):
            continue
        declared_words, _ = _declared_vocab()
        month_words = {m.lower() for m, _ in _MONTH_YEAR.findall(question.lower())}
        month_words |= {m.lower() for m in _MONTH_TOKEN.findall(question.lower())}
        if word not in _FILTER_WORDS and word not in declared_words and word not in month_words:
            raise UnsupportedQuestion(
                f"I do not understand {word!r} as a filter; I can verify segment, region, "
                "order status and a period."
            )


# Words the parser understands. Anything else is a constraint it would drop.
_CONSUMED = frozenset(
    """
    a an the and or of in on at to from between for with by per each every all any
    what which who whom whose how many much is are was were be been being do does did
    we our you your me please there here where it its their they them this that these those
    tell tells explain show shows list listed display displayed report reported say says said
    during over across within
    has have had get got give gives
    total value values number count average mean sum
    revenue sales net mrr aov monthly recurring subscription subscriptions
    order orders item items refund refunds rate quantity qty price unit
    customer customers account accounts user users segment segments region regions
    status data dataset warehouse demo saas table tables
    quarter quarters year years date dates period
    first second third fourth 1st 2nd 3rd 4th
    enterprise midmarket smb mid market small business
    na emea apac
    completed complete cancelled canceled refunded
    sell sold make made place placed placing bring brings brought earn earns earned
    generate generates generated
    current currently now latest as point time snapshot
    """ .split() + list(MONTHS)  # noqa: SIM905 - a word list is easier to extend
)

_ENTITY_ID = re.compile(r"\b[A-Za-z]{1,6}[-_]?\d{1,6}\b")


def _check_entity_ids(question: str) -> None:
    """Refuse an identifier the protocol cannot filter (it would answer the total)."""
    for match in _ENTITY_ID.finditer(question):
        token = match.group(0)
        lowered = token.lower()
        if re.fullmatch(r"q[1-4]", lowered) or re.fullmatch(r"20\d\d", token):
            continue
        raise UnsupportedQuestion(
            f"I do not understand {token!r} as an entity; I can verify segment, region, "
            "order status and a period."
        )


DATE_COLUMNS = (("orders", "created_at"), ("subscriptions", "effective_at"))


def dataset_years(dataset: Dataset) -> set[int]:
    """The calendar years the dataset's date columns mention."""
    years: set[int] = set()
    for table, rows in dataset.tables.items():
        first = rows[0] if rows else {}
        column = (
            "effective_at"
            if table == "subscriptions" and "effective_at" in first
            else "created_at"
        )
        for row in rows:
            match = re.match(r"(\d{4})-", str(row.get(column, "")))
            if match:
                years.add(int(match.group(1)))
    return years


_RELATIVE = re.compile(r"\b(last|this|previous)\s+(quarter|month|year)\b", re.IGNORECASE)


def dataset_reference_date(dataset: Dataset) -> str | None:
    """Latest date in the dataset, used to resolve relative periods deterministically."""
    dates: list[str] = []
    for table, column in DATE_COLUMNS:
        if table not in dataset.tables:
            continue
        for row in dataset.table(table):
            value = str(row.get(column, ""))
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                dates.append(value)
    return max(dates) if dates else None


def _relative_period(phrase: str, reference_date: str) -> tuple[str, str]:
    """Resolve 'last quarter' etc. from a dataset date, never from wall-clock time."""
    qualifier, unit = phrase.lower().split()
    year, month, _day = (int(part) for part in reference_date.split("-"))
    if unit == "year":
        target = year - 1 if qualifier in {"last", "previous"} else year
        return f"{target:04d}-01-01", f"{target:04d}-12-31"
    if unit == "quarter":
        quarter = (month - 1) // 3 + 1
        if qualifier in {"last", "previous"}:
            quarter -= 1
            if quarter == 0:
                quarter, year = 4, year - 1
        start_month = (quarter - 1) * 3 + 1
        end_month = start_month + 2
        last_day = calendar.monthrange(year, end_month)[1]
        return (
            f"{year:04d}-{start_month:02d}-01",
            f"{year:04d}-{end_month:02d}-{last_day:02d}",
        )
    if qualifier in {"last", "previous"}:
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{last_day:02d}"


# Comparison symbols, currency amounts and threshold phrases are constraints the
# protocol cannot represent; dropping them would certify a different question.
_NUMERIC_CONSTRAINT = re.compile(
    r"(?:[<>]=?|[≥≤])\s*(?:[$£€]\s*)?\d"
    r"|[$£€]\s*\d"
    r"|\b(?:over|under|above|below|more\s+than|less\s+than|greater\s+than|"
    r"fewer\s+than|at\s+least|at\s+most)\b\s*(?:[$£€]\s*)?\d"
    r"|\b\d+\s*\+",
    re.IGNORECASE,
)


def _check_unconsumed(question: str) -> None:
    """Refuse a content word the parser cannot account for (it would be dropped)."""
    if _NUMERIC_CONSTRAINT.search(question):
        raise UnsupportedQuestion("I cannot verify a numeric threshold or amount filter.")
    allowed = set(_CONSUMED)
    words, _ = _declared_vocab()
    allowed.update(words)
    for definition in custom_metrics():
        for phrase in (definition.name, *definition.keywords):
            allowed.update(re.findall(r"[a-z0-9]+", phrase.lower()))
    # A complete ISO date is a period, not an identifier. Everything else with
    # digits (ids, amounts, quantities) is a constraint the filters cannot carry.
    probe = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", question.lower())
    # Use the parser's word boundaries: e.g. '_2025' is not a matched year.
    probe = re.sub(r"\b(?:20\d\d|q[1-4])\b", " ", probe)
    for token in re.findall(r"[a-z0-9]+", probe):
        if token in allowed:
            continue
        if re.search(r"\d", token):
            raise UnsupportedQuestion(
                f"I cannot verify the numeric value {token!r}; I answer one metric "
                "without thresholds, ids or amounts."
            )
        raise UnsupportedQuestion(
            f"I do not understand {token!r} in this question; I can verify a metric for "
            "a segment, region, order status and period."
        )


_ORDER_STATUS = "|".join(word for words in STATUS_ALIASES.values() for word in words)
_COHORT = re.compile(
    r"\b(?:customers?|accounts?|users?)\b.*?"
    rf"\b(?:who|whose|that|with|having|had|have|has|placing|making|placed|got|{_ORDER_STATUS})\b"
    rf"|\b(?:{_ORDER_STATUS})\s+(?:customers?|accounts?|users?)\b"
    # Preserve the ledger demo's 'completed <segment> customers' shorthand.
    rf"|\b(?:refunded|cancelled|canceled)\s+(?:{_SEGMENT_CUSTOMERS})\s+"
    r"(?:customers?|accounts?|users?)\b"
    r"|\b(?:orders?|sales|revenue)\s+belonging\s+to\b"
)
_DATE_BOUND = re.compile(r"\b(from|since|until|before|after|to|between)\s+(?=\d{4}-\d{2}-\d{2}\b)")
_ISO_RANGE = re.compile(
    r"\b(?:between|from)\s+(\d{4}-\d{2}-\d{2})\s+(?:and|to|until)\s+"
    r"(\d{4}-\d{2}-\d{2})\b"
)
_SPELLED_QUARTER = re.compile(r"\b(" + "|".join(SPELLED_QUARTERS) + r")\s+quarter\b")


_POPULATIONS = {
    "segment": _SEGMENT_CUSTOMERS,
    "region": "|".join(REGIONS).lower(),
    "status": _ORDER_STATUS,
}


def _scope_clauses(q: str) -> list[str]:
    # Keep a filter's colon and the 'and' inside an ISO range attached.
    q = re.sub(r"\b(segment|region|status)\s*:", r"\1 =", q)
    clauses = re.split(r"\band\b|[,;&.?:]", _ISO_RANGE.sub(r"from \1 to \2", q))
    return [c.strip() for c in clauses if c.strip()]


def _check_coordinated_scopes(q: str) -> None:
    """An unfiltered clause must not inherit its neighbour's narrower scope."""
    clauses = _scope_clauses(q)
    if len(clauses) < 2:
        return
    full_year = subperiod = full_population = False
    populations: set[frozenset[str]] = set()
    explicit = True
    for index, clause in enumerate(clauses):
        if _MONTH_TOKEN.search(clause) or re.search(r"\b(?:q[1-4]|quarter|month)\b", clause):
            subperiod = True
        elif re.search(r"\b(?:20\d\d|year)\b", clause):
            full_year = True
        dimensions = frozenset(
            key for key, values in _POPULATIONS.items() if re.search(rf"\b(?:{values})\b", clause)
        )
        # A standalone population after a separator may be a second request,
        # even if the first clause has no filter ("Q3; EMEA"). Repetition of
        # the same population is harmless; conflicting values fail below.
        noun = r"(?:customers?|accounts?|users?|orders?|regions?|segments?)"
        bare = any(
            re.fullmatch(rf"(?:{_POPULATIONS[key]})(?: {noun})?", clause) for key in dimensions
        )
        incomplete = re.fullmatch(rf"(?:for )?(?:(?:all|any)(?: {noun})?|{noun})", clause)
        if index and (incomplete or (bare and dimensions not in populations)):
            raise UnsupportedQuestion("Specify one population for the question.")
        if dimensions:
            populations.add(dimensions)
            # Explicit predicates such as 'region = APAC and status = cancelled'
            # specify an intersection. Two natural-language populations do not.
            explicit &= all(
                re.search(rf"\b{key}\s*(?:[=:]|\bis\b)", clause) is not None
                for key in dimensions
            )
        if re.search(r"\b(?:all|any)\b", clause) and not dimensions:
            full_population = True
    if (full_year and subperiod) or (full_population and populations):
        raise UnsupportedQuestion("Ask for the full scope and the subset separately.")
    # Conflicting values of the same dimension are rejected by parse_filters.
    if len(populations) > 1 and not explicit:
        raise UnsupportedQuestion(
            "Ask for each population separately or specify one intersection with named filters."
        )


def _check_filter_syntax(q: str) -> None:
    """Account for punctuation and partial phrases before tokenization loses them."""
    # Bind a dimension to its own domain before stripping operators. Otherwise
    # 'region is completed' could silently turn into a status predicate.
    probe = q
    for key, values in _POPULATIONS.items():
        probe = re.sub(rf"\b{key}\s*(?:[=:]|\bis\b)?\s*\b(?:{values})\b", " ", probe)
        probe = re.sub(rf"\b(?:{values})\s+{key}\b", " ", probe)
    if re.search(r"\b(?:status|region|segment)\b", probe):
        raise UnsupportedQuestion("Name a supported value for each filter dimension.")
    probe = re.sub(rf"\b(?:{_SEGMENT_CUSTOMERS})\b", " ", probe)
    if re.search(r"\b(?:mid|market|small|business)\b", probe):
        raise UnsupportedQuestion("Name a supported segment: enterprise, mid-market or SMB.")
    # Reject other symbols, including Unicode inequalities, underscores and
    # invisible separators. The only other supported dash is inside ISO dates.
    probe = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", probe)
    if re.search(r"[^a-z0-9\s.,?:;'’\"()&]", probe):
        raise UnsupportedQuestion("Use a named filter or equality; I cannot verify this operator.")
    period = _DATE_BOUND.sub(" ", _ISO_RANGE.sub(" ", q))
    if re.search(
        rf"\bfrom\s+(?:the\s+)?(?:q[1-4]|20\d\d|{'|'.join(MONTHS)}|"
        rf"{'|'.join(SPELLED_QUARTERS)}|last|previous|this)\b", period,
    ):
        raise UnsupportedQuestion("For an open period use from followed by an ISO date.")
    period = _SPELLED_QUARTER.sub(" ", _RELATIVE.sub(" ", period))
    period = re.sub(r"\byear\s+20\d\d\b", " ", period)
    if re.search(
        rf"\b(?:{'|'.join(SPELLED_QUARTERS)}|quarters?|years?|between|to|as|now|dates?)\b",
        period,
    ):
        raise UnsupportedQuestion("Name one period or an explicit ISO date range.")


def parse_filters(
    question: str,
    default_year: int | None = 2026,
    reference_date: str | None = None,
) -> dict[str, str]:
    """The segment and period a question names, with no metric decision.

    `default_year` is the year a bare "Q3" means; None refuses it because the data
    cannot say which year is meant. Relative periods are resolved from
    `reference_date` (the dataset's latest date), never from wall-clock time.
    """
    question = normalize_question(question)
    q = question.lower()
    # Treat punctuation and invisible separators as word breaks for this guard
    # only: dates and other filters still need the original delimiters.
    if _COHORT.search(re.sub(r"[\W_]+", " ", q)):
        raise UnsupportedQuestion(
            "I can filter individual orders, not customer cohorts based on other orders. "
            "Please ask for an order status or a named customer segment instead."
        )
    _check_filter_syntax(q)
    _check_coordinated_scopes(q)
    relatives = [match.group(0) for match in _RELATIVE.finditer(q)]
    if relatives and (len(relatives) > 1 or reference_date is None):
        raise UnsupportedQuestion(
            "I can resolve at most one relative period against a dataset date."
        )
    relative_phrase = relatives[0] if relatives else None
    rel_unit = relative_phrase.split()[1] if relative_phrase else ""
    if relative_phrase:
        assert reference_date is not None
        relative_start, relative_end = _relative_period(relative_phrase, reference_date)
        relative_year: str | None = relative_start[:4]
    else:
        relative_start, relative_end = None, None
        relative_year = None
    cleaned_question = _RELATIVE.sub(" ", _normalize_phrasing(question))
    q = _RELATIVE.sub(" ", q)
    if re.search(r"\bor\b", q):
        raise UnsupportedQuestion(
            "This question joins alternatives with 'or'; I verify one filter combination "
            "at a time and will not turn a union into an intersection."
        )
    if OTHER_REGIONS.search(q):
        raise UnsupportedQuestion(
            "I can filter region only by NA, EMEA or APAC; that place is not one of them."
        )
    _, declared_statuses = _declared_vocab()
    blocked = [
        match.group(0)
        for match in UNSUPPORTED_STATUSES.finditer(q)
        if match.group(0).lower() not in declared_statuses
    ]
    if blocked:
        raise UnsupportedQuestion(
            "That order status is not supported; I can filter completed, cancelled or "
            "refunded orders."
        )
    segments = [
        s for s in SEGMENTS
        if any(re.search(rf"\b{re.escape(alias)}\b", q) for alias in SEGMENT_ALIASES.get(s, (s,)))
    ]
    if len(segments) > 1:
        raise UnsupportedQuestion(
            f"This question names more than one segment ({', '.join(segments)}); each is "
            "verified separately. Ask them one at a time, or group by segment."
        )
    segment = segments[0] if segments else None
    start: str | None = None
    end: str | None = None
    # Explicit ISO ranges ("from X to Y", "between X and Y") take precedence over
    # year/quarter fallback - dropping them would silently certify a different period.
    ranges = _ISO_RANGE.findall(q)
    cleaned_question = _ISO_RANGE.sub(" ", cleaned_question)
    q_no_range = _ISO_RANGE.sub(" ", q)
    if len(ranges) > 1:
        raise UnsupportedQuestion("This question names more than one date range.")
    for range_start, range_end in ranges:
        try:
            if date.fromisoformat(range_start) > date.fromisoformat(range_end):
                raise UnsupportedQuestion("The date range ends before it starts.")
        except ValueError as exc:
            raise UnsupportedQuestion(
                "That date range is not a valid calendar date."
            ) from exc
    iso_dates = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", q_no_range)
    q_no_range = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", q_no_range)
    if len(iso_dates) > 1:
        raise UnsupportedQuestion(
            "This question names more than one date; I verify one claim at a time."
        )
    if iso_dates and ranges:
        raise UnsupportedQuestion(
            "This question mixes an explicit date with a date range; I verify one claim at a time."
        )
    single_date = iso_dates[0] if iso_dates else None
    if single_date:
        try:
            day = date.fromisoformat(single_date)
        except ValueError as exc:
            raise UnsupportedQuestion("That date is not a valid calendar date.") from exc
    quarters = {f"q{value}" for value in re.findall(r"\bq([1-4])\b", q_no_range)}
    quarters |= {SPELLED_QUARTERS[value] for value in _SPELLED_QUARTER.findall(q_no_range)}
    if len(quarters) > 1:
        raise UnsupportedQuestion(
            f"This question names more than one quarter ({', '.join(sorted(quarters))}); "
            "I verify one claim at a time."
        )
    quarter_key = next(iter(quarters), None)
    years = set(re.findall(r"\b(20\d\d)\b", q_no_range))
    if len(years) > 1:
        raise UnsupportedQuestion(
            f"This question names more than one year ({', '.join(sorted(years))}); "
            "I verify one claim at a time."
        )
    year_match = re.search(r"\b(20\d\d)\b", q_no_range)
    named_months = _MONTH_YEAR.findall(q_no_range)
    if len(named_months) > 1:
        raise UnsupportedQuestion(
            "This question names more than one month; I verify one claim at a time."
        )
    month_tokens = [
        token.lower()
        for token in _MONTH_TOKEN.findall(_MONTH_YEAR.sub(" ", q_no_range))
    ]
    if len(month_tokens) > 1 or (named_months and month_tokens):
        raise UnsupportedQuestion(
            "This question names more than one month; I verify one claim at a time."
        )
    if quarter_key and (named_months or month_tokens):
        raise UnsupportedQuestion(
            "This question mixes a month with a quarter; I verify one period at a time."
        )
    if relative_phrase:
        if ranges or single_date:
            raise UnsupportedQuestion(
                "This question mixes a relative period with an explicit date; "
                "I verify one claim at a time."
            )
        if rel_unit == "year":
            if year_match or named_months:
                raise UnsupportedQuestion(
                    "This question mixes a relative year with an explicit year; "
                    "I verify one claim at a time."
                )
        elif quarter_key or named_months or month_tokens or year_match:
            raise UnsupportedQuestion(
                "This question mixes a relative period with another period; "
                "I verify one claim at a time."
            )
    if ranges:
        start, end = ranges[0]
        if (
            quarter_key
            or named_months
            or month_tokens
            or year_match
            or len(re.findall(r"\b20\d\d\b", q)) > 2
        ):
            raise UnsupportedQuestion(
                "This question mixes an explicit date range with another period; "
                "I verify one claim at a time."
            )
    elif single_date:
        if quarter_key or named_months or month_tokens or year_match:
            raise UnsupportedQuestion(
                "This question mixes an explicit date with another period; "
                "I verify one claim at a time."
            )
        # Both execution paths use inclusive bounds. Consume a qualifier only
        # when it belongs to this date, never as general filler vocabulary.
        bound = _DATE_BOUND.search(q)
        if bound:
            qualifier = bound.group(1)
            cleaned_question = _DATE_BOUND.sub("", cleaned_question)
            try:
                if qualifier in {"from", "since"}:
                    start = single_date
                elif qualifier in {"until", "to"}:
                    end = single_date
                elif qualifier == "before":
                    end = (day - timedelta(days=1)).isoformat()
                elif qualifier == "after":
                    start = (day + timedelta(days=1)).isoformat()
                else:
                    raise UnsupportedQuestion("Please give both dates for a between range.")
            except OverflowError as exc:
                raise UnsupportedQuestion("That bound falls outside the calendar.") from exc
        elif re.search(r"\b(?:from|to)[\W_]+\d{4}-", q):
            raise UnsupportedQuestion("Please put the date directly after its bound.")
        else:
            start, end = single_date, single_date
    elif named_months:
        month_word, year = named_months[0]
        month = MONTHS[month_word.lower()]
        last_day = calendar.monthrange(int(year), month)[1]
        start, end = f"{year}-{month:02d}-01", f"{year}-{month:02d}-{last_day:02d}"
    elif month_tokens:
        if rel_unit == "year" and relative_year is not None:
            month = MONTHS[month_tokens[0]]
            year = relative_year
            last_day = calendar.monthrange(int(year), month)[1]
            start = f"{year}-{month:02d}-01"
            end = f"{year}-{month:02d}-{last_day:02d}"
        else:
            raise UnsupportedQuestion(
                "I cannot tell which year that month is in; name it (e.g. March 2025)."
            )
    elif quarter_key:
        if rel_unit == "year" and relative_year is not None:
            year = relative_year
        elif year_match:
            year = year_match.group(1)
        elif default_year is None:
            raise UnsupportedQuestion(
                "I cannot tell which year that quarter is in; name it (e.g. Q3 2025)."
            )
        else:
            year = str(default_year)
        suffix_start, suffix_end = QUARTERS[quarter_key]
        start, end = f"{year}-{suffix_start}", f"{year}-{suffix_end}"
    elif year_match:
        start, end = f"{year_match.group(1)}-01-01", f"{year_match.group(1)}-12-31"
    out: dict[str, str] = {}
    if segment:
        out["segment"] = segment
    if start:
        out["start"] = start
    if end:
        out["end"] = end
    status_aliases = dict(STATUS_ALIASES)
    for word in declared_statuses:
        status_aliases.setdefault(word, (word,))
    statuses_present = [
        canonical
        for canonical, words in status_aliases.items()
        if any(re.search(rf"\b{word}\b", q) for word in words)
    ]
    if len(statuses_present) > 1:
        raise UnsupportedQuestion(
            f"This question names more than one order status "
            f"({', '.join(statuses_present)}); I verify one claim at a time."
        )
    status = statuses_present[0] if statuses_present else None
    if status:
        out["status"] = status
    regions_present = [r for r in REGIONS if re.search(rf"\b{r.lower()}\b", q)]
    if len(regions_present) > 1:
        raise UnsupportedQuestion(
            f"This question names more than one region ({', '.join(regions_present)}); "
            "I can filter one region at a time and will not silently drop a constraint."
        )
    region = regions_present[0] if regions_present else None
    if region:
        out["region"] = region
    if (start or end or relative_start) and re.search(r"\b(?:all|any)\s+time\b", q):
        raise UnsupportedQuestion("Ask for the full period and the subset separately.")
    for key, population in (
        ("segment", "customers?|accounts?|users?|segments?"),
        ("region", "regions?"),
        ("status", "orders?|statuses"),
    ):
        if key in out and re.search(rf"\b(?:all|any)\s+(?:{population})\b", q):
            raise UnsupportedQuestion("Ask for the full population and the subset separately.")
    if out and re.search(r"\b(?:and (?:for )?all(?!\s+\w)|all and)\b", q):
        raise UnsupportedQuestion("Specify one population for the question.")
    if relative_start and relative_end and start is None:
        start, end = relative_start, relative_end
        out["start"], out["end"] = relative_start, relative_end
    _check_filter_words(cleaned_question)
    _check_entity_ids(cleaned_question)
    _check_unconsumed(cleaned_question)
    return out


def shared_metric_filters(
    question: str, named: list[str], default_year: int | None, reference_date: str | None,
) -> dict[str, str]:
    """Only share an outer scope or filters repeated for every metric."""
    question = normalize_question(question)
    filters = parse_filters(question, default_year, reference_date)
    q = question.lower()
    clarification = (
        "I cannot verify that these metrics share one scope. Ask separately or list "
        "the metrics together, followed by one population, order status and period."
    )
    # In 'how many completed orders and AOV', the status is *inside* the
    # metric match, invisible to prefix/interior/suffix scope checks below.
    if "order_count" in named and re.search(r"\b(?:how many|number of|count of) (?!orders\b)", q):
        raise UnsupportedQuestion(clarification)
    mentions = _metric_mentions(q, named)
    prefix = q[:mentions[0][0]]
    suffix = q[mentions[-1][1]:]
    # A year on one metric and a quarter on another can collapse to a single
    # quarter when parsed together. Check the outer phrases independently too.
    before = parse_filters(prefix, default_year, reference_date)
    after = parse_filters(suffix, default_year, reference_date)
    if not before.items() <= filters.items() or not after.items() <= filters.items():
        raise UnsupportedQuestion(clarification)

    # A suffix after a metric list ("revenue and AOV in Q3") is shared.
    # A filter *inside* the list must be independently present in each clause.
    interior = q[mentions[0][1]:mentions[-1][0]]
    local = parse_filters(interior, default_year, reference_date)
    # A leading modifier ("enterprise revenue") beside a different trailing
    # filter could qualify only the first metric. An introductory clause such
    # as "For enterprise customers, what was ..." scopes the entire list.
    if before and after and "," not in prefix:
        local.update(before)
    # 'All customers' leaves no filter entry. Require narrower populations to
    # be repeated, but still allow a shared trailing period. 'All time' also
    # conflicts with a period on a different metric.
    unrestricted = r"\b(?:all|any|every)\b"
    if re.search(unrestricted, prefix + " " + interior) or (
        before and re.search(unrestricted, suffix)
    ):
        local.update({k: v for k, v in filters.items() if k not in {"start", "end"}})
    if "start" in filters and re.search(
        rf"{unrestricted}\s+(?:time|years?|quarters?|months?|dates?|periods?)\b", q
    ):
        raise UnsupportedQuestion(clarification)
    if local:
        clauses = _scope_clauses(q)
        parts = [part for part in clauses if named_metrics(part, tuple(named))]
        if len(parts) != len(named):
            raise UnsupportedQuestion(clarification)
        for part in parts:
            scope = parse_filters(part, default_year, reference_date)
            if not local.items() <= scope.items() or not scope.items() <= filters.items():
                raise UnsupportedQuestion(clarification)
    return filters


def parse_intent(
    question: str,
    metrics: tuple[str, ...] = WAREHOUSE_PACK.metrics,
    default_year: int | None = 2026,
    reference_date: str | None = None,
) -> Intent:
    question = normalize_question(question)
    check_supported(question, metrics, allow_relative=reference_date is not None)
    q = question.lower()
    named = named_metrics(question, metrics)
    if len(named) > 1:
        raise UnsupportedQuestion(
            "This question names more than one metric "
            f"({', '.join(named)}); each is verified separately. Ask them one at a time."
        )
    if named:
        metric = named[0]
    elif len(metrics) == 1:
        asked = [m for m in METRIC_PATTERNS if re.search(METRIC_PATTERNS[m], q)]
        if asked:
            raise UnsupportedQuestion(
                f"This dataset cannot verify {', '.join(asked)}; it can check "
                f"{', '.join(metrics)}. I will not answer a different metric instead."
            )
        metric = metrics[0]
    else:
        raise UnsupportedQuestion(
            "This question does not name something I can verify. On this dataset I can "
            f"check: {', '.join(metrics)}."
        )
    filters = parse_filters(question, default_year, reference_date)
    return Intent(
        metric=metric,
        segment=filters.get("segment"),
        start=filters.get("start"),
        end=filters.get("end"),
        status=filters.get("status"),
        region=filters.get("region"),
        raw=question,
    )
