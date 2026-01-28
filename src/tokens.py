"""
Token Definitions for Ruby Lexer

This module defines all token types used by the lexer and parser.

=============================================================================
HOW TO ADD A NEW TOKEN TYPE
=============================================================================

1. Add the token name to the TokenType enum below
2. If it's a keyword, add it to the KEYWORDS dict in lexer.py
3. If it's an operator/punctuation, add the pattern to OPERATORS in lexer.py
4. If it's a special literal (like a new string type), add a lexer method

Example - Adding a new keyword 'unless':
    1. Add to TokenType:  UNLESS = auto()
    2. Add to KEYWORDS:   'unless': TokenType.UNLESS

Example - Adding a new operator '<=>':
    1. Add to TokenType:  SPACESHIP = auto()
    2. Add to OPERATORS:  '<=>': TokenType.SPACESHIP
=============================================================================
"""

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional


class TokenType(Enum):
    """
    All possible token types in COSMOS Ruby.

    Organized by category for readability. When adding new tokens,
    place them in the appropriate category.
    """

    # ===================
    # Literals
    # ===================
    INTEGER = auto()          # 42, 0xFF, 0b1010, 1_000_000
    FLOAT = auto()            # 3.14, 1.0e-5
    STRING = auto()           # "hello", 'world'
    STRING_START = auto()     # Opening " for interpolated string
    STRING_CONTENT = auto()   # Text between interpolations
    STRING_END = auto()       # Closing " for interpolated string
    INTERP_START = auto()     # #{ in string interpolation
    INTERP_END = auto()       # } closing interpolation
    SYMBOL = auto()           # :foo, :"foo bar"
    REGEXP = auto()           # /pattern/flags
    HEREDOC_START = auto()    # <<~HEREDOC or <<-HEREDOC
    HEREDOC_CONTENT = auto()  # Content of heredoc
    HEREDOC_END = auto()      # End marker of heredoc

    # ===================
    # Identifiers & Names
    # ===================
    IDENTIFIER = auto()       # foo, bar_baz, FooBar
    CONSTANT = auto()         # FOO, FooBar (starts with uppercase)
    IVAR = auto()             # @instance_variable
    CVAR = auto()             # @@class_variable
    GLOBAL = auto()           # $global_variable

    # ===================
    # Keywords
    # ===================
    # Definitions
    DEF = auto()
    END = auto()
    CLASS = auto()
    MODULE = auto()

    # Control Flow
    IF = auto()
    ELSIF = auto()
    ELSE = auto()
    UNLESS = auto()
    CASE = auto()
    WHEN = auto()
    THEN = auto()

    # Loops
    WHILE = auto()
    UNTIL = auto()
    FOR = auto()
    IN = auto()
    DO = auto()
    BREAK = auto()
    NEXT = auto()
    REDO = auto()
    RETRY = auto()

    # Exception Handling
    BEGIN = auto()
    RESCUE = auto()
    ENSURE = auto()
    RAISE = auto()

    # Boolean & Nil
    TRUE = auto()
    FALSE = auto()
    NIL = auto()

    # Logical
    AND = auto()              # and (keyword form)
    OR = auto()               # or (keyword form)
    NOT = auto()              # not (keyword form)

    # Other Keywords
    RETURN = auto()
    YIELD = auto()
    SELF = auto()
    SUPER = auto()
    REQUIRE = auto()
    REQUIRE_RELATIVE = auto()
    ATTR_READER = auto()
    ATTR_WRITER = auto()
    ATTR_ACCESSOR = auto()
    ALIAS = auto()
    DEFINED = auto()          # defined?
    PRIVATE = auto()
    PROTECTED = auto()
    PUBLIC = auto()
    LAMBDA = auto()
    PROC = auto()

    # ===================
    # Operators
    # ===================
    # Arithmetic
    PLUS = auto()             # +
    MINUS = auto()            # -
    STAR = auto()             # *
    SLASH = auto()            # /
    PERCENT = auto()          # %
    POWER = auto()            # **

    # Comparison
    EQ = auto()               # ==
    NEQ = auto()              # !=
    LT = auto()               # <
    GT = auto()               # >
    LTE = auto()              # <=
    GTE = auto()              # >=
    SPACESHIP = auto()        # <=>
    CASE_EQ = auto()          # ===
    MATCH = auto()            # =~
    NOT_MATCH = auto()        # !~

    # Logical Operators
    AMPAMP = auto()           # &&
    PIPEPIPE = auto()         # ||
    BANG = auto()             # !

    # Bitwise
    AMP = auto()              # &
    PIPE = auto()             # |
    CARET = auto()            # ^
    TILDE = auto()            # ~
    LSHIFT = auto()           # <<
    RSHIFT = auto()           # >>

    # Assignment
    EQUALS = auto()           # =
    PLUS_EQ = auto()          # +=
    MINUS_EQ = auto()         # -=
    STAR_EQ = auto()          # *=
    SLASH_EQ = auto()         # /=
    PERCENT_EQ = auto()       # %=
    POWER_EQ = auto()         # **=
    AMP_EQ = auto()           # &=
    PIPE_EQ = auto()          # |=
    CARET_EQ = auto()         # ^=
    LSHIFT_EQ = auto()        # <<=
    RSHIFT_EQ = auto()        # >>=
    AMPAMP_EQ = auto()        # &&=
    PIPEPIPE_EQ = auto()      # ||=

    # ===================
    # Punctuation
    # ===================
    LPAREN = auto()           # (
    RPAREN = auto()           # )
    LBRACKET = auto()         # [
    RBRACKET = auto()         # ]
    LBRACE = auto()           # {
    RBRACE = auto()           # }

    COMMA = auto()            # ,
    DOT = auto()              # .
    DOUBLE_COLON = auto()     # ::
    COLON = auto()            # :
    SEMICOLON = auto()        # ;
    QUESTION = auto()         # ?
    AT = auto()               # @ (standalone)
    DOLLAR = auto()           # $ (standalone)
    BACKSLASH = auto()        # \

    ARROW = auto()            # ->
    HASH_ROCKET = auto()      # =>
    RANGE_INCL = auto()       # ..
    RANGE_EXCL = auto()       # ...
    SAFE_NAV = auto()         # &.

    # ===================
    # Special
    # ===================
    NEWLINE = auto()          # Significant newline
    COMMENT = auto()          # # comment
    EOF = auto()              # End of file

    # ===================
    # Error Recovery
    # ===================
    UNKNOWN = auto()          # Unrecognized token (for error recovery)


@dataclass
class Token:
    """
    A single token from the Ruby source.

    Attributes:
        type: The TokenType enum value
        value: The actual text or parsed value of the token
        line: Line number (1-indexed)
        column: Column number (1-indexed)
        raw: The exact source text that produced this token

    The 'value' field contains:
        - For INTEGER: the int value (e.g., 42)
        - For FLOAT: the float value (e.g., 3.14)
        - For STRING: the string content (without quotes)
        - For IDENTIFIER/CONSTANT: the name as a string
        - For keywords/operators: None (the type is sufficient)
    """
    type: TokenType
    value: Any
    line: int
    column: int
    raw: Optional[str] = None

    def __repr__(self) -> str:
        if self.value is not None:
            return f"Token({self.type.name}, {self.value!r}, {self.line}:{self.column})"
        return f"Token({self.type.name}, {self.line}:{self.column})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Token):
            return self.type == other.type and self.value == other.value
        return False


# =============================================================================
# Helper Functions
# =============================================================================

def is_keyword_token(token: Token) -> bool:
    """Check if a token is any keyword type."""
    keyword_types = {
        TokenType.DEF, TokenType.END, TokenType.CLASS, TokenType.MODULE,
        TokenType.IF, TokenType.ELSIF, TokenType.ELSE, TokenType.UNLESS,
        TokenType.CASE, TokenType.WHEN, TokenType.THEN,
        TokenType.WHILE, TokenType.UNTIL, TokenType.FOR, TokenType.IN,
        TokenType.DO, TokenType.BREAK, TokenType.NEXT, TokenType.REDO,
        TokenType.RETRY, TokenType.BEGIN, TokenType.RESCUE, TokenType.ENSURE,
        TokenType.RAISE, TokenType.TRUE, TokenType.FALSE, TokenType.NIL,
        TokenType.AND, TokenType.OR, TokenType.NOT, TokenType.RETURN,
        TokenType.YIELD, TokenType.SELF, TokenType.SUPER,
        TokenType.REQUIRE, TokenType.REQUIRE_RELATIVE,
        TokenType.ATTR_READER, TokenType.ATTR_WRITER, TokenType.ATTR_ACCESSOR,
        TokenType.ALIAS, TokenType.DEFINED, TokenType.PRIVATE,
        TokenType.PROTECTED, TokenType.PUBLIC, TokenType.LAMBDA, TokenType.PROC,
    }
    return token.type in keyword_types


def is_operator_token(token: Token) -> bool:
    """Check if a token is any operator type."""
    operator_types = {
        TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
        TokenType.PERCENT, TokenType.POWER, TokenType.EQ, TokenType.NEQ,
        TokenType.LT, TokenType.GT, TokenType.LTE, TokenType.GTE,
        TokenType.SPACESHIP, TokenType.CASE_EQ, TokenType.MATCH,
        TokenType.NOT_MATCH, TokenType.AMPAMP, TokenType.PIPEPIPE,
        TokenType.BANG, TokenType.AMP, TokenType.PIPE, TokenType.CARET,
        TokenType.TILDE, TokenType.LSHIFT, TokenType.RSHIFT,
    }
    return token.type in operator_types


def is_assignment_token(token: Token) -> bool:
    """Check if a token is any assignment operator."""
    assignment_types = {
        TokenType.EQUALS, TokenType.PLUS_EQ, TokenType.MINUS_EQ,
        TokenType.STAR_EQ, TokenType.SLASH_EQ, TokenType.PERCENT_EQ,
        TokenType.POWER_EQ, TokenType.AMP_EQ, TokenType.PIPE_EQ,
        TokenType.CARET_EQ, TokenType.LSHIFT_EQ, TokenType.RSHIFT_EQ,
        TokenType.AMPAMP_EQ, TokenType.PIPEPIPE_EQ,
    }
    return token.type in assignment_types
