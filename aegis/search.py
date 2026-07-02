from dataclasses import dataclass
from pathlib import Path

from aegis.knowledge import load_packs, read_document
from aegis.journal import categories as journal_categories, entries as journal_entries, title_from_entry
from aegis.inventory import categories as inventory_categories, items as inventory_items, title_from_item


FILTER_PREFIXES = {"pack", "tag", "title", "body", "meta"}


@dataclass
class SearchResult:
    pack_name: str
    document_title: str
    path: Path
    line: int
    preview: str
    tags: list[str] | None = None

    def __post_init__(self) -> None:
        if self.tags is None:
            self.tags = []


@dataclass
class SearchFilter:
    kind: str = ""  # "" means no filter (default search)
    pack_id: str = ""
    term: str = ""


def parse_filter(query: str) -> SearchFilter:
    """Parse a single leading ``prefix:`` filter from a search query.

    Only the prefixes in ``FILTER_PREFIXES`` are recognized. Anything else
    (including colons inside ordinary queries) is treated as a literal search.
    Optional whitespace after the prefix is ignored.
    """
    raw = query.strip()
    prefix, separator, rest = raw.partition(":")
    key = prefix.strip().lower()
    if not separator or key not in FILTER_PREFIXES:
        return SearchFilter(kind="", term=raw)

    rest = rest.strip()
    if key == "pack":
        pack_id, _, term = rest.partition(" ")
        return SearchFilter(kind="pack", pack_id=pack_id.strip().lower(), term=term.strip())
    return SearchFilter(kind=key, term=rest)


def _metadata_text(doc) -> str:
    return " ".join(
        [
            doc.title,
            " ".join(doc.tags or []),
            doc.author,
            doc.revision,
            doc.summary,
        ]
    ).lower()


def _metadata_result(source: str, doc) -> SearchResult:
    return SearchResult(
        pack_name=source,
        document_title=doc.title,
        path=doc.path,
        line=1,
        preview=(doc.summary or doc.title)[:80],
        tags=doc.tags,
    )


def _body_result(source: str, doc, term: str) -> SearchResult | None:
    body = doc.body or read_document(doc.path)
    for idx, line in enumerate(body.splitlines(), start=1):
        if term in line.lower():
            return SearchResult(
                pack_name=source,
                document_title=doc.title,
                path=doc.path,
                line=idx,
                preview=line.strip()[:80],
                tags=doc.tags,
            )
    return None


def _search_file(source: str, title: str, path: Path, query: str) -> SearchResult | None:
    try:
        lines = path.read_text(errors="replace").splitlines()
    except Exception:
        return None

    for idx, line in enumerate(lines, start=1):
        if query in line.lower():
            return SearchResult(
                pack_name=source,
                document_title=title,
                path=path,
                line=idx,
                preview=line.strip()[:80],
            )
    return None


def _search_knowledge_document(source: str, doc, query: str) -> SearchResult | None:
    if query in _metadata_text(doc):
        return _metadata_result(source, doc)

    # Metadata did not match: read the Markdown body only now (lazy).
    return _body_result(source, doc, query)


# --- Filtered matchers (Knowledge only). Each reduces the candidate set. ---


def _match_meta(source: str, doc, term: str) -> SearchResult | None:
    if term in _metadata_text(doc):
        return _metadata_result(source, doc)
    return None


def _match_tag(source: str, doc, term: str) -> SearchResult | None:
    if term in " ".join(doc.tags or []).lower():
        return _metadata_result(source, doc)
    return None


def _match_title(source: str, doc, term: str) -> SearchResult | None:
    if term in doc.title.lower():
        return _metadata_result(source, doc)
    return None


def _match_body(source: str, doc, term: str) -> SearchResult | None:
    return _body_result(source, doc, term)


_FIELD_MATCHERS = {
    "meta": _match_meta,
    "tag": _match_tag,
    "title": _match_title,
    "body": _match_body,
}


def _search_pack(pack_id: str, term: str) -> list[SearchResult]:
    results = []
    for pack in load_packs():
        if pack.pack_id.lower() != pack_id and pack.name.lower() != pack_id:
            continue
        source = f"Knowledge/{pack.name}"
        for doc in pack.documents:
            # No term: browse the pack (list its documents). Otherwise normal search.
            result = _metadata_result(source, doc) if not term else _search_knowledge_document(source, doc, term)
            if result:
                results.append(result)
    return results


def _search_filtered(search_filter: SearchFilter) -> list[SearchResult]:
    term = search_filter.term.strip().lower()

    if search_filter.kind == "pack":
        if not search_filter.pack_id:
            return []
        return _search_pack(search_filter.pack_id, term)

    if not term:
        return []

    matcher = _FIELD_MATCHERS[search_filter.kind]
    results = []
    for pack in load_packs():
        source = f"Knowledge/{pack.name}"
        for doc in pack.documents:
            result = matcher(source, doc, term)
            if result:
                results.append(result)
    return results


def _search_unfiltered(query: str) -> list[SearchResult]:
    query = query.strip().lower()
    if not query:
        return []

    results = []

    for pack in load_packs():
        for doc in pack.documents:
            result = _search_knowledge_document(f"Knowledge/{pack.name}", doc, query)
            if result:
                results.append(result)

    for category in journal_categories():
        for entry in journal_entries(category):
            result = _search_file(f"Journal/{category.title()}", title_from_entry(entry), entry, query)
            if result:
                results.append(result)

    for category in inventory_categories():
        for item in inventory_items(category):
            result = _search_file(f"Inventory/{category.title()}", title_from_item(item), item, query)
            if result:
                results.append(result)

    return results


def search_all(query: str) -> list[SearchResult]:
    search_filter = parse_filter(query)
    if search_filter.kind == "":
        return _search_unfiltered(search_filter.term)
    return _search_filtered(search_filter)
