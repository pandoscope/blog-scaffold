"""Parse HTML into a tree of elements, enough to query what the shortcodes render."""

from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Element:
    """An HTML element: its tag, its attributes, and its children, elements or strings."""

    def __init__(self, tag: str, attrs: dict[str, str | None], parent: "Element | None"):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list["Element | str"] = []

    def __repr__(self) -> str:
        return f"<{self.tag} {self.attrs}>"

    def classes(self) -> list[str]:
        return (self.attrs.get("class") or "").split()

    def text(self) -> str:
        """Return the text of the element and its descendants, whitespace collapsed to single spaces."""
        return " ".join(self._raw_text().split())

    def _raw_text(self) -> str:
        return "".join(child if isinstance(child, str) else child._raw_text() for child in self.children)

    def descendants(self) -> list["Element"]:
        """Return every element below this one, in document order."""
        found = []
        for child in self.children:
            if isinstance(child, Element):
                found.append(child)
                found += child.descendants()
        return found

    def find_all(self, tag: str | None = None, cls: str | None = None, **attrs: str) -> list["Element"]:
        """Return the descendants with `tag`, class `cls` and the attribute values `attrs`; None matches any.

        An attribute name in `attrs` uses an underscore for a hyphen, e.g. data_slug for data-slug.
        """
        wanted = {name.replace("_", "-"): value for name, value in attrs.items()}
        return [
            element
            for element in self.descendants()
            if (tag is None or element.tag == tag)
            and (cls is None or cls in element.classes())
            and all(element.attrs.get(name) == value for name, value in wanted.items())
        ]

    def find(self, tag: str | None = None, cls: str | None = None, **attrs: str) -> "Element":
        """Return the first match of find_all.

        Errors:
            AssertionError naming the query when nothing matches.
        """
        found = self.find_all(tag, cls, **attrs)
        if not found:
            raise AssertionError(f"No element tag={tag!r} cls={cls!r} attrs={attrs!r} below {self!r}")
        return found[0]


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("#document", {}, None)
        self.current = self.root

    def handle_starttag(self, tag, attrs):
        element = Element(tag, dict(attrs), self.current)
        self.current.children.append(element)
        if tag not in VOID:
            self.current = element

    def handle_startendtag(self, tag, attrs):
        self.current.children.append(Element(tag, dict(attrs), self.current))

    def handle_endtag(self, tag):
        # An end tag closes the nearest open element with its tag, and any left open inside it.
        element = self.current
        while element is not None and element.tag != tag:
            element = element.parent
        if element is not None and element.parent is not None:
            self.current = element.parent

    def handle_data(self, data):
        self.current.children.append(data)


def parse(html: str) -> Element:
    """Return the document of `html` as a tree; the root's tag is "#document"."""
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


def item_value(element: Element) -> str:
    """Return the microdata value of an element that has an itemprop.

    Returns:
        The content of a meta, the href of an a or link, the datetime of a time,
        else the element's text.
    """
    if element.tag == "meta":
        return element.attrs.get("content") or ""
    if element.tag in ("a", "link", "area"):
        return element.attrs.get("href") or ""
    if element.tag == "time" and element.attrs.get("datetime"):
        return element.attrs["datetime"]
    return element.text()
