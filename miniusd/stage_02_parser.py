"""Parse tokens into a MiniUSD syntax tree using one token of lookahead."""

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple, Union

from .stage_01_lexer import TYPE_TOKENS, Token, TokenType


@dataclass
class ASTNode:
    line: int = field(default=0, repr=False)
    column: int = field(default=0, repr=False)


@dataclass
class HeaderNode(ASTNode):
    version: Union[int, float] = 1.0


@dataclass
class AssetRefNode(ASTNode):
    asset_path: str = ""
    prim_path: Optional[str] = None

    def __str__(self) -> str:
        return f"@{self.asset_path}@" + (
            f"<{self.prim_path}>" if self.prim_path else ""
        )


@dataclass
class MetadataNode(ASTNode):
    subLayers: List[AssetRefNode] = field(default_factory=list)
    references: List[AssetRefNode] = field(default_factory=list)
    variants: Dict[str, str] = field(default_factory=dict)


@dataclass
class VectorNode(ASTNode):
    values: Tuple[Union[int, float], ...] = ()


@dataclass
class StringArrayNode(ASTNode):
    values: List[str] = field(default_factory=list)


ValueType = Union[str, bool, int, float, VectorNode, StringArrayNode]


@dataclass
class PropertyNode(ASTNode):
    is_custom: bool = False
    data_type: str = ""
    name: str = ""
    value: ValueType = None
    value_line: int = 0
    value_column: int = 0


@dataclass
class PrimNode(ASTNode):
    specifier: str = "def"
    type_name: Optional[str] = None
    name: str = ""
    metadata: MetadataNode = field(default_factory=MetadataNode)
    properties: List[PropertyNode] = field(default_factory=list)
    children: List["PrimNode"] = field(default_factory=list)


@dataclass
class ProgramNode(ASTNode):
    header: HeaderNode = field(default_factory=HeaderNode)
    prims: List[PrimNode] = field(default_factory=list)


class HanokSyntaxError(Exception):
    def __init__(self, message: str, token: Token):
        super().__init__(
            f"[SyntaxError] Line {token.line}, Col {token.column}: {message} "
            f"(current token: {token.type.name} = {token.value!r})"
        )
        self.message = message
        self.token = token


class Parser:
    """Choose a grammar rule from the current token and build source-located nodes."""

    FIRST_PRIM: Set[TokenType] = {TokenType.DEF, TokenType.OVER}
    FIRST_META_ENTRY: Set[TokenType] = {
        TokenType.SUBLAYERS,
        TokenType.REFERENCES,
        TokenType.VARIANTS,
    }
    FIRST_PROP: Set[TokenType] = {TokenType.CUSTOM} | TYPE_TOKENS

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def match(self, expected_type: TokenType) -> Token:
        token = self.current
        if token.type != expected_type:
            raise HanokSyntaxError(f"expected token {expected_type.name}", token)
        self.pos += 1
        return token

    def match_any(self, expected_types: Set[TokenType], label: str) -> Token:
        token = self.current
        if token.type not in expected_types:
            expected_names = ", ".join(sorted(token_type.name for token_type in expected_types))
            raise HanokSyntaxError(
                f"expected one of the following for {label}: {expected_names}", token
            )
        self.pos += 1
        return token

    def parse(self) -> ProgramNode:
        start = self.current
        header = self.parse_header()

        if self.current.type not in self.FIRST_PRIM:
            raise HanokSyntaxError(
                "expected at least one top-level prim declaration (def or over)",
                self.current,
            )

        prims: List[PrimNode] = []
        while self.current.type in self.FIRST_PRIM:
            prims.append(self.parse_prim_decl())

        self.match(TokenType.EOF)
        return ProgramNode(
            header=header, prims=prims, line=start.line, column=start.column
        )

    def parse_header(self) -> HeaderNode:
        header_token = self.match(TokenType.HEADER)
        version_token = self.match(TokenType.NUMBER)
        return HeaderNode(version=version_token.value, line=header_token.line, column=header_token.column)

    def parse_prim_decl(self) -> PrimNode:
        specifier_token = self.current
        if specifier_token.type not in self.FIRST_PRIM:
            raise HanokSyntaxError(
                "prim declaration must start with 'def' or 'over'", specifier_token
            )
        self.match(specifier_token.type)
        type_name = None
        if specifier_token.type == TokenType.DEF or self.current.type == TokenType.IDENT:
            type_name = self.match(TokenType.IDENT).value
        return self.finish_prim_decl(specifier_token, type_name)

    def finish_prim_decl(self, specifier_token: Token, type_name: Optional[str]) -> PrimNode:
        name_token = self.match(TokenType.STRING_LIT)
        metadata = (
            self.parse_metadata_block()
            if self.current.type == TokenType.LPAREN
            else MetadataNode(line=self.current.line, column=self.current.column)
        )
        properties, children = self.parse_prim_body()

        return PrimNode(
            specifier=specifier_token.text,
            type_name=type_name,
            name=name_token.value,
            metadata=metadata,
            properties=properties,
            children=children,
            line=specifier_token.line,
            column=specifier_token.column,
        )

    def parse_metadata_block(self) -> MetadataNode:
        opening_token = self.match(TokenType.LPAREN)
        metadata = MetadataNode(line=opening_token.line, column=opening_token.column)

        while self.current.type in self.FIRST_META_ENTRY:
            self.parse_meta_entry(metadata)

        self.match(TokenType.RPAREN)
        return metadata

    def parse_meta_entry(self, metadata: MetadataNode) -> None:
        token = self.current
        if token.type == TokenType.SUBLAYERS:
            self.match(TokenType.SUBLAYERS)
            self.match(TokenType.ASSIGN)
            metadata.subLayers.extend(self.parse_asset_list())
        elif token.type == TokenType.REFERENCES:
            self.match(TokenType.REFERENCES)
            self.match(TokenType.ASSIGN)
            metadata.references.append(self.parse_asset_ref())
        elif token.type == TokenType.VARIANTS:
            self.match(TokenType.VARIANTS)
            self.match(TokenType.ASSIGN)
            self.match(TokenType.LBRACE)
            while self.current.type == TokenType.TYPE_STRING:
                variant_name, selection = self.parse_variant_entry()
                metadata.variants[variant_name] = selection
            self.match(TokenType.RBRACE)
        else:
            raise HanokSyntaxError(
                "expected a metadata entry (subLayers, references, or variants)",
                token,
            )

    def parse_asset_list(self) -> List[AssetRefNode]:
        self.match(TokenType.LBRACKET)
        assets = [self.parse_asset_ref()]
        while self.current.type == TokenType.COMMA:
            self.match(TokenType.COMMA)
            assets.append(self.parse_asset_ref())
        self.match(TokenType.RBRACKET)
        return assets

    def parse_asset_ref(self) -> AssetRefNode:
        asset_token = self.match(TokenType.ASSET_PATH)
        prim_path = None
        if self.current.type == TokenType.PRIM_PATH:
            prim_path = self.match(TokenType.PRIM_PATH).value
        return AssetRefNode(
            asset_path=asset_token.value,
            prim_path=prim_path,
            line=asset_token.line,
            column=asset_token.column,
        )

    def parse_variant_entry(self) -> Tuple[str, str]:
        self.match(TokenType.TYPE_STRING)
        name_token = self.match(TokenType.IDENT)
        self.match(TokenType.ASSIGN)
        value_token = self.match(TokenType.STRING_LIT)
        return name_token.value, value_token.value

    def parse_prim_body(self) -> Tuple[List[PropertyNode], List[PrimNode]]:
        self.match(TokenType.LBRACE)
        properties: List[PropertyNode] = []
        children: List[PrimNode] = []

        while self.current.type != TokenType.RBRACE:
            # One lookahead token selects a nested prim or a property in the current body.
            if self.current.type in self.FIRST_PRIM:
                children.append(self.parse_prim_decl())
            elif self.current.type in self.FIRST_PROP:
                properties.append(self.parse_property_decl())
            elif self.current.type == TokenType.EOF:
                raise HanokSyntaxError(
                    "missing closing brace '}' at end of input", self.current
                )
            else:
                raise HanokSyntaxError(
                    "expected a prim declaration (def or over) or a property declaration", self.current
                )

        self.match(TokenType.RBRACE)
        return properties, children

    def parse_property_decl(self) -> PropertyNode:
        start = self.current
        is_custom = False
        if self.current.type == TokenType.CUSTOM:
            self.match(TokenType.CUSTOM)
            is_custom = True

        type_token = self.match_any(TYPE_TOKENS, "type keyword")
        name_token = self.match(TokenType.IDENT)
        self.match(TokenType.ASSIGN)
        value_start = self.current
        property_value = self.parse_value()
        declared_type = type_token.value
        if declared_type in ("string", "token"):
            valid = type(property_value) is str
        elif declared_type == "string[]":
            valid = isinstance(property_value, StringArrayNode)
        elif declared_type == "bool":
            valid = type(property_value) is bool
        elif declared_type == "float":
            valid = type(property_value) in (int, float)
        else:
            dimensions = 2 if declared_type == "float2" else 3
            valid = isinstance(property_value, VectorNode) and len(property_value.values) == dimensions
        if not valid:
            raise HanokSyntaxError(f"value does not match property type {declared_type}", value_start)

        return PropertyNode(
            is_custom=is_custom,
            data_type=type_token.value,
            name=name_token.value,
            value=property_value,
            value_line=value_start.line,
            value_column=value_start.column,
            line=start.line,
            column=start.column,
        )

    def parse_value(self) -> ValueType:
        token = self.current
        if token.type == TokenType.STRING_LIT:
            return self.match(TokenType.STRING_LIT).value
        elif token.type == TokenType.BOOL_LIT:
            return self.match(TokenType.BOOL_LIT).value
        elif token.type == TokenType.NUMBER:
            return self.match(TokenType.NUMBER).value
        elif token.type == TokenType.LPAREN:
            return self.parse_vector_val()
        elif token.type == TokenType.LBRACKET:
            return self.parse_string_array_val()
        else:
            raise HanokSyntaxError("expected a valid property value", token)

    def parse_vector_val(self) -> VectorNode:
        opening_token = self.match(TokenType.LPAREN)
        first_component = self.match(TokenType.NUMBER).value
        self.match(TokenType.COMMA)
        second_component = self.match(TokenType.NUMBER).value

        values = [first_component, second_component]
        if self.current.type == TokenType.COMMA:
            self.match(TokenType.COMMA)
            values.append(self.match(TokenType.NUMBER).value)

        self.match(TokenType.RPAREN)
        return VectorNode(values=tuple(values), line=opening_token.line, column=opening_token.column)

    def parse_string_array_val(self) -> StringArrayNode:
        opening_token = self.match(TokenType.LBRACKET)
        items: List[str] = []

        if self.current.type == TokenType.STRING_LIT:
            items.append(self.match(TokenType.STRING_LIT).value)
            while self.current.type == TokenType.COMMA:
                self.match(TokenType.COMMA)
                items.append(self.match(TokenType.STRING_LIT).value)

        self.match(TokenType.RBRACKET)
        return StringArrayNode(values=items, line=opening_token.line, column=opening_token.column)


def nodes(program):
    def visit(items, parent, depth):
        for node in items:
            path = parent + "/" + node.name
            yield path, node, depth
            yield from visit(node.children, path, depth + 1)
    yield from visit(program.prims, "", 0)


def tree_text(program):
    rows = [f"Program #usda {program.header.version}"]
    for _, node, depth in nodes(program):
        indent = "  " * (depth + 1)
        declaration = " ".join(filter(None, (node.specifier, node.type_name)))
        rows.append(f"{indent}{declaration} {json.dumps(node.name, ensure_ascii=False)}")
        rows.extend(f"{indent}  subLayer {arc}" for arc in node.metadata.subLayers)
        rows.extend(f"{indent}  reference {arc}" for arc in node.metadata.references)
        for name, choice in node.metadata.variants.items():
            rows.append(f"{indent}  variant {name} = {choice!r}")
        for prop in node.properties:
            value = getattr(prop.value, "values", prop.value)
            qualifier = "custom " if prop.is_custom else ""
            rows.append(f"{indent}  {qualifier}{prop.data_type} {prop.name} = {json.dumps(value, ensure_ascii=False)}")
    return "\n".join(rows)
