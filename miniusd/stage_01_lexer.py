"""Tokenize MiniUSD source with regular expressions and retain source locations."""

import json
import re
from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    HEADER = auto()  # #usda
    DEF = auto()  # def
    OVER = auto()  # over
    CUSTOM = auto()  # custom
    SUBLAYERS = auto()  # subLayers
    REFERENCES = auto()  # references
    VARIANTS = auto()  # variants
    TYPE_STRING_ARR = auto()  # string[]
    TYPE_STRING = auto()  # string
    TYPE_FLOAT = auto()  # float
    TYPE_FLOAT2 = auto()  # float2
    TYPE_FLOAT3 = auto()  # float3
    TYPE_COLOR3F = auto()  # color3f
    TYPE_BOOL = auto()  # bool
    TYPE_TOKEN = auto()  # token
    STRING_LIT = auto()  # "..."
    ASSET_PATH = auto()  # @...@
    PRIM_PATH = auto()  # <...>
    NUMBER = auto()  # -?\d+(?:\.\d+)?
    BOOL_LIT = auto()  # true | false
    IDENT = auto()
    LBRACE = auto()  # {
    RBRACE = auto()  # }
    LPAREN = auto()  # (
    RPAREN = auto()  # )
    LBRACKET = auto()  # [
    RBRACKET = auto()  # ]
    ASSIGN = auto()  # =
    COMMA = auto()  # ,
    EOF = auto()


TYPE_TOKENS = {
    TokenType.TYPE_STRING,
    TokenType.TYPE_STRING_ARR,
    TokenType.TYPE_FLOAT,
    TokenType.TYPE_FLOAT2,
    TokenType.TYPE_FLOAT3,
    TokenType.TYPE_COLOR3F,
    TokenType.TYPE_BOOL,
    TokenType.TYPE_TOKEN,
}


@dataclass(frozen=True)
class Token:
    type: TokenType
    value: object
    line: int
    column: int

    text: str


class HanokLexError(Exception):
    def __init__(self, message: str, line: int, column: int):
        super().__init__(f"[LexicalError] Line {line}, Col {column}: {message}")
        self.message = message
        self.line = line
        self.column = column


class CorruptTextError(HanokLexError):
    """A replacement or NUL character was found in the source text."""


class Lexer:
    """Scan source text into the tokens consumed by the parser."""

    KEYWORDS = {
        "def": TokenType.DEF,
        "over": TokenType.OVER,
        "custom": TokenType.CUSTOM,
        "subLayers": TokenType.SUBLAYERS,
        "references": TokenType.REFERENCES,
        "variants": TokenType.VARIANTS,
        "string": TokenType.TYPE_STRING,
        "float": TokenType.TYPE_FLOAT,
        "float2": TokenType.TYPE_FLOAT2,
        "float3": TokenType.TYPE_FLOAT3,
        "color3f": TokenType.TYPE_COLOR3F,
        "bool": TokenType.TYPE_BOOL,
        "token": TokenType.TYPE_TOKEN,
    }

    TOKEN_SPECIFICATION: list[tuple[str, str]] = [
        ("COMMENT", r"//[^\n]*"),
        ("NEWLINE", r"\r\n|\n"),
        ("WHITESPACE", r"[ \t\r]+"),
        ("HEADER", r"\A#usda(?= 1\.0[ \t]*(?:\r?\n|\Z))"),
        ("TYPE_STRING_ARR", r"string\[\](?![A-Za-z0-9_:])"),
        ("STRING_LIT", r'"[^"\r\n]*"'),
        ("ASSET_PATH", r"@[^@\r\n]+@"),
        ("PRIM_PATH", r"</[A-Za-z_][A-Za-z0-9_]*(?:/[A-Za-z_][A-Za-z0-9_]*)*>"),
        ("NUMBER", r"-?(?:\d+\.\d+|\d+)"),
        ("IDENT", r"[A-Za-z_][A-Za-z0-9_]*(?::[A-Za-z_][A-Za-z0-9_]*)*"),
        ("LBRACE", r"\{"),
        ("RBRACE", r"\}"),
        ("LPAREN", r"\("),
        ("RPAREN", r"\)"),
        ("LBRACKET", r"\["),
        ("RBRACKET", r"\]"),
        ("ASSIGN", r"="),
        ("COMMA", r","),
        ("MISMATCH", r"."),
    ]

    # A named group identifies the first matching rule; specific patterns precede general ones.
    MASTER_REGEX = re.compile(
        "|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPECIFICATION)
    )
    CORRUPT_CHARACTER = re.compile("[\ufffd\x00]")

    def __init__(self, source: str):
        self.source = source

    def tokenize(self) -> list[Token]:
        tokens: list[Token] = []
        line = 1
        line_start = 0

        for match in self.MASTER_REGEX.finditer(self.source):
            kind = match.lastgroup
            lexeme = match.group()
            column = match.start() - line_start + 1

            corrupt = self.CORRUPT_CHARACTER.search(lexeme)
            if corrupt:
                raise CorruptTextError(f"unexpected character {ascii(corrupt.group())}", line, column + corrupt.start())
            if kind == "NEWLINE":
                line += 1
                line_start = match.end()
                continue
            if kind in ("WHITESPACE", "COMMENT"):
                continue
            if kind == "MISMATCH":
                raise HanokLexError(f"unexpected character {lexeme!r}", line, column)

            # Keep the spelling for diagnostics even when the parser needs a converted value.
            token_type = TokenType[kind]
            value = lexeme
            if kind in ("STRING_LIT", "ASSET_PATH", "PRIM_PATH"):
                value = lexeme[1:-1]
            elif kind == "NUMBER":
                try:
                    value = float(lexeme) if "." in lexeme else int(lexeme)
                    if abs(value) > 3.4028234663852886e38:
                        raise ValueError
                except (ValueError, OverflowError):
                    raise HanokLexError("number is outside the floating-point range", line, column) from None
            elif kind == "IDENT":
                if lexeme in ("true", "false"):
                    token_type = TokenType.BOOL_LIT
                    value = lexeme == "true"
                else:
                    token_type = self.KEYWORDS.get(lexeme, TokenType.IDENT)

            tokens.append(Token(token_type, value, line, column, lexeme))
        eof_col = len(self.source) - line_start + 1
        tokens.append(Token(TokenType.EOF, None, line, eof_col, ""))
        return tokens


def token_text(tokens):
    """Format the lex phase as token kind, original spelling, line and column."""
    rows = (
        f"{token.type.name}\t{json.dumps(token.text, ensure_ascii=False)}\t{token.line}\t{token.column}"
        for token in tokens
    )
    return "\n".join(rows)
