"""Represent, read and write a single ASCII USDA layer with its authored links."""

import ast
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .shared_errors import SceneError


class Target(str):
    """A prim or property path enclosed in angle brackets."""


class Asset(str):
    """An asset path enclosed in at signs."""


@dataclass
class Attr:
    type_name: str
    value: object
    qualifier: str = ""
    metadata: dict = field(default_factory=dict)


@dataclass(eq=False)
class Prim:
    name: str
    type_name: str = ""
    specifier: str = "def"
    children: dict = field(default_factory=dict)
    attrs: dict = field(default_factory=dict)
    refs: list = field(default_factory=list)
    selections: dict = field(default_factory=dict)
    payloads: list = field(default_factory=list)
    variants: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    arc_ops: dict = field(default_factory=dict)

    def __post_init__(self):
        self.path = "/" + self.name

    def add(self, name, type_name="", specifier="def"):
        child = Prim(name, type_name, specifier)
        child.path = self.path + "/" + name
        self.children[name] = child
        return child

    def walk(self):
        yield self
        for child in self.children.values():
            yield from child.walk()


@dataclass
class Layer:
    roots: dict = field(default_factory=dict)
    default_prim: str = ""
    sublayers: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def get(self, path):
        parts = str(path).strip("/").split("/")
        prim = self.roots.get(parts[0])
        for name in parts[1:]:
            if prim is None:
                break
            prim = prim.children.get(name)
        return prim

    def walk(self):
        for prim in self.roots.values():
            yield from prim.walk()

    def text(self):
        metadata = dict(self.metadata)
        if self.default_prim:
            metadata["defaultPrim"] = self.default_prim
        if self.sublayers:
            metadata["subLayers"] = [Asset(p) for p in self.sublayers]
        lines = ["#usda 1.0"]
        _header(lines, "", "", metadata)
        for prim in self.roots.values():
            _prim_lines(lines, "", prim)
        return "\n".join(lines) + "\n"

    def save(self, path):
        Path(path).write_text(self.text(), encoding="utf-8")


def _quote(value):
    return json.dumps(value, ensure_ascii=False)


def _value(value):
    if isinstance(value, Asset):
        return "@" + value + "@"
    if isinstance(value, Target):
        return "<" + value + ">"
    if isinstance(value, str):
        return _quote(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, dict):
        return "{\n" + "\n".join(k + " = " + _value(v) for k, v in value.items()) + "\n}"
    if isinstance(value, (tuple, list)):
        if value and isinstance(value[0], (int, float, tuple)) and not isinstance(value[0], bool):
            return repr(value)
        opening, closing = ("(", ")") if isinstance(value, tuple) else ("[", "]")
        return opening + ", ".join(map(_value, value)) + closing
    return str(value)


def _header(lines, indent, head, metadata):
    if metadata:
        lines.append(indent + (head + " " if head else "") + "(")
        for key, val in metadata.items():
            body = key + " = " + (val.text if isinstance(val, _ArcText) else _value(val))
            lines.extend(indent + "    " + row for row in body.splitlines())
        lines.append(indent + ")")
    elif head:
        lines.append(indent + head)


@dataclass
class _ArcText:
    text: str


def _prim_metadata(prim):
    metadata = dict(prim.metadata)
    for key, arcs in (("references", prim.refs), ("payload", prim.payloads)):
        if key in prim.arc_ops or arcs:
            mode = prim.arc_ops.get(key, "")
            values = [("@" + f + "@" if f else "") + ("<" + t + ">" if t else "") for f, t in arcs]
            metadata[(mode + " " + key).strip()] = _ArcText(values[0] if len(values) == 1 else "[" + ", ".join(values) + "]")
    if prim.selections:
        metadata["variants"] = {"string " + k: v for k, v in prim.selections.items()}
    return metadata


def _prim_lines(lines, indent, prim):
    head = " ".join(filter(None, [prim.specifier, prim.type_name, _quote(prim.name)]))
    _header(lines, indent, head, _prim_metadata(prim))
    _body_lines(lines, indent, prim)


def _body_lines(lines, indent, prim):
    lines.append(indent + "{")
    inner = indent + "    "
    for name, attr in prim.attrs.items():
        head = " ".join(filter(None, [attr.qualifier, attr.type_name, name]))
        if attr.value is not None:
            value = attr.value
            if attr.type_name == "rel" or name.endswith(".connect"):
                value = [Target(p) for p in value] if isinstance(value, list) else Target(value)
            head += " = " + _value(value)
        _header(lines, inner, head, attr.metadata)
    for child in prim.children.values():
        _prim_lines(lines, inner, child)
    for name, choices in prim.variants.items():
        lines.append(inner + "variantSet " + _quote(name) + " = {")
        for choice, branch in choices.items():
            _header(lines, inner + "    ", _quote(choice), _prim_metadata(branch))
            _body_lines(lines, inner + "    ", branch)
        lines.append(inner + "}")
    lines.append(indent + "}")


_TOKEN = re.compile(r'''(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|@[^@\n]*@|<[^>\n]*>|[\w:./+\-]+|[(){}\[\],;=])''')
_SPACE = re.compile(r"(?:\s+|\#[^\n]*|//[^\n]*)*")
_NUMBER_ARRAY = re.compile(r"\[[\d\s.eE,()+\-]+\]")
_BRACKETS = str.maketrans("()", "[]")


class Reader:
    def __init__(self, text, filename):
        self.text = text
        self.filename = filename
        if not re.match(r"#usda 1\.0[ \t]*(?:\r?\n|$)", text):
            self.fail("expected an ASCII #usda 1.0 header", 0)
        self.pos = 0
        self.advance()

    def fail(self, message, pos=None):
        offset = self.pos if pos is None else pos
        line = self.text.count("\n", 0, offset) + 1
        raise SceneError("SEM005", f"{self.filename}:{line}: {message}")

    def advance(self):
        self.pos = _SPACE.match(self.text, self.pos).end()
        self.start = self.pos
        match = _TOKEN.match(self.text, self.pos)
        if match:
            self.token = match[0]
            self.pos = match.end()
        elif self.pos == len(self.text):
            self.token = ""
        else:
            self.fail(f"unrecognized USDA character {self.text[self.pos]!r}")

    def take(self):
        token = self.token
        if not token:
            self.fail("unexpected end of file")
        self.advance()
        return token

    def accept(self, token):
        if self.token != token:
            return False
        self.take()
        return True

    def expect(self, token):
        if not self.accept(token):
            self.fail(f"expected {token!r}, found {self.token!r}", self.start)

    def name(self):
        if not self.token.startswith(('"', "'")):
            self.fail("expected a quoted name", self.start)
        return ast.literal_eval(self.take())

    def sequence(self, close, item):
        values = []
        while not self.accept(close):
            values.append(item())
            if self.token != close:
                self.expect(",")
        return values

    def value(self):
        token = self.token
        if token == "[":
            # Use the C-backed JSON decoder to read long arrays of mesh coordinates in one pass.
            match = _NUMBER_ARRAY.match(self.text, self.start)
            if match:
                try:
                    values = json.loads(match[0].translate(_BRACKETS))
                except ValueError:
                    pass
                else:
                    self.pos = match.end()
                    self.advance()
                    return [tuple(v) if isinstance(v, list) else v for v in values]
            self.take()
            return self.sequence("]", self.value)
        if self.accept("("):
            return tuple(self.sequence(")", self.value))
        if self.accept("{"):
            return self.mapping("}")
        if token.startswith(('"', "'")):
            return self.name()
        self.take()
        if token.startswith("<"):
            return Target(token[1:-1])
        if token.startswith("@"):
            return Asset(token[1:-1])
        if token in ("true", "false"):
            return token == "true"
        try:
            return float(token) if any(c in token for c in ".eE") else int(token)
        except ValueError:
            self.fail(f"unsupported USDA value {token!r}", self.start)

    def arc(self):
        filename = self.take()[1:-1] if self.token.startswith("@") else ""
        target = self.take()[1:-1] if self.token.startswith("<") else ""
        if not (filename or target):
            self.fail("expected an asset path or prim path")
        return filename, target

    def mapping(self, close, prim=None):
        data = {}
        while not self.accept(close):
            words = [self.take()]
            if self.accept("["):
                self.expect("]")
                words[0] += "[]"
            while self.token != "=":
                if not re.fullmatch(r"[\w:]+", self.token):
                    self.fail(f"expected '=' after metadata {words!r}", self.start)
                words.append(self.take())
            self.expect("=")
            key = " ".join(words)
            if prim is not None and words[-1] in ("references", "payload"):
                arc_key = words[-1]
                if arc_key in prim.arc_ops or words[:-1] not in ([], ["prepend"], ["append"]):
                    self.fail(f"unsupported reference list operation {key}")
                arcs = self.sequence("]", self.arc) if self.accept("[") else [self.arc()]
                prim.arc_ops[arc_key] = " ".join(words[:-1])
                (prim.refs if arc_key == "references" else prim.payloads).extend(arcs)
            elif key == "variants" and prim is not None:
                selections = self.value()
                if not isinstance(selections, dict):
                    self.fail("variants requires a dictionary of string selections")
                for field_name, selection in selections.items():
                    if not field_name.startswith("string ") or type(selection) is not str:
                        self.fail("variant selections require string names and values")
                    prim.selections[field_name[7:]] = selection
            else:
                data[key] = self.value()
            self.accept(";")
        return data

    def prim(self, parent=None):
        spec = self.take()
        if spec not in ("def", "over"):
            self.fail(f"unsupported prim declaration {spec!r}")
        typ = "" if self.token.startswith(('"', "'")) else self.take()
        name = self.name()
        if parent is not None and name in parent.children:
            self.fail(f"duplicate prim {parent.path}/{name}")
        prim = parent.add(name, typ, spec) if parent else Prim(name, typ, spec)
        if self.accept("("):
            prim.metadata = self.mapping(")", prim)
        self.body(prim)
        return prim

    def body(self, prim):
        self.expect("{")
        while not self.accept("}"):
            if self.token in ("def", "over"):
                self.prim(prim)
            elif self.accept("variantSet"):
                name = self.name()
                self.expect("=")
                self.expect("{")
                choices = prim.variants.setdefault(name, {})
                while not self.accept("}"):
                    choice = self.name()
                    branch = Prim(prim.name, specifier="over")
                    branch.path = prim.path
                    if self.accept("("):
                        branch.metadata = self.mapping(")", branch)
                    self.body(branch)
                    choices[choice] = branch
            else:
                self.attribute(prim)
            self.accept(";")

    def attribute(self, prim):
        qualifiers = []
        while self.token in ("uniform", "custom", "varying"):
            qualifiers.append(self.take())
        typ = self.take()
        if self.accept("["):
            self.expect("]")
            typ += "[]"
        key = self.take()
        if not re.fullmatch(r"[\w:]+(?:\.connect)?", key):
            self.fail(f"unsupported USDA property {key!r}")
        val = self.value() if self.accept("=") else None
        prop = Attr(typ, val, " ".join(qualifiers))
        if self.accept("("):
            prop.metadata = self.mapping(")")
        if key in prim.attrs:
            self.fail(f"duplicate property {prim.path}.{key}")
        prim.attrs[key] = prop

    def layer(self):
        result = Layer()
        if self.accept("("):
            result.metadata = self.mapping(")")
            result.default_prim = result.metadata.pop("defaultPrim", "")
            sublayers = result.metadata.pop("subLayers", [])
            if not isinstance(sublayers, list) or any(not isinstance(v, Asset) for v in sublayers):
                self.fail("subLayers requires an array of asset paths")
            result.sublayers = list(map(str, sublayers))
        while self.token:
            prim = self.prim()
            if prim.name in result.roots:
                self.fail(f"duplicate root prim {prim.name}")
            result.roots[prim.name] = prim
        return result


def read_layer(path):
    path = Path(path)
    try:
        return Reader(path.read_text(encoding="utf-8-sig"), path).layer()
    except SceneError:
        raise
    except (OSError, UnicodeError, SyntaxError, ValueError) as exc:
        raise SceneError("SEM005", f"{path}: could not read USDA ({exc})") from exc


def set_attr(prim, name, type_name, value, custom=False):
    old = prim.attrs.get(name)
    if old and old.type_name != type_name:
        raise SceneError("SEM001", f"{prim.path}.{name}: conflicting property types ({old.type_name}, {type_name})", prim.path, name)
    prim.attrs[name] = Attr(type_name, value, "custom" if custom else "")
