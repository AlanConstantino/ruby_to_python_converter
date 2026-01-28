"""
Recursive Descent Parser for Ruby (COSMOS Subset)

This module parses tokens into an Abstract Syntax Tree (AST).

=============================================================================
HOW THE PARSER WORKS
=============================================================================

A recursive descent parser works by having a method for each grammar rule.
Each method:
1. Looks at the current token(s)
2. Decides what construct we're parsing
3. Consumes tokens and calls other parse methods
4. Returns an AST node

For example, parsing `if x then y end`:
1. parse_statement() sees IF token, calls parse_if()
2. parse_if() consumes IF, calls parse_expression() for condition
3. parse_if() optionally consumes THEN
4. parse_if() calls parse_statements() for body
5. parse_if() consumes END
6. parse_if() returns IfNode

=============================================================================
HOW TO ADD SUPPORT FOR NEW SYNTAX
=============================================================================

## Step 1: Understand the Grammar

Write out the grammar rule for what you want to parse:

    case_statement := 'case' expression newlines
                      when_clause+
                      ('else' statements)?
                      'end'

    when_clause := 'when' expression (',' expression)* ('then' | newlines)
                   statements

## Step 2: Create AST Node (if needed)

In ast_nodes.py, create the node class(es) - see CaseNode, WhenClause

## Step 3: Write the Parse Method

```python
def parse_case(self) -> CaseNode:
    '''
    Parse a case/when statement.

    Grammar:
        case_statement := 'case' expression newlines
                          when_clause+
                          ('else' statements)?
                          'end'
    '''
    start = self._current_token()
    self._expect(TokenType.CASE)

    # Parse the expression being matched
    expr = None
    if not self._check(TokenType.NEWLINE):
        expr = self.parse_expression()

    self._consume_newlines()

    # Parse when clauses
    when_clauses = []
    while self._check(TokenType.WHEN):
        when_clauses.append(self.parse_when_clause())

    # Parse optional else
    else_body = None
    if self._match(TokenType.ELSE):
        self._consume_newlines()
        else_body = self.parse_statements(until={TokenType.END})

    self._expect(TokenType.END)

    return CaseNode(
        expression=expr,
        when_clauses=when_clauses,
        else_body=else_body,
        line=start.line,
        column=start.column
    )
```

## Step 4: Hook It Into the Parser

Find where this construct can appear and call your method:

```python
def parse_statement(self) -> ASTNode:
    ...
    if self._check(TokenType.CASE):
        return self.parse_case()
    ...
```

## Step 5: Add Tests

In tests/test_parser.py:

```python
def test_parse_case_statement():
    source = '''
    case x
    when 1 then puts "one"
    when 2, 3 then puts "two or three"
    else puts "other"
    end
    '''
    ast = parse(source)
    # assert on structure
```

=============================================================================
GRAMMAR REFERENCE (COSMOS Ruby Subset)
=============================================================================

program         := statements EOF
statements      := (statement (newlines | ';'))*
statement       := class_def | module_def | method_def | if_statement |
                   case_statement | while_statement | for_statement |
                   begin_statement | return_statement | require_statement |
                   attr_statement | expression_statement

class_def       := 'class' CONSTANT ('<' CONSTANT)? newlines statements 'end'
module_def      := 'module' CONSTANT newlines statements 'end'
method_def      := 'def' method_name '(' params ')' newlines statements 'end'

if_statement    := 'if' expression ('then' | newlines) statements
                   ('elsif' expression ('then' | newlines) statements)*
                   ('else' statements)?
                   'end'

expression      := assignment
assignment      := ternary (('=' | '+=' | ...) assignment)?
ternary         := or ('?' expression ':' expression)?
or              := and (('||' | 'or') and)*
and             := not (('&&' | 'and') not)*
not             := '!' not | 'not' not | equality
equality        := comparison (('==' | '!=' | '===' | ...) comparison)*
comparison      := range (('<' | '>' | '<=' | '>=') range)*
range           := bitwise_or ('..' | '...' bitwise_or)?
bitwise_or      := bitwise_and (('|' | '^') bitwise_and)*
bitwise_and     := shift ('&' shift)*
shift           := additive (('<<' | '>>') additive)*
additive        := multiplicative (('+' | '-') multiplicative)*
multiplicative  := unary (('*' | '/' | '%') unary)*
unary           := ('-' | '!' | '~' | 'not') unary | power
power           := call ('**' unary)?
call            := primary call_suffix*
call_suffix     := '.' IDENTIFIER arguments? block?
                 | '[' arguments ']'
                 | arguments block?
primary         := literal | '(' expression ')' | IDENTIFIER | ...

=============================================================================
"""

from typing import List, Optional, Set, Callable, Any
from dataclasses import dataclass

from .tokens import Token, TokenType
from .lexer import Lexer, LexerError
from .ast_nodes import (
    ASTNode, ProgramNode, ClassNode, ModuleNode, MethodNode, ParameterNode,
    AssignmentNode, MultiAssignmentNode, IfNode, CaseNode, WhenClause,
    WhileNode, ForNode, BeginNode, RescueClause, ReturnNode, BreakNode,
    NextNode, RequireNode, AttrAccessorNode, RaiseNode,
    BinaryOpNode, UnaryOpNode, CallNode, IndexNode, RangeNode, TernaryNode,
    IntegerNode, FloatNode, StringNode, SymbolNode, ArrayNode, HashNode,
    RegexpNode, NilNode, BooleanNode, SelfNode,
    IdentifierNode, InstanceVarNode, ClassVarNode, GlobalVarNode,
    ConstantNode, ScopeResolutionNode,
    BlockNode, LambdaNode, YieldNode, SuperNode, AliasNode, SplatNode,
    CommentNode, UnknownNode,
)


class ParseError(Exception):
    """Raised when the parser encounters a syntax error."""

    def __init__(self, message: str, token: Token):
        self.message = message
        self.token = token
        super().__init__(f"Line {token.line}, Column {token.column}: {message}")


class Parser:
    """
    Recursive descent parser for COSMOS Ruby.

    Usage:
        parser = Parser(tokens)
        ast = parser.parse()

    Or use the convenience function:
        ast = parse(source_code)
    """

    def __init__(self, tokens: List[Token]):
        """
        Initialize the parser with tokens.

        Args:
            tokens: List of tokens from the lexer
        """
        self.tokens = tokens
        self.pos = 0  # Current position in token list
        self.errors: List[ParseError] = []  # Collected errors for recovery

    # =========================================================================
    # Token Navigation Helpers
    # =========================================================================

    def _current_token(self) -> Token:
        """Get the current token."""
        if self.pos >= len(self.tokens):
            return self.tokens[-1]  # Return EOF
        return self.tokens[self.pos]

    def _peek(self, offset: int = 1) -> Token:
        """Look ahead by offset tokens."""
        pos = self.pos + offset
        if pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[pos]

    def _is_at_end(self) -> bool:
        """Check if we've reached EOF."""
        return self._current_token().type == TokenType.EOF

    def _advance(self) -> Token:
        """Consume and return the current token."""
        token = self._current_token()
        if not self._is_at_end():
            self.pos += 1
        return token

    def _check(self, token_type: TokenType) -> bool:
        """Check if current token is of given type (don't consume)."""
        return self._current_token().type == token_type

    def _check_any(self, *token_types: TokenType) -> bool:
        """Check if current token is any of the given types."""
        return self._current_token().type in token_types

    def _match(self, *token_types: TokenType) -> bool:
        """If current token matches any given type, consume and return True."""
        if self._current_token().type in token_types:
            self._advance()
            return True
        return False

    def _expect(self, token_type: TokenType, message: str = None) -> Token:
        """Consume token of expected type, or raise error."""
        if self._check(token_type):
            return self._advance()
        msg = message or f"Expected {token_type.name}"
        raise ParseError(msg, self._current_token())

    def _consume_newlines(self) -> int:
        """Consume any newline or semicolon tokens. Returns count consumed."""
        count = 0
        while self._match(TokenType.NEWLINE, TokenType.COMMENT, TokenType.SEMICOLON):
            count += 1
        return count

    def _skip_to_recovery_point(self) -> None:
        """Skip tokens until we find a recovery point (end, newline, etc.)."""
        recovery_tokens = {
            TokenType.END, TokenType.NEWLINE, TokenType.SEMICOLON,
            TokenType.EOF, TokenType.CLASS, TokenType.MODULE, TokenType.DEF,
        }
        while not self._is_at_end() and self._current_token().type not in recovery_tokens:
            self._advance()

    def _check_postfix_modifiers(self, stmt: ASTNode) -> ASTNode:
        """Check for postfix if/unless/while/until after a statement."""
        if self._match(TokenType.IF):
            condition = self.parse_expression()
            return IfNode(
                condition=condition,
                then_body=[stmt],
                elsif_clauses=[],
                else_body=None,
                is_unless=False,
                line=stmt.line,
                column=stmt.column
            )

        if self._match(TokenType.UNLESS):
            condition = self.parse_expression()
            return IfNode(
                condition=condition,
                then_body=[stmt],
                elsif_clauses=[],
                else_body=None,
                is_unless=True,
                line=stmt.line,
                column=stmt.column
            )

        if self._match(TokenType.WHILE):
            condition = self.parse_expression()
            return WhileNode(
                condition=condition,
                body=[stmt],
                is_until=False,
                line=stmt.line,
                column=stmt.column
            )

        if self._match(TokenType.UNTIL):
            condition = self.parse_expression()
            return WhileNode(
                condition=condition,
                body=[stmt],
                is_until=True,
                line=stmt.line,
                column=stmt.column
            )

        return stmt

    # =========================================================================
    # Main Entry Point
    # =========================================================================

    def parse(self) -> ProgramNode:
        """
        Parse the entire token stream and return the AST.

        Returns:
            ProgramNode containing all top-level statements

        Raises:
            ParseError: If critical syntax errors are encountered
        """
        statements = []

        self._consume_newlines()

        while not self._is_at_end():
            try:
                stmt = self.parse_statement()
                if stmt is not None:
                    statements.append(stmt)
            except ParseError as e:
                self.errors.append(e)
                # Create an UnknownNode and try to recover
                statements.append(UnknownNode(
                    raw_text=str(e),
                    description=e.message,
                    line=e.token.line,
                    column=e.token.column
                ))
                self._skip_to_recovery_point()

            self._consume_newlines()

        return ProgramNode(statements=statements)

    # =========================================================================
    # Statement Parsing
    # =========================================================================

    def parse_statement(self) -> Optional[ASTNode]:
        """
        Parse a single statement.

        This is the main dispatch method for statements.
        """
        # Skip comments (but could optionally preserve them)
        while self._check(TokenType.COMMENT):
            self._advance()

        if self._is_at_end():
            return None

        token = self._current_token()

        # Class definition
        if self._check(TokenType.CLASS):
            return self.parse_class()

        # Module definition
        if self._check(TokenType.MODULE):
            return self.parse_module()

        # Method definition
        if self._check(TokenType.DEF):
            return self.parse_method()

        # If statement
        if self._check(TokenType.IF):
            return self.parse_if()

        # Unless statement
        if self._check(TokenType.UNLESS):
            return self.parse_unless()

        # Case statement
        if self._check(TokenType.CASE):
            return self.parse_case()

        # While loop
        if self._check(TokenType.WHILE):
            return self.parse_while()

        # Until loop
        if self._check(TokenType.UNTIL):
            return self.parse_until()

        # For loop
        if self._check(TokenType.FOR):
            return self.parse_for()

        # Begin/rescue block
        if self._check(TokenType.BEGIN):
            return self.parse_begin()

        # Return statement
        if self._check(TokenType.RETURN):
            return self.parse_return()

        # Break statement
        if self._check(TokenType.BREAK):
            return self.parse_break()

        # Next statement
        if self._check(TokenType.NEXT):
            return self.parse_next()

        # Yield statement
        if self._check(TokenType.YIELD):
            return self.parse_yield()

        # Require statements
        if self._check(TokenType.REQUIRE):
            return self.parse_require(is_relative=False)
        if self._check(TokenType.REQUIRE_RELATIVE):
            return self.parse_require(is_relative=True)

        # Attribute accessors
        if self._check_any(TokenType.ATTR_READER, TokenType.ATTR_WRITER, TokenType.ATTR_ACCESSOR):
            return self.parse_attr_accessor()

        # Raise statement
        if self._check(TokenType.RAISE):
            return self.parse_raise()

        # Alias
        if self._check(TokenType.ALIAS):
            return self.parse_alias()

        # Access modifiers (private, protected, public)
        if self._check_any(TokenType.PRIVATE, TokenType.PROTECTED, TokenType.PUBLIC):
            return self.parse_access_modifier()

        # Expression statement (assignment, method call, etc.)
        return self.parse_expression_statement()

    def parse_statements(self, until: Set[TokenType] = None) -> List[ASTNode]:
        """
        Parse multiple statements until a terminator is found.

        Args:
            until: Set of token types that terminate the block
        """
        if until is None:
            until = {TokenType.END, TokenType.EOF}

        statements = []
        self._consume_newlines()

        while not self._is_at_end() and self._current_token().type not in until:
            stmt = self.parse_statement()
            if stmt is not None:
                statements.append(stmt)
            self._consume_newlines()

        return statements

    # =========================================================================
    # Definition Parsing (class, module, method)
    # =========================================================================

    def parse_class(self) -> ClassNode:
        """
        Parse a class definition.

        Grammar:
            class_def := 'class' CONSTANT ('<' constant_path)? newlines
                         statements
                         'end'
        """
        start = self._current_token()
        self._expect(TokenType.CLASS)

        # Class name
        name_token = self._expect(TokenType.CONSTANT, "Expected class name")
        name = name_token.value

        # Handle scope resolution (Foo::Bar)
        while self._match(TokenType.DOUBLE_COLON):
            next_name = self._expect(TokenType.CONSTANT, "Expected constant after ::")
            name = f"{name}::{next_name.value}"

        # Optional superclass
        superclass = None
        if self._match(TokenType.LT):
            superclass = self.parse_constant_path()

        self._consume_newlines()

        # Body
        body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close class")

        return ClassNode(
            name=name,
            superclass=superclass,
            body=body,
            line=start.line,
            column=start.column
        )

    def parse_module(self) -> ModuleNode:
        """
        Parse a module definition.

        Grammar:
            module_def := 'module' CONSTANT newlines statements 'end'
        """
        start = self._current_token()
        self._expect(TokenType.MODULE)

        name_token = self._expect(TokenType.CONSTANT, "Expected module name")
        name = name_token.value

        # Handle scope resolution
        while self._match(TokenType.DOUBLE_COLON):
            next_name = self._expect(TokenType.CONSTANT, "Expected constant after ::")
            name = f"{name}::{next_name.value}"

        self._consume_newlines()
        body = self.parse_statements(until={TokenType.END})
        self._expect(TokenType.END, "Expected 'end' to close module")

        return ModuleNode(
            name=name,
            body=body,
            line=start.line,
            column=start.column
        )

    def parse_method(self) -> MethodNode:
        """
        Parse a method definition.

        Grammar:
            method_def := 'def' method_name ('(' params ')')? newlines
                          statements
                          'end'

            method_name := IDENTIFIER ('?' | '!')?
                         | 'self' '.' IDENTIFIER
                         | operator_method
        """
        start = self._current_token()
        self._expect(TokenType.DEF)

        # Check for singleton method (def self.foo)
        is_singleton = False
        singleton_object = None

        if self._check(TokenType.SELF):
            self._advance()
            self._expect(TokenType.DOT)
            is_singleton = True

        # Method name
        if self._check(TokenType.IDENTIFIER):
            name = self._advance().value
        elif self._check(TokenType.CONSTANT):
            name = self._advance().value
        else:
            # Could be an operator method like def +(other)
            name = self._parse_operator_method_name()
            if name is None:
                raise ParseError("Expected method name", self._current_token())

        # Parameters
        params = []
        if self._match(TokenType.LPAREN):
            params = self.parse_parameters()
            self._expect(TokenType.RPAREN)
        elif not self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON):
            # Parameters without parentheses
            params = self.parse_parameters()

        self._consume_newlines()

        # Body
        body = self.parse_statements(until={TokenType.END, TokenType.RESCUE, TokenType.ENSURE})

        # Handle inline rescue
        rescue_clauses = []
        ensure_body = None
        if self._check(TokenType.RESCUE):
            rescue_clauses = self._parse_rescue_clauses()
        if self._match(TokenType.ENSURE):
            self._consume_newlines()
            ensure_body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close method")

        # If there were rescue/ensure clauses, wrap body in BeginNode
        if rescue_clauses or ensure_body:
            body = [BeginNode(
                body=body,
                rescue_clauses=rescue_clauses,
                ensure_body=ensure_body,
                line=start.line,
                column=start.column
            )]

        return MethodNode(
            name=name,
            params=params,
            body=body,
            is_singleton=is_singleton,
            singleton_object=singleton_object,
            line=start.line,
            column=start.column
        )

    def _parse_operator_method_name(self) -> Optional[str]:
        """Parse operator method names like +, -, [], []=, etc."""
        op_tokens = {
            TokenType.PLUS: '+', TokenType.MINUS: '-',
            TokenType.STAR: '*', TokenType.SLASH: '/',
            TokenType.PERCENT: '%', TokenType.POWER: '**',
            TokenType.EQ: '==', TokenType.NEQ: '!=',
            TokenType.LT: '<', TokenType.GT: '>',
            TokenType.LTE: '<=', TokenType.GTE: '>=',
            TokenType.SPACESHIP: '<=>',
            TokenType.AMP: '&', TokenType.PIPE: '|',
            TokenType.CARET: '^', TokenType.TILDE: '~',
            TokenType.LSHIFT: '<<', TokenType.RSHIFT: '>>',
            TokenType.MATCH: '=~',
        }

        if self._current_token().type in op_tokens:
            return op_tokens[self._advance().type]

        # Check for [] and []=
        if self._match(TokenType.LBRACKET):
            self._expect(TokenType.RBRACKET)
            if self._match(TokenType.EQUALS):
                return '[]='
            return '[]'

        return None

    def parse_parameters(self) -> List[ParameterNode]:
        """
        Parse method/block parameters.

        Grammar:
            params := param (',' param)*
            param := IDENTIFIER ('=' expression)?
                   | '*' IDENTIFIER
                   | '**' IDENTIFIER
                   | '&' IDENTIFIER
        """
        params = []

        # Consume any leading newlines (for multi-line param lists)
        self._consume_newlines()

        if self._check_any(TokenType.RPAREN, TokenType.PIPE):
            return params

        while True:
            # Consume newlines before each parameter (for multi-line param lists)
            self._consume_newlines()

            param = self._parse_single_parameter()
            if param:
                params.append(param)

            # Consume newlines after parameter
            self._consume_newlines()

            if not self._match(TokenType.COMMA):
                break

        return params

    def _parse_single_parameter(self) -> Optional[ParameterNode]:
        """Parse a single parameter."""
        start = self._current_token()

        is_splat = False
        is_double_splat = False
        is_block = False

        # Check for prefix
        if self._match(TokenType.STAR):
            if self._match(TokenType.STAR):  # **kwargs
                is_double_splat = True
            else:
                is_splat = True
        elif self._match(TokenType.AMP):
            is_block = True

        if not self._check(TokenType.IDENTIFIER):
            return None

        name = self._advance().value

        # Default value
        default = None
        if self._match(TokenType.EQUALS):
            default = self.parse_expression()

        return ParameterNode(
            name=name,
            default=default,
            is_splat=is_splat,
            is_double_splat=is_double_splat,
            is_block=is_block,
            line=start.line,
            column=start.column
        )

    # =========================================================================
    # Control Flow Parsing
    # =========================================================================

    def parse_if(self) -> IfNode:
        """
        Parse if statement.

        Grammar:
            if_stmt := 'if' expression ('then' | newlines)
                       statements
                       ('elsif' expression ('then' | newlines) statements)*
                       ('else' statements)?
                       'end'
        """
        start = self._current_token()
        self._expect(TokenType.IF)

        condition = self.parse_expression()

        self._match(TokenType.THEN)
        self._consume_newlines()

        then_body = self.parse_statements(
            until={TokenType.ELSIF, TokenType.ELSE, TokenType.END}
        )

        # Elsif clauses
        elsif_clauses = []
        while self._match(TokenType.ELSIF):
            elsif_cond = self.parse_expression()
            self._match(TokenType.THEN)
            self._consume_newlines()
            elsif_body = self.parse_statements(
                until={TokenType.ELSIF, TokenType.ELSE, TokenType.END}
            )
            elsif_clauses.append((elsif_cond, elsif_body))

        # Else clause
        else_body = None
        if self._match(TokenType.ELSE):
            self._consume_newlines()
            else_body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close if")

        return IfNode(
            condition=condition,
            then_body=then_body,
            elsif_clauses=elsif_clauses,
            else_body=else_body,
            is_unless=False,
            line=start.line,
            column=start.column
        )

    def parse_unless(self) -> IfNode:
        """Parse unless statement (like if but negated)."""
        start = self._current_token()
        self._expect(TokenType.UNLESS)

        condition = self.parse_expression()
        self._match(TokenType.THEN)
        self._consume_newlines()

        then_body = self.parse_statements(until={TokenType.ELSE, TokenType.END})

        else_body = None
        if self._match(TokenType.ELSE):
            self._consume_newlines()
            else_body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close unless")

        return IfNode(
            condition=condition,
            then_body=then_body,
            elsif_clauses=[],
            else_body=else_body,
            is_unless=True,
            line=start.line,
            column=start.column
        )

    def parse_case(self) -> CaseNode:
        """
        Parse case/when statement.

        Grammar:
            case_stmt := 'case' expression? newlines
                         ('when' expression (',' expression)* ('then' | newlines)
                          statements)+
                         ('else' statements)?
                         'end'
        """
        start = self._current_token()
        self._expect(TokenType.CASE)

        # Optional expression
        expression = None
        if not self._check_any(TokenType.NEWLINE, TokenType.WHEN):
            expression = self.parse_expression()

        self._consume_newlines()

        # When clauses
        when_clauses = []
        while self._match(TokenType.WHEN):
            conditions = [self.parse_expression()]
            while self._match(TokenType.COMMA):
                conditions.append(self.parse_expression())

            self._match(TokenType.THEN)
            self._consume_newlines()

            body = self.parse_statements(
                until={TokenType.WHEN, TokenType.ELSE, TokenType.END}
            )

            when_clauses.append(WhenClause(
                conditions=conditions,
                body=body,
                line=start.line,
                column=start.column
            ))

        # Else clause
        else_body = None
        if self._match(TokenType.ELSE):
            self._consume_newlines()
            else_body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close case")

        return CaseNode(
            expression=expression,
            when_clauses=when_clauses,
            else_body=else_body,
            line=start.line,
            column=start.column
        )

    def parse_while(self) -> WhileNode:
        """Parse while loop."""
        start = self._current_token()
        self._expect(TokenType.WHILE)

        condition = self.parse_expression()
        self._match(TokenType.DO)
        self._consume_newlines()

        body = self.parse_statements(until={TokenType.END})
        self._expect(TokenType.END, "Expected 'end' to close while")

        return WhileNode(
            condition=condition,
            body=body,
            is_until=False,
            line=start.line,
            column=start.column
        )

    def parse_until(self) -> WhileNode:
        """Parse until loop."""
        start = self._current_token()
        self._expect(TokenType.UNTIL)

        condition = self.parse_expression()
        self._match(TokenType.DO)
        self._consume_newlines()

        body = self.parse_statements(until={TokenType.END})
        self._expect(TokenType.END, "Expected 'end' to close until")

        return WhileNode(
            condition=condition,
            body=body,
            is_until=True,
            line=start.line,
            column=start.column
        )

    def parse_for(self) -> ForNode:
        """Parse for loop."""
        start = self._current_token()
        self._expect(TokenType.FOR)

        # Variable(s)
        variable = self.parse_primary()

        self._expect(TokenType.IN, "Expected 'in' after for variable")

        iterable = self.parse_expression()
        self._match(TokenType.DO)
        self._consume_newlines()

        body = self.parse_statements(until={TokenType.END})
        self._expect(TokenType.END, "Expected 'end' to close for")

        return ForNode(
            variable=variable,
            iterable=iterable,
            body=body,
            line=start.line,
            column=start.column
        )

    # =========================================================================
    # Exception Handling
    # =========================================================================

    def parse_begin(self) -> BeginNode:
        """
        Parse begin/rescue/ensure block.

        Grammar:
            begin_stmt := 'begin' newlines
                          statements
                          ('rescue' exception_list? ('=>' IDENTIFIER)? newlines
                           statements)*
                          ('else' statements)?
                          ('ensure' statements)?
                          'end'
        """
        start = self._current_token()
        self._expect(TokenType.BEGIN)
        self._consume_newlines()

        body = self.parse_statements(
            until={TokenType.RESCUE, TokenType.ELSE, TokenType.ENSURE, TokenType.END}
        )

        rescue_clauses = self._parse_rescue_clauses()

        else_body = None
        if self._match(TokenType.ELSE):
            self._consume_newlines()
            else_body = self.parse_statements(until={TokenType.ENSURE, TokenType.END})

        ensure_body = None
        if self._match(TokenType.ENSURE):
            self._consume_newlines()
            ensure_body = self.parse_statements(until={TokenType.END})

        self._expect(TokenType.END, "Expected 'end' to close begin")

        return BeginNode(
            body=body,
            rescue_clauses=rescue_clauses,
            else_body=else_body,
            ensure_body=ensure_body,
            line=start.line,
            column=start.column
        )

    def _parse_rescue_clauses(self) -> List[RescueClause]:
        """Parse one or more rescue clauses."""
        clauses = []

        while self._match(TokenType.RESCUE):
            start = self._current_token()

            # Exception types
            exception_types = []
            if not self._check_any(TokenType.HASH_ROCKET, TokenType.NEWLINE, TokenType.THEN, TokenType.SEMICOLON):
                exception_types.append(self.parse_constant_path())
                while self._match(TokenType.COMMA):
                    exception_types.append(self.parse_constant_path())

            # Variable binding
            variable = None
            if self._match(TokenType.HASH_ROCKET):
                if self._check(TokenType.IDENTIFIER):
                    variable = self._advance().value

            self._match(TokenType.THEN)
            self._consume_newlines()

            body = self.parse_statements(
                until={TokenType.RESCUE, TokenType.ELSE, TokenType.ENSURE, TokenType.END}
            )

            clauses.append(RescueClause(
                exception_types=exception_types,
                variable=variable,
                body=body,
                line=start.line,
                column=start.column
            ))

        return clauses

    # =========================================================================
    # Simple Statements
    # =========================================================================

    def parse_return(self) -> ASTNode:
        """Parse return statement."""
        start = self._current_token()
        self._expect(TokenType.RETURN)

        value = None
        if not self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.EOF, TokenType.END, TokenType.IF, TokenType.UNLESS):
            value = self.parse_expression()

        node = ReturnNode(value=value, line=start.line, column=start.column)
        return self._check_postfix_modifiers(node)

    def parse_break(self) -> ASTNode:
        """Parse break statement."""
        start = self._current_token()
        self._expect(TokenType.BREAK)

        value = None
        if not self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.EOF, TokenType.END, TokenType.IF, TokenType.UNLESS):
            value = self.parse_expression()

        node = BreakNode(value=value, line=start.line, column=start.column)
        return self._check_postfix_modifiers(node)

    def parse_next(self) -> ASTNode:
        """Parse next statement."""
        start = self._current_token()
        self._expect(TokenType.NEXT)

        value = None
        if not self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.EOF, TokenType.END, TokenType.IF, TokenType.UNLESS):
            value = self.parse_expression()

        node = NextNode(value=value, line=start.line, column=start.column)
        return self._check_postfix_modifiers(node)

    def parse_yield(self) -> YieldNode:
        """Parse yield statement."""
        start = self._current_token()
        self._expect(TokenType.YIELD)

        arguments = []
        if self._match(TokenType.LPAREN):
            arguments = self.parse_arguments()
            self._expect(TokenType.RPAREN)
        elif not self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.EOF, TokenType.END):
            arguments = self.parse_arguments()

        return YieldNode(arguments=arguments, line=start.line, column=start.column)

    def parse_require(self, is_relative: bool) -> ASTNode:
        """Parse require/require_relative."""
        start = self._current_token()
        self._advance()  # consume require/require_relative

        if self._check(TokenType.STRING):
            path = self._advance().value
        elif self._match(TokenType.LPAREN):
            path_token = self._expect(TokenType.STRING, "Expected string path")
            path = path_token.value
            self._expect(TokenType.RPAREN)
        else:
            raise ParseError("Expected string path for require", self._current_token())

        node = RequireNode(path=path, is_relative=is_relative,
                          line=start.line, column=start.column)

        # Check for postfix modifiers (e.g., require 'foo' if condition)
        return self._check_postfix_modifiers(node)

    def parse_attr_accessor(self) -> AttrAccessorNode:
        """Parse attr_reader/attr_writer/attr_accessor."""
        start = self._current_token()
        token = self._advance()

        accessor_type = {
            TokenType.ATTR_READER: 'reader',
            TokenType.ATTR_WRITER: 'writer',
            TokenType.ATTR_ACCESSOR: 'accessor',
        }[token.type]

        names = []
        while True:
            if self._check(TokenType.SYMBOL):
                names.append(self._advance().value)
            elif self._check(TokenType.COLON) and self._peek().type == TokenType.IDENTIFIER:
                self._advance()  # consume :
                names.append(self._advance().value)
            else:
                break

            if not self._match(TokenType.COMMA):
                break

        return AttrAccessorNode(
            names=names,
            accessor_type=accessor_type,
            line=start.line,
            column=start.column
        )

    def parse_raise(self) -> RaiseNode:
        """Parse raise/fail statement."""
        start = self._current_token()
        self._advance()  # consume raise

        if self._check_any(TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.EOF, TokenType.END):
            return RaiseNode(line=start.line, column=start.column)

        exception = self.parse_expression()

        message = None
        if self._match(TokenType.COMMA):
            message = self.parse_expression()

        return RaiseNode(exception=exception, message=message,
                        line=start.line, column=start.column)

    def parse_alias(self) -> AliasNode:
        """Parse alias statement."""
        start = self._current_token()
        self._expect(TokenType.ALIAS)

        # New name
        if self._check(TokenType.SYMBOL):
            new_name = self._advance().value
        elif self._check(TokenType.IDENTIFIER):
            new_name = self._advance().value
        else:
            raise ParseError("Expected method name for alias", self._current_token())

        # Old name
        if self._check(TokenType.SYMBOL):
            old_name = self._advance().value
        elif self._check(TokenType.IDENTIFIER):
            old_name = self._advance().value
        else:
            raise ParseError("Expected method name for alias", self._current_token())

        return AliasNode(new_name=new_name, old_name=old_name,
                        line=start.line, column=start.column)

    def parse_access_modifier(self) -> ASTNode:
        """Parse private/protected/public."""
        start = self._current_token()
        modifier = self._advance()

        # Check if followed by method definition
        if self._check(TokenType.DEF):
            method = self.parse_method()
            # Wrap in a call to the modifier
            return CallNode(
                method=modifier.raw or modifier.type.name.lower(),
                arguments=[method],
                line=start.line,
                column=start.column
            )

        # Check if followed by symbols (method names)
        if self._check_any(TokenType.SYMBOL, TokenType.COLON):
            names = []
            while self._check_any(TokenType.SYMBOL, TokenType.COLON):
                if self._check(TokenType.SYMBOL):
                    names.append(SymbolNode(name=self._advance().value))
                elif self._match(TokenType.COLON):
                    if self._check(TokenType.IDENTIFIER):
                        names.append(SymbolNode(name=self._advance().value))
                if not self._match(TokenType.COMMA):
                    break

            return CallNode(
                method=modifier.raw or modifier.type.name.lower(),
                arguments=names,
                line=start.line,
                column=start.column
            )

        # Standalone modifier
        return CallNode(
            method=modifier.raw or modifier.type.name.lower(),
            arguments=[],
            line=start.line,
            column=start.column
        )

    def parse_expression_statement(self) -> ASTNode:
        """Parse an expression used as a statement."""
        expr = self.parse_expression()

        # Check for postfix if/unless/while/until
        if self._match(TokenType.IF):
            condition = self.parse_expression()
            return IfNode(
                condition=condition,
                then_body=[expr],
                elsif_clauses=[],
                else_body=None,
                is_unless=False,
                line=expr.line,
                column=expr.column
            )

        if self._match(TokenType.UNLESS):
            condition = self.parse_expression()
            return IfNode(
                condition=condition,
                then_body=[expr],
                elsif_clauses=[],
                else_body=None,
                is_unless=True,
                line=expr.line,
                column=expr.column
            )

        if self._match(TokenType.WHILE):
            condition = self.parse_expression()
            return WhileNode(
                condition=condition,
                body=[expr],
                is_until=False,
                line=expr.line,
                column=expr.column
            )

        if self._match(TokenType.UNTIL):
            condition = self.parse_expression()
            return WhileNode(
                condition=condition,
                body=[expr],
                is_until=True,
                line=expr.line,
                column=expr.column
            )

        return expr

    # =========================================================================
    # Expression Parsing (Precedence Climbing)
    # =========================================================================

    def parse_expression(self) -> ASTNode:
        """Parse an expression (entry point)."""
        return self.parse_assignment()

    def parse_assignment(self) -> ASTNode:
        """Parse assignment or compound assignment."""
        expr = self.parse_ternary()

        assignment_ops = {
            TokenType.EQUALS: '=',
            TokenType.PLUS_EQ: '+=',
            TokenType.MINUS_EQ: '-=',
            TokenType.STAR_EQ: '*=',
            TokenType.SLASH_EQ: '/=',
            TokenType.PERCENT_EQ: '%=',
            TokenType.POWER_EQ: '**=',
            TokenType.AMP_EQ: '&=',
            TokenType.PIPE_EQ: '|=',
            TokenType.CARET_EQ: '^=',
            TokenType.LSHIFT_EQ: '<<=',
            TokenType.RSHIFT_EQ: '>>=',
            TokenType.AMPAMP_EQ: '&&=',
            TokenType.PIPEPIPE_EQ: '||=',
        }

        if self._current_token().type in assignment_ops:
            op = assignment_ops[self._advance().type]
            value = self.parse_assignment()  # Right-associative
            return AssignmentNode(
                target=expr,
                value=value,
                operator=op,
                line=expr.line,
                column=expr.column
            )

        return expr

    def parse_ternary(self) -> ASTNode:
        """Parse ternary conditional (a ? b : c)."""
        expr = self.parse_or()

        if self._match(TokenType.QUESTION):
            true_val = self.parse_expression()
            self._expect(TokenType.COLON, "Expected ':' in ternary")
            false_val = self.parse_ternary()
            return TernaryNode(
                condition=expr,
                true_value=true_val,
                false_value=false_val,
                line=expr.line,
                column=expr.column
            )

        return expr

    def parse_or(self) -> ASTNode:
        """Parse logical or (|| and 'or')."""
        expr = self.parse_and()

        while self._match(TokenType.PIPEPIPE, TokenType.OR):
            op = '||' if self.tokens[self.pos - 1].type == TokenType.PIPEPIPE else 'or'
            right = self.parse_and()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_and(self) -> ASTNode:
        """Parse logical and (&& and 'and')."""
        expr = self.parse_not()

        while self._match(TokenType.AMPAMP, TokenType.AND):
            op = '&&' if self.tokens[self.pos - 1].type == TokenType.AMPAMP else 'and'
            right = self.parse_not()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_not(self) -> ASTNode:
        """Parse logical not (! and 'not')."""
        if self._match(TokenType.BANG):
            operand = self.parse_not()
            return UnaryOpNode(operator='!', operand=operand,
                              line=operand.line, column=operand.column)

        if self._match(TokenType.NOT):
            operand = self.parse_not()
            return UnaryOpNode(operator='not', operand=operand,
                              line=operand.line, column=operand.column)

        return self.parse_equality()

    def parse_equality(self) -> ASTNode:
        """Parse equality operators (==, !=, ===, =~, !~, <=>)."""
        expr = self.parse_comparison()

        ops = {
            TokenType.EQ: '==',
            TokenType.NEQ: '!=',
            TokenType.CASE_EQ: '===',
            TokenType.MATCH: '=~',
            TokenType.NOT_MATCH: '!~',
            TokenType.SPACESHIP: '<=>',
        }

        while self._current_token().type in ops:
            op = ops[self._advance().type]
            right = self.parse_comparison()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_comparison(self) -> ASTNode:
        """Parse comparison operators (<, >, <=, >=)."""
        expr = self.parse_range()

        ops = {
            TokenType.LT: '<',
            TokenType.GT: '>',
            TokenType.LTE: '<=',
            TokenType.GTE: '>=',
        }

        while self._current_token().type in ops:
            op = ops[self._advance().type]
            right = self.parse_range()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_range(self) -> ASTNode:
        """Parse range operators (.. and ...)."""
        expr = self.parse_bitwise_or()

        if self._match(TokenType.RANGE_EXCL):
            end = self.parse_bitwise_or()
            return RangeNode(start=expr, end=end, exclusive=True,
                            line=expr.line, column=expr.column)

        if self._match(TokenType.RANGE_INCL):
            end = self.parse_bitwise_or()
            return RangeNode(start=expr, end=end, exclusive=False,
                            line=expr.line, column=expr.column)

        return expr

    def parse_bitwise_or(self) -> ASTNode:
        """Parse bitwise or and xor (| and ^)."""
        expr = self.parse_bitwise_and()

        while self._match(TokenType.PIPE, TokenType.CARET):
            op = '|' if self.tokens[self.pos - 1].type == TokenType.PIPE else '^'
            right = self.parse_bitwise_and()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_bitwise_and(self) -> ASTNode:
        """Parse bitwise and (&)."""
        expr = self.parse_shift()

        while self._match(TokenType.AMP):
            right = self.parse_shift()
            expr = BinaryOpNode(operator='&', left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_shift(self) -> ASTNode:
        """Parse bit shift operators (<< and >>)."""
        expr = self.parse_additive()

        while self._match(TokenType.LSHIFT, TokenType.RSHIFT):
            op = '<<' if self.tokens[self.pos - 1].type == TokenType.LSHIFT else '>>'
            right = self.parse_additive()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_additive(self) -> ASTNode:
        """Parse addition and subtraction."""
        expr = self.parse_multiplicative()

        while self._match(TokenType.PLUS, TokenType.MINUS):
            op = '+' if self.tokens[self.pos - 1].type == TokenType.PLUS else '-'
            right = self.parse_multiplicative()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_multiplicative(self) -> ASTNode:
        """Parse multiplication, division, modulo."""
        expr = self.parse_unary()

        while self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            token_type = self.tokens[self.pos - 1].type
            op = {TokenType.STAR: '*', TokenType.SLASH: '/', TokenType.PERCENT: '%'}[token_type]
            right = self.parse_unary()
            expr = BinaryOpNode(operator=op, left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    def parse_unary(self) -> ASTNode:
        """Parse unary operators (-, ~)."""
        if self._match(TokenType.MINUS):
            operand = self.parse_unary()
            return UnaryOpNode(operator='-', operand=operand,
                              line=operand.line, column=operand.column)

        if self._match(TokenType.TILDE):
            operand = self.parse_unary()
            return UnaryOpNode(operator='~', operand=operand,
                              line=operand.line, column=operand.column)

        return self.parse_power()

    def parse_power(self) -> ASTNode:
        """Parse exponentiation (**)."""
        expr = self.parse_call()

        if self._match(TokenType.POWER):
            right = self.parse_unary()  # Right-associative
            return BinaryOpNode(operator='**', left=expr, right=right,
                               line=expr.line, column=expr.column)

        return expr

    # =========================================================================
    # Call Expression Parsing
    # =========================================================================

    def parse_call(self) -> ASTNode:
        """Parse method calls and indexing."""
        expr = self.parse_primary()

        while True:
            # Method call with dot: obj.method
            if self._match(TokenType.DOT):
                method_name = self._expect(TokenType.IDENTIFIER, "Expected method name").value

                # Check for arguments
                args = []
                block = None

                if self._match(TokenType.LPAREN):
                    args = self.parse_arguments()
                    self._expect(TokenType.RPAREN)
                elif self._could_be_argument():
                    args = self.parse_arguments()

                # Check for block
                if self._check_any(TokenType.LBRACE, TokenType.DO):
                    block = self.parse_block()

                expr = CallNode(
                    receiver=expr,
                    method=method_name,
                    arguments=args,
                    block=block,
                    line=expr.line,
                    column=expr.column
                )

            # Safe navigation: obj&.method
            elif self._match(TokenType.SAFE_NAV):
                method_name = self._expect(TokenType.IDENTIFIER, "Expected method name").value

                args = []
                block = None

                if self._match(TokenType.LPAREN):
                    args = self.parse_arguments()
                    self._expect(TokenType.RPAREN)

                if self._check_any(TokenType.LBRACE, TokenType.DO):
                    block = self.parse_block()

                expr = CallNode(
                    receiver=expr,
                    method=method_name,
                    arguments=args,
                    block=block,
                    safe_navigation=True,
                    line=expr.line,
                    column=expr.column
                )

            # Indexing: obj[key]
            elif self._match(TokenType.LBRACKET):
                indices = self.parse_arguments()
                self._expect(TokenType.RBRACKET)

                expr = IndexNode(
                    receiver=expr,
                    indices=indices,
                    line=expr.line,
                    column=expr.column
                )

            # Scope resolution: Foo::Bar
            elif self._match(TokenType.DOUBLE_COLON):
                if self._check(TokenType.CONSTANT):
                    name = self._advance().value
                    expr = ScopeResolutionNode(
                        scope=expr,
                        name=name,
                        line=expr.line,
                        column=expr.column
                    )
                else:
                    raise ParseError("Expected constant after ::", self._current_token())

            else:
                break

        return expr

    def _could_be_argument(self) -> bool:
        """Check if the current position could start an argument list."""
        # These tokens can start an argument
        starters = {
            TokenType.INTEGER, TokenType.FLOAT, TokenType.STRING,
            TokenType.SYMBOL, TokenType.IDENTIFIER, TokenType.CONSTANT,
            TokenType.IVAR, TokenType.CVAR, TokenType.GLOBAL,
            TokenType.LPAREN, TokenType.LBRACKET, TokenType.LBRACE,
            TokenType.TRUE, TokenType.FALSE, TokenType.NIL,
            TokenType.SELF, TokenType.COLON, TokenType.MINUS,
            TokenType.BANG, TokenType.NOT, TokenType.STAR,
        }
        return self._current_token().type in starters

    def parse_arguments(self) -> List[ASTNode]:
        """Parse argument list (without parentheses)."""
        args = []

        if not self._could_be_argument():
            return args

        args.append(self.parse_argument())

        while self._match(TokenType.COMMA):
            args.append(self.parse_argument())

        return args

    def parse_argument(self) -> ASTNode:
        """Parse a single argument (handles splat and keyword args)."""
        # Splat argument
        if self._match(TokenType.STAR):
            if self._match(TokenType.STAR):  # **hash
                expr = self.parse_expression()
                return SplatNode(expression=expr, is_double=True,
                                line=expr.line, column=expr.column)
            expr = self.parse_expression()
            return SplatNode(expression=expr, is_double=False,
                            line=expr.line, column=expr.column)

        # Check for keyword argument (foo: value)
        if self._check(TokenType.IDENTIFIER) and self._peek().type == TokenType.COLON:
            key = self._advance().value
            self._advance()  # consume :
            value = self.parse_expression()
            # Return as a hash pair for now
            return HashNode(
                pairs=[(SymbolNode(name=key), value)],
                line=value.line,
                column=value.column
            )

        return self.parse_expression()

    # =========================================================================
    # Primary Expression Parsing
    # =========================================================================

    def parse_primary(self) -> ASTNode:
        """Parse primary expressions (literals, identifiers, grouped expressions)."""
        token = self._current_token()

        # Literals
        if self._check(TokenType.INTEGER):
            self._advance()
            return IntegerNode(value=token.value, line=token.line, column=token.column)

        if self._check(TokenType.FLOAT):
            self._advance()
            return FloatNode(value=token.value, line=token.line, column=token.column)

        if self._check(TokenType.STRING):
            return self.parse_string()

        if self._check(TokenType.SYMBOL):
            self._advance()
            return SymbolNode(name=token.value, line=token.line, column=token.column)

        if self._check(TokenType.REGEXP):
            self._advance()
            pattern, flags = token.value
            return RegexpNode(pattern=pattern, flags=flags,
                             line=token.line, column=token.column)

        # Boolean and nil
        if self._match(TokenType.TRUE):
            return BooleanNode(value=True, line=token.line, column=token.column)

        if self._match(TokenType.FALSE):
            return BooleanNode(value=False, line=token.line, column=token.column)

        if self._match(TokenType.NIL):
            return NilNode(line=token.line, column=token.column)

        # Self
        if self._match(TokenType.SELF):
            return SelfNode(line=token.line, column=token.column)

        # Super
        if self._check(TokenType.SUPER):
            return self.parse_super()

        # Variables
        if self._check(TokenType.IVAR):
            self._advance()
            return InstanceVarNode(name=token.value, line=token.line, column=token.column)

        if self._check(TokenType.CVAR):
            self._advance()
            return ClassVarNode(name=token.value, line=token.line, column=token.column)

        if self._check(TokenType.GLOBAL):
            self._advance()
            return GlobalVarNode(name=token.value, line=token.line, column=token.column)

        # Constants
        if self._check(TokenType.CONSTANT):
            return self.parse_constant_path()

        # Identifiers (variables or method calls)
        if self._check(TokenType.IDENTIFIER):
            return self.parse_identifier_or_call()

        # Grouped expression
        if self._match(TokenType.LPAREN):
            expr = self.parse_expression()
            self._expect(TokenType.RPAREN)
            return expr

        # Array literal
        if self._check(TokenType.LBRACKET):
            return self.parse_array()

        # Hash literal
        if self._check(TokenType.LBRACE):
            return self.parse_hash()

        # Lambda
        if self._check(TokenType.ARROW):
            return self.parse_lambda()

        if self._check(TokenType.LAMBDA):
            return self.parse_lambda_keyword()

        # Symbol with colon prefix (:foo where foo is identifier)
        if self._check(TokenType.COLON) and self._peek().type == TokenType.IDENTIFIER:
            self._advance()  # consume :
            name = self._advance().value
            return SymbolNode(name=name, line=token.line, column=token.column)

        # Defined?
        if self._check(TokenType.DEFINED):
            return self.parse_defined()

        # Top-level constant (::Foo)
        if self._match(TokenType.DOUBLE_COLON):
            name = self._expect(TokenType.CONSTANT, "Expected constant after ::").value
            return ScopeResolutionNode(scope=None, name=name,
                                       line=token.line, column=token.column)

        raise ParseError(f"Unexpected token: {token.type.name}", token)

    def parse_string(self) -> StringNode:
        """Parse a string literal, handling interpolation."""
        token = self._current_token()
        self._advance()

        # Check for interpolation markers in the string
        value = token.value
        if '#{' in value:
            # For now, store as a simple string
            # A more complete implementation would parse the interpolations
            return StringNode(
                value=value,
                has_interpolation=True,
                line=token.line,
                column=token.column
            )

        return StringNode(value=value, line=token.line, column=token.column)

    def parse_identifier_or_call(self) -> ASTNode:
        """Parse identifier, which might be a variable or method call."""
        token = self._current_token()
        name = self._advance().value

        # Check if it's a method call with arguments
        if self._match(TokenType.LPAREN):
            args = self.parse_arguments()
            self._expect(TokenType.RPAREN)
            block = None
            if self._check_any(TokenType.LBRACE, TokenType.DO):
                block = self.parse_block()
            return CallNode(method=name, arguments=args, block=block,
                           line=token.line, column=token.column)

        # Check for block
        if self._check_any(TokenType.LBRACE, TokenType.DO):
            block = self.parse_block()
            return CallNode(method=name, arguments=[], block=block,
                           line=token.line, column=token.column)

        # Check if followed by arguments without parens
        if self._could_be_argument() and not self._check_any(
            TokenType.NEWLINE, TokenType.SEMICOLON, TokenType.COMMA,
            TokenType.RPAREN, TokenType.RBRACKET, TokenType.RBRACE,
            TokenType.THEN, TokenType.DO, TokenType.END
        ):
            # Could be method call without parens
            # But need to be careful about operators
            if not self._check_any(
                TokenType.PLUS, TokenType.MINUS, TokenType.STAR, TokenType.SLASH,
                TokenType.EQ, TokenType.NEQ, TokenType.LT, TokenType.GT,
                TokenType.AMPAMP, TokenType.PIPEPIPE, TokenType.DOT,
                TokenType.EQUALS, TokenType.PLUS_EQ, TokenType.MINUS_EQ,
            ):
                args = self.parse_arguments()
                block = None
                if self._check_any(TokenType.LBRACE, TokenType.DO):
                    block = self.parse_block()
                return CallNode(method=name, arguments=args, block=block,
                               line=token.line, column=token.column)

        # Just an identifier
        return IdentifierNode(name=name, line=token.line, column=token.column)

    def parse_constant_path(self) -> ASTNode:
        """Parse a constant, possibly with scope resolution (Foo::Bar)."""
        token = self._current_token()
        name = self._expect(TokenType.CONSTANT, "Expected constant").value

        result = ConstantNode(name=name, line=token.line, column=token.column)

        while self._match(TokenType.DOUBLE_COLON):
            next_name = self._expect(TokenType.CONSTANT, "Expected constant after ::").value
            result = ScopeResolutionNode(
                scope=result,
                name=next_name,
                line=token.line,
                column=token.column
            )

        return result

    def parse_super(self) -> SuperNode:
        """Parse super call."""
        token = self._current_token()
        self._expect(TokenType.SUPER)

        if self._match(TokenType.LPAREN):
            args = self.parse_arguments()
            self._expect(TokenType.RPAREN)
            return SuperNode(arguments=args, has_parens=True,
                            line=token.line, column=token.column)

        if self._could_be_argument():
            args = self.parse_arguments()
            return SuperNode(arguments=args, has_parens=False,
                            line=token.line, column=token.column)

        return SuperNode(arguments=None, has_parens=False,
                        line=token.line, column=token.column)

    def parse_array(self) -> ArrayNode:
        """Parse array literal."""
        token = self._current_token()
        self._expect(TokenType.LBRACKET)

        elements = []
        self._consume_newlines()

        while not self._check(TokenType.RBRACKET):
            # Handle splat
            if self._match(TokenType.STAR):
                expr = self.parse_expression()
                elements.append(SplatNode(expression=expr, is_double=False,
                                          line=expr.line, column=expr.column))
            else:
                elements.append(self.parse_expression())

            self._consume_newlines()
            if not self._match(TokenType.COMMA):
                break
            self._consume_newlines()

        self._expect(TokenType.RBRACKET)

        return ArrayNode(elements=elements, line=token.line, column=token.column)

    def parse_hash(self) -> HashNode:
        """Parse hash literal."""
        token = self._current_token()
        self._expect(TokenType.LBRACE)

        pairs = []
        self._consume_newlines()

        while not self._check(TokenType.RBRACE):
            # Handle double splat
            if self._check(TokenType.STAR) and self._peek().type == TokenType.STAR:
                self._advance()
                self._advance()
                expr = self.parse_expression()
                # Represent as a special pair
                pairs.append((SplatNode(expression=expr, is_double=True), None))
            else:
                key = self.parse_expression()

                # Check for : or => separator
                if self._match(TokenType.HASH_ROCKET):
                    value = self.parse_expression()
                elif self._match(TokenType.COLON):
                    value = self.parse_expression()
                else:
                    # Symbol key shorthand: { foo: 1 } - key is already parsed
                    # Actually, this case is handled differently
                    # For {foo: 1}, 'foo' gets parsed as identifier, then we see :
                    raise ParseError("Expected '=>' or ':' in hash", self._current_token())

                pairs.append((key, value))

            self._consume_newlines()
            if not self._match(TokenType.COMMA):
                break
            self._consume_newlines()

        self._expect(TokenType.RBRACE)

        return HashNode(pairs=pairs, line=token.line, column=token.column)

    def parse_block(self) -> BlockNode:
        """Parse a block (do/end or { })."""
        token = self._current_token()

        if self._match(TokenType.LBRACE):
            # Brace block { }
            params = []
            if self._match(TokenType.PIPE):
                params = self.parse_block_params()
                self._expect(TokenType.PIPE)

            self._consume_newlines()
            body = self.parse_statements(until={TokenType.RBRACE})
            self._expect(TokenType.RBRACE)

            return BlockNode(params=params, body=body,
                            line=token.line, column=token.column)

        if self._match(TokenType.DO):
            # Do/end block
            params = []
            if self._match(TokenType.PIPE):
                params = self.parse_block_params()
                self._expect(TokenType.PIPE)

            self._consume_newlines()
            body = self.parse_statements(until={TokenType.END})
            self._expect(TokenType.END)

            return BlockNode(params=params, body=body,
                            line=token.line, column=token.column)

        raise ParseError("Expected block", token)

    def parse_block_params(self) -> List[ParameterNode]:
        """Parse block parameters (between |...|)."""
        params = []

        while not self._check(TokenType.PIPE):
            param = self._parse_single_parameter()
            if param:
                params.append(param)
            if not self._match(TokenType.COMMA):
                break

        return params

    def parse_lambda(self) -> LambdaNode:
        """Parse stabby lambda (-> { } or ->(x) { })."""
        token = self._current_token()
        self._expect(TokenType.ARROW)

        params = []
        if self._match(TokenType.LPAREN):
            params = self.parse_parameters()
            self._expect(TokenType.RPAREN)

        if self._match(TokenType.LBRACE):
            self._consume_newlines()
            body = self.parse_statements(until={TokenType.RBRACE})
            self._expect(TokenType.RBRACE)
        elif self._match(TokenType.DO):
            self._consume_newlines()
            body = self.parse_statements(until={TokenType.END})
            self._expect(TokenType.END)
        else:
            raise ParseError("Expected block for lambda", self._current_token())

        return LambdaNode(params=params, body=body,
                         line=token.line, column=token.column)

    def parse_lambda_keyword(self) -> LambdaNode:
        """Parse lambda { } keyword form."""
        token = self._current_token()
        self._expect(TokenType.LAMBDA)

        block = self.parse_block()

        return LambdaNode(
            params=block.params,
            body=block.body,
            line=token.line,
            column=token.column
        )

    def parse_defined(self) -> CallNode:
        """Parse defined? expression."""
        token = self._current_token()
        self._expect(TokenType.DEFINED)

        if self._match(TokenType.LPAREN):
            arg = self.parse_expression()
            self._expect(TokenType.RPAREN)
        else:
            arg = self.parse_expression()

        return CallNode(
            method='defined?',
            arguments=[arg],
            line=token.line,
            column=token.column
        )


# =============================================================================
# Convenience Function
# =============================================================================

def parse(source: str) -> ProgramNode:
    """
    Parse Ruby source code and return an AST.

    Args:
        source: Ruby source code string

    Returns:
        ProgramNode representing the parsed code

    Raises:
        LexerError: If tokenization fails
        ParseError: If parsing fails
    """
    lexer = Lexer(source)
    tokens = lexer.tokenize()
    parser = Parser(tokens)
    return parser.parse()
