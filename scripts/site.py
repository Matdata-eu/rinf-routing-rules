"""Build the GitHub Pages site: the vocabulary and the rules as Turtle and as HTML pages whose
anchors are the terms' local names, so https://w3id.org/rinf-routing/ns#key lands on the term.

    python scripts/site.py _site
"""

from __future__ import annotations

import html
import shutil
import sys
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH

ROOT = Path(__file__).resolve().parents[1]
RR = Namespace("http://w3id.org/rinf-routing/ns#")
RULE = "http://w3id.org/rinf-routing/rules#"
COMPAT = Namespace("http://w3id.org/tripletrail/compat#")
REPO = "https://github.com/Matdata-eu/rinf-routing-rules"

STYLE = """body{font:16px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#1d1d1d}
code{background:#f3f3f3;padding:0 .2em}dt{font-weight:600;margin-top:1.2rem}dd{margin-left:1rem}
section{border-top:1px solid #ddd;padding:.5rem 0}h2{font-size:1.15rem;margin:.8rem 0 .3rem}
:target{background:#fff6c8}.meta{color:#555;font-size:.9rem}"""


def _text(g: Graph, s, p) -> str:
    """The English (or untagged) value of ``p``, else any."""
    values = list(g.objects(s, p))
    for v in values:
        if isinstance(v, Literal) and v.language in (None, "en"):
            return str(v)
    return str(values[0]) if values else ""


def _short(g: Graph, term) -> str:
    try:
        return g.namespace_manager.normalizeUri(term) if isinstance(term, URIRef) else str(term)
    except Exception:  # noqa: BLE001 - a term without a known prefix
        return str(term)


def _page(title: str, intro: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{STYLE}</style></head><body>
<h1>{html.escape(title)}</h1>
<p>{intro}</p>
{body}
<p class="meta">Source: <a href="{REPO}">{REPO}</a>. Licence: CC BY 4.0.</p>
</body></html>
"""


def vocabulary(g: Graph) -> str:
    terms = sorted({s for s in g.subjects() if isinstance(s, URIRef) and str(s).startswith(str(RR))})
    parts = []
    for t in terms:
        name = str(t)[len(str(RR)) :]
        types = ", ".join(_short(g, c) for c in g.objects(t, RDF.type))
        parts.append(
            f'<section id="{html.escape(name)}"><h2><code>rr:{html.escape(name)}</code> '
            f"{html.escape(_text(g, t, RDFS.label))}</h2>"
            f'<p class="meta">{html.escape(types)}</p><p>{html.escape(_text(g, t, RDFS.comment))}</p></section>'
        )
    version = _text(g, URIRef("http://w3id.org/rinf-routing/ns"), OWL.versionInfo)
    return _page(
        "RINF Routing vocabulary",
        f'Namespace <code>{RR}</code>, version {html.escape(version)}. As Turtle: <a href="ns.ttl">ns.ttl</a>. '
        'How rules use it: <a href="rules.html">the rules</a> and the '
        f'<a href="{REPO}/blob/main/docs/rules.md">authoring guide</a>.',
        "\n".join(parts),
    )


def rules(g: Graph) -> str:
    parts = []
    for r in sorted(g.subjects(RDF.type, COMPAT.Rule), key=str):
        if not str(r).startswith(RULE):
            continue
        name = str(r)[len(RULE) :]
        fields = [
            ("key", _text(g, r, RR.key)),
            ("category", ", ".join(_short(g, x) for x in g.objects(r, RR.category))),
            ("derogable", _text(g, r, RR.derogable)),
            ("scope", ", ".join(_short(g, x) for x in g.objects(r, RR.scope))),
            ("mitigations", ", ".join(sorted(_short(g, x) for x in g.objects(r, RR.mitigation)))),
            ("message", _text(g, r, SH.message)),
            ("when RINF has no value", _text(g, r, RR.messageWhenMissing)),
        ]
        rows = "".join(f"<dt>{k}</dt><dd>{html.escape(v)}</dd>" for k, v in fields if v)
        label = _text(g, r, RDFS.label) or name
        parts.append(
            f'<section id="{html.escape(name)}"><h2><code>rule:{html.escape(name)}</code> {html.escape(label)}</h2>'
            f"<dl>{rows}</dl></section>"
        )
    return _page(
        "RINF Routing vehicle compatibility rules",
        f'Namespace <code>{RULE}</code>. As Turtle: <a href="rules.ttl">rules.ttl</a>. '
        'Terms: <a href="ns.html">the vocabulary</a>. Each rule has its test cases in '
        f'<a href="{REPO}/tree/main/rules/tests">rules/tests</a>.',
        "\n".join(parts),
    )


def main(out: Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    vocab = Graph().parse(ROOT / "ontology" / "rr.ttl")
    rule_set = Graph().parse(ROOT / "rules" / "rules.ttl")
    shutil.copy(ROOT / "ontology" / "rr.ttl", out / "ns.ttl")
    shutil.copy(ROOT / "ontology" / "rr-shapes.ttl", out / "shapes.ttl")
    shutil.copy(ROOT / "rules" / "rules.ttl", out / "rules.ttl")
    (out / "ns.html").write_text(vocabulary(vocab))
    (out / "rules.html").write_text(rules(rule_set))
    (out / "index.html").write_text(
        _page(
            "RINF Routing rules and vocabulary",
            "The vehicle compatibility rules RINF Routing and RINF Atlas check trains against the EU "
            'Register of Infrastructure (RINF) with, and the vocabulary they use: <a href="rules.html">rules</a>, '
            '<a href="ns.html">vocabulary</a>, <a href="shapes.ttl">SHACL shapes</a>.',
            "",
        )
    )
    (out / ".nojekyll").write_text("")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "_site"))
