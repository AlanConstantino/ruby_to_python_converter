"""
Ruby Lexer (Tokenizer) for COSMOS

This module converts Ruby source code into a stream of tokens.

=============================================================================
HOW THE LEXER WORKS
=============================================================================

The lexer reads the source code character by character and groups them into
tokens. It uses a combination of:

1. Simple character matching (for single-char operators like +, -)
2. Lookahead matching (for multi-char operators like ==, &&)
3. Regex patterns (for complex tokens like numbers, strings, identifiers)
4. State tracking (for string interpolation, heredocs)

The main entry point is the `tokenize()` method which returns a list of tokens.

=============================================================================
HOW TO ADD NEW TOKEN SUPPORT
=============================================================================

## Adding a New Keyword

1. Add the token type to tokens.py (e.g., TokenType.MY_KEYWORD)
2. Add to KEYWORDS dict below:

   KEYWORDS = {
       ...
       'my_keyword': TokenType.MY_KEYWORD,
   }

That's it! The identifier scanner will automatically detect it.

## Adding a New Operator

1. Add the token type to tokens.py (e.g., TokenType.MY_OP)
2. Add to OPERATORS dict below, ordered by length (longest first):

   OPERATORS = [
       ...
       ('<=>', TokenType.SPACESHIP),  # 3 chars - comes before < and =
       ...
   ]

3. If it's longer than 3 characters, ensure it's checked before shorter ones.

## Adding a New Literal Type

For complex literals (like a new string syntax), add a new method:

1. Add token type(s) to tokens.py
2. Create a `_scan_my_literal()` method
3. Call it from the appropriate place in `_scan_token()`

Example - Adding backtick strings:

    def _scan_backtick_string(self) -> Token:
        start_col = self.column
        self._advance()  # consume opening `
        content = []
        while self.current_char != '`' and not self._is_at_end():
            content.append(self.current_char)
            self._advance()
        self._advance()  # consume closing `
        return Token(TokenType.BACKTICK_STRING, ''.join(content),
                     self.line, start_col)

=============================================================================
"""

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .tokens import Token, TokenType


# =============================================================================
# Keyword Mapping
# =============================================================================
# Add new Ruby keywords here. The lexer will automatically recognize them.

KEYWORDS = {
    # Definitions
    'def': TokenType.DEF,
    'end': TokenType.END,
    'class': TokenType.CLASS,
    'module': TokenType.MODULE,

    # Control Flow
    'if': TokenType.IF,
    'elsif': TokenType.ELSIF,
    'else': TokenType.ELSE,
    'unless': TokenType.UNLESS,
    'case': TokenType.CASE,
    'when': TokenType.WHEN,
    'then': TokenType.THEN,

    # Loops
    'while': TokenType.WHILE,
    'until': TokenType.UNTIL,
    'for': TokenType.FOR,
    'in': TokenType.IN,
    'do': TokenType.DO,
    'break': TokenType.BREAK,
    'next': TokenType.NEXT,
    'redo': TokenType.REDO,
    'retry': TokenType.RETRY,

    # Exception Handling
    'begin': TokenType.BEGIN,
    'rescue': TokenType.RESCUE,
    'ensure': TokenType.ENSURE,
    'raise': TokenType.RAISE,

    # Boolean & Nil
    'true': TokenType.TRUE,
    'false': TokenType.FALSE,
    'nil': TokenType.NIL,

    # Logical
    'and': TokenType.AND,
    'or': TokenType.OR,
    'not': TokenType.NOT,

    # Other Keywords
    'return': TokenType.RETURN,
    'yield': TokenType.YIELD,
    'self': TokenType.SELF,
    'super': TokenType.SUPER,
    'require': TokenType.REQUIRE,
    'require_relative': TokenType.REQUIRE_RELATIVE,
    'attr_reader': TokenType.ATTR_READER,
    'attr_writer': TokenType.ATTR_WRITER,
    'attr_accessor': TokenType.ATTR_ACCESSOR,
    'alias': TokenType.ALIAS,
    'defined?': TokenType.DEFINED,
    'private': TokenType.PRIVATE,
    'protected': TokenType.PROTECTED,
    'public': TokenType.PUBLIC,
    'lambda': TokenType.LAMBDA,
    'proc': TokenType.PROC,
}


# =============================================================================
# Operator Mapping
# =============================================================================
# Operators are checked in order, so longer operators must come first.
# For example, '<<=' must come before '<<' and '<'.

OPERATORS: List[Tuple[str, TokenType]] = [
    # 3+ character operators (must come first)
    ('...', TokenType.RANGE_EXCL),
    ('**=', TokenType.POWER_EQ),
    ('<<=', TokenType.LSHIFT_EQ),
    ('>>=', TokenType.RSHIFT_EQ),
    ('&&=', TokenType.AMPAMP_EQ),
    ('||=', TokenType.PIPEPIPE_EQ),
    ('<=>', TokenType.SPACESHIP),
    ('===', TokenType.CASE_EQ),

    # 2 character operators
    ('..', TokenType.RANGE_INCL),
    ('**', TokenType.POWER),
    ('==', TokenType.EQ),
    ('!=', TokenType.NEQ),
    ('<=', TokenType.LTE),
    ('>=', TokenType.GTE),
    ('=~', TokenType.MATCH),
    ('!~', TokenType.NOT_MATCH),
    ('&&', TokenType.AMPAMP),
    ('||', TokenType.PIPEPIPE),
    ('<<', TokenType.LSHIFT),
    ('>>', TokenType.RSHIFT),
    ('+=', TokenType.PLUS_EQ),
    ('-=', TokenType.MINUS_EQ),
    ('*=', TokenType.STAR_EQ),
    ('/=', TokenType.SLASH_EQ),
    ('%=', TokenType.PERCENT_EQ),
    ('&=', TokenType.AMP_EQ),
    ('|=', TokenType.PIPE_EQ),
    ('^=', TokenType.CARET_EQ),
    ('->', TokenType.ARROW),
    ('=>', TokenType.HASH_ROCKET),
    ('::', TokenType.DOUBLE_COLON),
    ('&.', TokenType.SAFE_NAV),

    # 1 character operators (must come last)
    ('+', TokenType.PLUS),
    ('-', TokenType.MINUS),
    ('*', TokenType.STAR),
    ('/', TokenType.SLASH),
    ('%', TokenType.PERCENT),
    ('=', TokenType.EQUALS),
    ('<', TokenType.LT),
    ('>', TokenType.GT),
    ('!', TokenType.BANG),
    ('&', TokenType.AMP),
    ('|', TokenType.PIPE),
    ('^', TokenType.CARET),
    ('~', TokenType.TILDE),
    ('(', TokenType.LPAREN),
    (')', TokenType.RPAREN),
    ('[', TokenType.LBRACKET),
    (']', TokenType.RBRACKET),
    ('{', TokenType.LBRACE),
    ('}', TokenType.RBRACE),
    (',', TokenType.COMMA),
    ('.', TokenType.DOT),
    (':', TokenType.COLON),
    (';', TokenType.SEMICOLON),
    ('?', TokenType.QUESTION),
    ('@', TokenType.AT),
    ('$', TokenType.DOLLAR),
    ('\\', TokenType.BACKSLASH),
]


# =============================================================================
# Regex Patterns (compiled for performance)
# =============================================================================

# Identifiers: start with lowercase or underscore, can contain letters/digits
IDENTIFIER_START = re.compile(r'[a-z_]', re.IGNORECASE)
IDENTIFIER_CHAR = re.compile(r'[a-zA-Z0-9_]')

# Numbers
INTEGER_PATTERN = re.compile(
    r'''
    0x[0-9a-fA-F][0-9a-fA-F_]*  |  # Hexadecimal
    0b[01][01_]*                 |  # Binary
    0o[0-7][0-7_]*               |  # Octal
    0[0-7]+                      |  # Old-style octal
    [0-9][0-9_]*                    # Decimal (with optional underscores)
    ''',
    re.VERBOSE
)

FLOAT_PATTERN = re.compile(
    r'''
    [0-9][0-9_]*\.[0-9][0-9_]*([eE][+-]?[0-9]+)?  |  # Standard float
    [0-9][0-9_]*[eE][+-]?[0-9]+                       # Scientific notation
    ''',
    re.VERBOSE
)


class LexerError(Exception):
    """Raised when the lexer encounters invalid input."""

    def __init__(self, message: str, line: int, column: int):
        self.message = message
        self.line = line
        self.column = column
        super().__init__(f"Line {line}, Column {column}: {message}")


class Lexer:
    """
    Converts Ruby source code into tokens.

    Usage:
        lexer = Lexer(source_code)
        tokens = lexer.tokenize()
        for token in tokens:
            print(token)

    The lexer handles:
    - All COSMOS Ruby keywords and operators
    - String literals (single, double, with interpolation)
    - Numeric literals (int, float, hex, binary, octal)
    - Symbols (:foo, :"foo bar")
    - Regular expressions
    - Comments
    - Instance/class/global variables
    - Heredocs (basic support)
    """

    def __init__(self, source: str):
        """
        Initialize the lexer with source code.

        Args:
            source: The Ruby source code to tokenize
        """
        self.source = source
        self.tokens: List[Token] = []

        # Position tracking
        self.pos = 0          # Current position in source
        self.line = 1         # Current line number (1-indexed)
        self.column = 1       # Current column number (1-indexed)
        self.line_start = 0   # Position where current line starts

        # State for string interpolation
        self.interpolation_depth = 0
        self.brace_stack: List[str] = []  # Track brace context

    @property
    def current_char(self) -> str:
        """Get the current character, or empty string if at end."""
        if self._is_at_end():
            return ''
        return self.source[self.pos]

    def _is_at_end(self) -> bool:
        """Check if we've reached the end of input."""
        return self.pos >= len(self.source)

    def _peek(self, offset: int = 1) -> str:
        """Look ahead by offset characters without consuming."""
        pos = self.pos + offset
        if pos >= len(self.source):
            return ''
        return self.source[pos]

    def _peek_string(self, length: int) -> str:
        """Look ahead and return the next `length` characters."""
        return self.source[self.pos:self.pos + length]

    def _advance(self) -> str:
        """Consume and return the current character."""
        char = self.current_char
        self.pos += 1
        if char == '\n':
            self.line += 1
            self.column = 1
            self.line_start = self.pos
        else:
            self.column += 1
        return char

    def _skip_whitespace(self) -> None:
        """Skip spaces and tabs (but not newlines - they can be significant)."""
        while self.current_char in ' \t':
            self._advance()

    def _skip_line_continuation(self) -> bool:
        """Skip backslash-newline line continuations. Returns True if skipped."""
        if self.current_char == '\\' and self._peek() == '\n':
            self._advance()  # consume \
            self._advance()  # consume newline
            return True
        return False

    # =========================================================================
    # Main Tokenization Entry Point
    # =========================================================================

    def tokenize(self) -> List[Token]:
        """
        Tokenize the entire source and return a list of tokens.

        Returns:
            List of Token objects, ending with EOF token.

        Raises:
            LexerError: If invalid input is encountered.
        """
        self.tokens = []

        while not self._is_at_end():
            # Skip line continuations
            if self._skip_line_continuation():
                continue

            # Skip horizontal whitespace
            self._skip_whitespace()

            if self._is_at_end():
                break

            # Get the next token
            token = self._scan_token()
            if token is not None:
                self.tokens.append(token)

        # Add EOF token
        self.tokens.append(Token(TokenType.EOF, None, self.line, self.column))
        return self.tokens

    # =========================================================================
    # Token Scanning
    # =========================================================================

    def _scan_token(self) -> Optional[Token]:
        """
        Scan and return the next token.

        This is the main dispatch method that determines what kind of token
        we're looking at and delegates to the appropriate scanner.
        """
        start_line = self.line
        start_col = self.column
        char = self.current_char

        # ---------------------------------------------------------------------
        # Newlines (can be significant in Ruby)
        # ---------------------------------------------------------------------
        if char == '\n':
            self._advance()
            return Token(TokenType.NEWLINE, None, start_line, start_col)

        # ---------------------------------------------------------------------
        # Comments
        # ---------------------------------------------------------------------
        if char == '#':
            return self._scan_comment()

        # ---------------------------------------------------------------------
        # Strings
        # ---------------------------------------------------------------------
        if char == '"':
            return self._scan_double_string()

        if char == "'":
            return self._scan_single_string()

        # ---------------------------------------------------------------------
        # Instance variables (@foo)
        # ---------------------------------------------------------------------
        if char == '@':
            return self._scan_instance_or_class_var()

        # ---------------------------------------------------------------------
        # Global variables ($foo)
        # ---------------------------------------------------------------------
        if char == '$':
            return self._scan_global_var()

        # ---------------------------------------------------------------------
        # Symbols (:foo) or symbol strings (:"foo")
        # ---------------------------------------------------------------------
        if char == ':' and self._peek() not in ':\n ':
            # Check if it's :: first
            if self._peek() == ':':
                pass  # Fall through to operators
            else:
                return self._scan_symbol()

        # ---------------------------------------------------------------------
        # Numbers
        # ---------------------------------------------------------------------
        if char.isdigit():
            return self._scan_number()

        # ---------------------------------------------------------------------
        # Constants (start with uppercase) - MUST CHECK BEFORE identifiers!
        # ---------------------------------------------------------------------
        if char.isupper():
            return self._scan_constant()

        # ---------------------------------------------------------------------
        # Identifiers and Keywords
        # ---------------------------------------------------------------------
        if IDENTIFIER_START.match(char):
            return self._scan_identifier()

        # ---------------------------------------------------------------------
        # Heredocs (<<MARKER or <<-MARKER or <<~MARKER)
        # ---------------------------------------------------------------------
        if char == '<' and self._peek() == '<':
            next_char = self._peek(2)
            if next_char in '-~' or next_char.isalpha() or next_char == "'":
                return self._scan_heredoc()

        # ---------------------------------------------------------------------
        # Regular expressions (when context allows)
        # Need to be careful: / could be division or regex start
        # For now, we'll handle this in the parser with context
        # ---------------------------------------------------------------------
        if char == '/' and self._could_be_regex():
            return self._scan_regexp()

        # ---------------------------------------------------------------------
        # Operators and Punctuation
        # ---------------------------------------------------------------------
        for op_str, op_type in OPERATORS:
            if self._peek_string(len(op_str)) == op_str:
                for _ in op_str:
                    self._advance()
                return Token(op_type, None, start_line, start_col, raw=op_str)

        # ---------------------------------------------------------------------
        # Unknown character - create UNKNOWN token for error recovery
        # ---------------------------------------------------------------------
        self._advance()
        return Token(TokenType.UNKNOWN, char, start_line, start_col, raw=char)

    # =========================================================================
    # Individual Token Scanners
    # =========================================================================

    def _scan_comment(self) -> Token:
        """Scan a # comment to end of line."""
        start_col = self.column
        start_line = self.line
        comment = []

        self._advance()  # consume #

        while self.current_char != '\n' and not self._is_at_end():
            comment.append(self.current_char)
            self._advance()

        return Token(TokenType.COMMENT, ''.join(comment).strip(),
                     start_line, start_col)

    def _scan_double_string(self) -> Token:
        """
        Scan a double-quoted string, handling interpolation.

        For strings without interpolation: returns a single STRING token
        For strings with interpolation: returns multiple tokens
            STRING_START, STRING_CONTENT, INTERP_START, ..., INTERP_END, ..., STRING_END
        """
        start_col = self.column
        start_line = self.line

        self._advance()  # consume opening "

        content = []
        has_interpolation = False

        while self.current_char != '"' and not self._is_at_end():
            if self.current_char == '\\':
                # Escape sequence
                content.append(self._scan_escape_sequence())
            elif self.current_char == '#' and self._peek() == '{':
                # Interpolation - for now, collect as-is
                # A full implementation would emit separate tokens
                has_interpolation = True
                content.append(self.current_char)
                self._advance()
            else:
                content.append(self.current_char)
                self._advance()

        if self._is_at_end():
            raise LexerError("Unterminated string literal", start_line, start_col)

        self._advance()  # consume closing "

        return Token(TokenType.STRING, ''.join(content), start_line, start_col)

    def _scan_single_string(self) -> Token:
        """Scan a single-quoted string (no interpolation)."""
        start_col = self.column
        start_line = self.line

        self._advance()  # consume opening '

        content = []

        while self.current_char != "'" and not self._is_at_end():
            if self.current_char == '\\':
                next_char = self._peek()
                if next_char in "\\'":
                    self._advance()  # consume backslash
                    content.append(self.current_char)
                    self._advance()
                else:
                    content.append(self.current_char)
                    self._advance()
            else:
                content.append(self.current_char)
                self._advance()

        if self._is_at_end():
            raise LexerError("Unterminated string literal", start_line, start_col)

        self._advance()  # consume closing '

        return Token(TokenType.STRING, ''.join(content), start_line, start_col)

    def _scan_escape_sequence(self) -> str:
        """Scan an escape sequence in a string and return the character."""
        self._advance()  # consume backslash

        if self._is_at_end():
            return '\\'

        char = self.current_char
        self._advance()

        escape_map = {
            'n': '\n',
            't': '\t',
            'r': '\r',
            '\\': '\\',
            '"': '"',
            "'": "'",
            '0': '\0',
            'a': '\a',
            'b': '\b',
            'f': '\f',
            'v': '\v',
            's': ' ',
        }

        if char in escape_map:
            return escape_map[char]

        # Hex escape: \xNN
        if char == 'x':
            hex_chars = self._peek_string(2)
            if len(hex_chars) == 2 and all(c in '0123456789abcdefABCDEF' for c in hex_chars):
                self._advance()
                self._advance()
                return chr(int(hex_chars, 16))

        # Octal escape: \NNN
        if char in '0123456789':
            octal = char
            while len(octal) < 3 and self.current_char in '01234567':
                octal += self.current_char
                self._advance()
            return chr(int(octal, 8))

        # Unknown escape - return literally
        return char

    def _scan_symbol(self) -> Token:
        """Scan a Ruby symbol (:foo or :"foo bar")."""
        start_col = self.column
        start_line = self.line

        self._advance()  # consume :

        # Symbol with quoted string: :"foo bar"
        if self.current_char == '"':
            self._advance()  # consume "
            content = []
            while self.current_char != '"' and not self._is_at_end():
                if self.current_char == '\\':
                    content.append(self._scan_escape_sequence())
                else:
                    content.append(self.current_char)
                    self._advance()
            if not self._is_at_end():
                self._advance()  # consume closing "
            return Token(TokenType.SYMBOL, ''.join(content), start_line, start_col)

        # Simple symbol: :foo_bar
        content = []
        while IDENTIFIER_CHAR.match(self.current_char) or self.current_char in '?!':
            content.append(self.current_char)
            self._advance()

        return Token(TokenType.SYMBOL, ''.join(content), start_line, start_col)

    def _scan_instance_or_class_var(self) -> Token:
        """Scan @instance_var or @@class_var."""
        start_col = self.column
        start_line = self.line

        self._advance()  # consume first @

        # Check for class variable (@@)
        if self.current_char == '@':
            self._advance()
            name = self._scan_identifier_chars()
            return Token(TokenType.CVAR, '@@' + name, start_line, start_col)

        # Instance variable
        name = self._scan_identifier_chars()
        return Token(TokenType.IVAR, '@' + name, start_line, start_col)

    def _scan_global_var(self) -> Token:
        """Scan $global_variable."""
        start_col = self.column
        start_line = self.line

        self._advance()  # consume $

        # Special globals like $1, $2, $!, $?, etc.
        if self.current_char.isdigit() or self.current_char in '!@&+`\'=~/\\,;.<>*$?:"-':
            char = self.current_char
            self._advance()
            return Token(TokenType.GLOBAL, '$' + char, start_line, start_col)

        name = self._scan_identifier_chars()
        return Token(TokenType.GLOBAL, '$' + name, start_line, start_col)

    def _scan_identifier_chars(self) -> str:
        """Scan identifier characters and return as string."""
        chars = []
        while IDENTIFIER_CHAR.match(self.current_char):
            chars.append(self.current_char)
            self._advance()
        return ''.join(chars)

    def _scan_identifier(self) -> Token:
        """Scan an identifier or keyword."""
        start_col = self.column
        start_line = self.line

        name = []
        while IDENTIFIER_CHAR.match(self.current_char):
            name.append(self.current_char)
            self._advance()

        # Check for ? or ! suffix (method names like empty?, save!)
        if self.current_char in '?!':
            name.append(self.current_char)
            self._advance()

        name_str = ''.join(name)

        # Check if it's a keyword
        if name_str in KEYWORDS:
            return Token(KEYWORDS[name_str], None, start_line, start_col, raw=name_str)

        return Token(TokenType.IDENTIFIER, name_str, start_line, start_col)

    def _scan_constant(self) -> Token:
        """Scan a constant (starts with uppercase)."""
        start_col = self.column
        start_line = self.line

        name = []
        while IDENTIFIER_CHAR.match(self.current_char):
            name.append(self.current_char)
            self._advance()

        return Token(TokenType.CONSTANT, ''.join(name), start_line, start_col)

    def _scan_number(self) -> Token:
        """Scan an integer or float literal."""
        start_col = self.column
        start_line = self.line
        start_pos = self.pos

        # Try to match float first (more specific)
        float_match = FLOAT_PATTERN.match(self.source, self.pos)
        if float_match:
            raw = float_match.group()
            for _ in raw:
                self._advance()
            # Remove underscores for parsing
            value = float(raw.replace('_', ''))
            return Token(TokenType.FLOAT, value, start_line, start_col, raw=raw)

        # Match integer
        int_match = INTEGER_PATTERN.match(self.source, self.pos)
        if int_match:
            raw = int_match.group()
            for _ in raw:
                self._advance()

            # Parse based on prefix
            clean = raw.replace('_', '')
            if clean.startswith('0x') or clean.startswith('0X'):
                value = int(clean, 16)
            elif clean.startswith('0b') or clean.startswith('0B'):
                value = int(clean, 2)
            elif clean.startswith('0o') or clean.startswith('0O'):
                value = int(clean, 8)
            elif clean.startswith('0') and len(clean) > 1 and clean[1].isdigit():
                value = int(clean, 8)  # Old-style octal
            else:
                value = int(clean)

            return Token(TokenType.INTEGER, value, start_line, start_col, raw=raw)

        # Shouldn't reach here if called correctly
        raise LexerError(f"Invalid number format", start_line, start_col)

    def _scan_heredoc(self) -> Token:
        """
        Scan a heredoc string (<<MARKER, <<-MARKER, or <<~MARKER).

        This is a simplified implementation that handles basic heredocs.
        """
        start_col = self.column
        start_line = self.line

        self._advance()  # consume first <
        self._advance()  # consume second <

        # Check for - or ~ modifier
        strip_leading = False
        if self.current_char == '-':
            self._advance()
        elif self.current_char == '~':
            strip_leading = True
            self._advance()

        # Get the marker
        if self.current_char in '"\'':
            quote = self.current_char
            self._advance()
            marker = []
            while self.current_char != quote and not self._is_at_end():
                marker.append(self.current_char)
                self._advance()
            if not self._is_at_end():
                self._advance()
            marker = ''.join(marker)
        else:
            marker = []
            while IDENTIFIER_CHAR.match(self.current_char):
                marker.append(self.current_char)
                self._advance()
            marker = ''.join(marker)

        # Skip to end of current line
        while self.current_char != '\n' and not self._is_at_end():
            self._advance()
        if not self._is_at_end():
            self._advance()  # consume newline

        # Collect heredoc content until we find the marker
        content = []
        while not self._is_at_end():
            line_start = self.pos
            line = []

            # Read the line
            while self.current_char != '\n' and not self._is_at_end():
                line.append(self.current_char)
                self._advance()

            line_str = ''.join(line).strip() if strip_leading else ''.join(line)

            # Check if this line is the end marker
            if line_str.strip() == marker:
                if not self._is_at_end():
                    self._advance()  # consume newline after marker
                break

            content.append(''.join(line))
            if not self._is_at_end():
                content.append('\n')
                self._advance()

        return Token(TokenType.STRING, ''.join(content), start_line, start_col)

    def _could_be_regex(self) -> bool:
        """
        Heuristic to determine if / starts a regex or is division.

        This is imperfect without full context, but handles common cases.
        """
        # Look at the previous non-whitespace token
        for token in reversed(self.tokens):
            if token.type in (TokenType.NEWLINE, TokenType.COMMENT):
                continue

            # After these, / is definitely division
            if token.type in (
                TokenType.IDENTIFIER, TokenType.CONSTANT, TokenType.IVAR,
                TokenType.CVAR, TokenType.GLOBAL, TokenType.INTEGER,
                TokenType.FLOAT, TokenType.STRING, TokenType.RPAREN,
                TokenType.RBRACKET, TokenType.RBRACE
            ):
                return False

            # After these, / is likely regex start
            if token.type in (
                TokenType.LPAREN, TokenType.LBRACKET, TokenType.LBRACE,
                TokenType.COMMA, TokenType.SEMICOLON, TokenType.NEWLINE,
                TokenType.EQUALS, TokenType.MATCH, TokenType.NOT_MATCH,
                TokenType.IF, TokenType.UNLESS, TokenType.WHILE, TokenType.UNTIL,
                TokenType.WHEN, TokenType.AND, TokenType.OR,
            ):
                return True

            break

        # If no tokens yet, / is probably regex
        return len(self.tokens) == 0

    def _scan_regexp(self) -> Token:
        """Scan a regular expression literal /pattern/flags."""
        start_col = self.column
        start_line = self.line

        self._advance()  # consume opening /

        pattern = []
        while self.current_char != '/' and not self._is_at_end():
            if self.current_char == '\\':
                pattern.append(self.current_char)
                self._advance()
                if not self._is_at_end():
                    pattern.append(self.current_char)
                    self._advance()
            else:
                pattern.append(self.current_char)
                self._advance()

        if self._is_at_end():
            raise LexerError("Unterminated regexp", start_line, start_col)

        self._advance()  # consume closing /

        # Scan flags
        flags = []
        while self.current_char in 'imxouesn':
            flags.append(self.current_char)
            self._advance()

        return Token(TokenType.REGEXP, (''.join(pattern), ''.join(flags)),
                     start_line, start_col)


# =============================================================================
# Convenience Function
# =============================================================================

def tokenize(source: str) -> List[Token]:
    """
    Tokenize Ruby source code.

    Args:
        source: Ruby source code string

    Returns:
        List of Token objects

    Raises:
        LexerError: If invalid input is encountered
    """
    lexer = Lexer(source)
    return lexer.tokenize()
