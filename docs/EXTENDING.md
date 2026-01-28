# How to Extend the Ruby-to-Python Converter

This guide explains how to add support for new Ruby syntax or improve existing conversions.
It's written for developers who may not be familiar with parser internals.

---

## Table of Contents

1. [Understanding the Pipeline](#understanding-the-pipeline)
2. [Adding a New Keyword](#adding-a-new-keyword)
3. [Adding a New Operator](#adding-a-new-operator)
4. [Adding a New Statement Type](#adding-a-new-statement-type)
5. [Adding a New Expression Type](#adding-a-new-expression-type)
6. [Adding a New Method Mapping](#adding-a-new-method-mapping)
7. [Adding Special Method Handling](#adding-special-method-handling)
8. [Debugging Tips](#debugging-tips)
9. [Common Patterns](#common-patterns)

---

## Understanding the Pipeline

The converter has three stages:

```
Ruby Source → [Lexer] → Tokens → [Parser] → AST → [Emitter] → Python Source
```

### Stage 1: Lexer (`src/lexer.py`)

Converts raw text into tokens. A token is like a word with a label:

```ruby
def foo(x)
```

Becomes:
```
DEF, IDENTIFIER("foo"), LPAREN, IDENTIFIER("x"), RPAREN
```

**When to modify:** When Ruby has syntax the lexer doesn't recognize.

### Stage 2: Parser (`src/parser.py`)

Converts tokens into an Abstract Syntax Tree (AST). The AST represents the
structure of the code:

```ruby
def foo(x)
  x + 1
end
```

Becomes:
```
MethodNode(
  name="foo",
  params=[ParameterNode("x")],
  body=[
    BinaryOpNode("+", IdentifierNode("x"), IntegerNode(1))
  ]
)
```

**When to modify:** When you need to parse a new Ruby construct.

### Stage 3: Emitter (`src/emitter.py`)

Walks the AST and generates Python code:

```python
def foo(self, x):
    return x + 1
```

**When to modify:** When you need to change how something is converted to Python.

---

## Adding a New Keyword

**Example:** Adding the `retry` keyword.

### Step 1: Add the token type

Edit `src/tokens.py`:

```python
class TokenType(Enum):
    # ... existing tokens ...

    # Add in the Keywords section:
    RETRY = auto()
```

### Step 2: Add the keyword mapping

Edit `src/lexer.py`, find `KEYWORDS` dict:

```python
KEYWORDS = {
    # ... existing keywords ...
    'retry': TokenType.RETRY,
}
```

That's it for the lexer! The identifier scanner automatically checks this dict.

### Step 3: Create the AST node (if needed)

Edit `src/ast_nodes.py`:

```python
@dataclass
class RetryNode(ASTNode):
    """
    Retry statement (restarts a begin block).

    Ruby: retry
    """
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_retry(self)
```

Also add to the `ASTVisitor` base class:

```python
class ASTVisitor(ABC):
    # ... existing methods ...
    def visit_retry(self, node: RetryNode) -> Any: pass
```

### Step 4: Parse it

Edit `src/parser.py`, find `parse_statement()`:

```python
def parse_statement(self) -> Optional[ASTNode]:
    # ... existing checks ...

    # Add this check:
    if self._check(TokenType.RETRY):
        return self.parse_retry()

    # ... rest of method ...

def parse_retry(self) -> RetryNode:
    """Parse retry statement."""
    start = self._current_token()
    self._expect(TokenType.RETRY)
    return RetryNode(line=start.line, column=start.column)
```

### Step 5: Emit Python

Edit `src/emitter.py`:

```python
def visit_retry(self, node: RetryNode) -> str:
    """
    Emit retry as Python.

    Ruby: retry (restarts begin block)
    Python: No direct equivalent - use continue or re-raise
    """
    return f"{self._indent()}continue  # TODO: Ruby 'retry' - verify this is in a loop"
```

### Step 6: Test it

Create a test file and run:

```bash
echo "retry" > test_retry.rb
python -m src.converter test_retry.rb
```

---

## Adding a New Operator

**Example:** Adding the `<~>` operator (made up for demonstration).

### Step 1: Add the token type

Edit `src/tokens.py`:

```python
class TokenType(Enum):
    # ... in Operators section ...
    WAVY_SPACESHIP = auto()  # <~>
```

### Step 2: Add the operator pattern

Edit `src/lexer.py`, find `OPERATORS` list.

**Important:** Add longer operators BEFORE shorter ones!

```python
OPERATORS: List[Tuple[str, TokenType]] = [
    # 3+ character operators (must come first)
    ('<~>', TokenType.WAVY_SPACESHIP),  # Add here - 3 chars
    ('...', TokenType.RANGE_EXCL),
    # ... rest of operators ...
]
```

### Step 3: Handle in parser (if needed)

If it's a binary operator, find the appropriate precedence level in `src/parser.py`
and add handling there. For example, in `parse_equality()`:

```python
def parse_equality(self) -> ASTNode:
    expr = self.parse_comparison()

    ops = {
        TokenType.EQ: '==',
        TokenType.NEQ: '!=',
        TokenType.WAVY_SPACESHIP: '<~>',  # Add here
        # ...
    }
    # ... rest of method ...
```

### Step 4: Emit Python

In `src/emitter.py`, `visit_binary_op()` handles operators. Add special handling
if needed:

```python
def visit_binary_op(self, node: BinaryOpNode) -> str:
    left = self._visit(node.left)
    right = self._visit(node.right)

    # Add special handling:
    if node.operator == '<~>':
        return f"wavy_compare({left}, {right})  # TODO: Define wavy_compare"

    # ... rest of method ...
```

---

## Adding a New Statement Type

**Example:** Adding Ruby's `unless` modifier (postfix form already exists, but
let's add a `BEGIN { }` block).

### Step 1: Define the AST node

Edit `src/ast_nodes.py`:

```python
@dataclass
class BeginBlockNode(ASTNode):
    """
    BEGIN block (runs before main code).

    Ruby:
        BEGIN {
          puts "startup"
        }
    """
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_begin_block(self)
```

### Step 2: Add token if needed

If `BEGIN` (uppercase) is different from `begin`, add it:

```python
# In tokens.py
BEGIN_BLOCK = auto()

# In lexer.py KEYWORDS
'BEGIN': TokenType.BEGIN_BLOCK,
```

### Step 3: Parse it

```python
# In parser.py, parse_statement():
if self._check(TokenType.BEGIN_BLOCK):
    return self.parse_begin_block()

def parse_begin_block(self) -> BeginBlockNode:
    """
    Parse BEGIN { } block.

    Grammar:
        begin_block := 'BEGIN' '{' statements '}'
    """
    start = self._current_token()
    self._expect(TokenType.BEGIN_BLOCK)
    self._expect(TokenType.LBRACE)

    self._consume_newlines()
    body = self.parse_statements(until={TokenType.RBRACE})

    self._expect(TokenType.RBRACE)

    return BeginBlockNode(body=body, line=start.line, column=start.column)
```

### Step 4: Emit Python

```python
def visit_begin_block(self, node: BeginBlockNode) -> str:
    """
    Emit BEGIN block.

    Python doesn't have direct equivalent.
    Options: Put at top of file, or use if __name__ pattern.
    """
    lines = ["# BEGIN block - runs at startup"]
    lines.append(self._emit_statements(node.body))
    return '\n'.join(lines)
```

---

## Adding a New Expression Type

**Example:** Adding Ruby's `__FILE__` and `__LINE__` special variables.

### Step 1: Add tokens

```python
# tokens.py
DUNDER_FILE = auto()
DUNDER_LINE = auto()

# lexer.py - in KEYWORDS (treated as keywords)
'__FILE__': TokenType.DUNDER_FILE,
'__LINE__': TokenType.DUNDER_LINE,
```

### Step 2: Create AST nodes

```python
# ast_nodes.py
@dataclass
class DunderFileNode(ASTNode):
    """Ruby __FILE__ constant."""
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_dunder_file(self)

@dataclass
class DunderLineNode(ASTNode):
    """Ruby __LINE__ constant."""
    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_dunder_line(self)
```

### Step 3: Parse them

In `parse_primary()`:

```python
def parse_primary(self) -> ASTNode:
    token = self._current_token()

    # ... existing checks ...

    # Add these:
    if self._match(TokenType.DUNDER_FILE):
        return DunderFileNode(line=token.line, column=token.column)

    if self._match(TokenType.DUNDER_LINE):
        return DunderLineNode(line=token.line, column=token.column)

    # ... rest of method ...
```

### Step 4: Emit Python

```python
def visit_dunder_file(self, node: DunderFileNode) -> str:
    return "__file__"

def visit_dunder_line(self, node: DunderLineNode) -> str:
    # Python doesn't have __LINE__, use inspect
    self._add_import('inspect')
    return "inspect.currentframe().f_lineno"
```

---

## Adding a New Method Mapping

**Example:** Ruby's `.present?` method (from Rails).

### Simple rename

If the method just needs a different name, edit `src/ruby_mappings.py`:

```python
RUBY_TO_PYTHON_METHODS = {
    # ... existing ...
    'present?': 'bool',  # .present? becomes bool()
}
```

### Different call structure

If the Python equivalent is called differently:

```python
# Ruby: str.present?
# Python: bool(str and str.strip())

# Add to RUBY_TO_PYTHON_METHODS with a marker:
'present?': '__SPECIAL__',  # Signals special handling needed
```

Then add a handler (see next section).

---

## Adding Special Method Handling

**Example:** Converting `.present?` to Python (checks if truthy AND not blank).

### Step 1: Create handler function

Edit `src/ruby_mappings.py`:

```python
def handle_present(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """
    Handle .present? method (Rails).

    Ruby: str.present?
    Python: bool(str and str.strip()) for strings
            bool(obj) for others
    """
    receiver = emitter._visit(node.receiver)

    # For strings, check non-empty after strip
    # For others, just check truthiness
    return f"bool({receiver} and (str({receiver}).strip() if isinstance({receiver}, str) else {receiver}))"
```

### Step 2: Register the handler

```python
SPECIAL_HANDLERS = {
    # ... existing ...
    'present?': handle_present,
}
```

### Step 3: Test it

```ruby
# test.rb
name.present?
```

Should become:
```python
bool(name and (str(name).strip() if isinstance(name, str) else name))
```

---

## Debugging Tips

### Print tokens

```bash
python -m src.converter file.rb --tokens
```

### Print AST

```bash
python -m src.converter file.rb --ast
```

### Add debug prints in parser

```python
def parse_something(self):
    print(f"DEBUG: Parsing something, current token: {self._current_token()}")
    # ... rest of method ...
```

### Check if lexer recognizes something

```python
from src.lexer import tokenize
tokens = tokenize("your ruby code here")
for t in tokens:
    print(t)
```

### Common issues

1. **"Unexpected token"**: Usually means the parser doesn't know what to do
   with a construct. Add a `parse_*` method and call it from the right place.

2. **"Expected X"**: The parser expected a specific token but found something
   else. Check the grammar and make sure you're consuming tokens in the right
   order.

3. **Invalid Python output**: The emitter is generating bad code. Add print
   statements to `visit_*` methods to see what's happening.

4. **Token not recognized**: The lexer doesn't know about it. Add to `KEYWORDS`
   or `OPERATORS` in `lexer.py`.

---

## Common Patterns

### Pattern 1: Keyword with body

```python
def parse_keyword_with_body(self) -> MyNode:
    start = self._current_token()
    self._expect(TokenType.KEYWORD)  # consume keyword

    self._consume_newlines()  # handle newlines

    body = self.parse_statements(until={TokenType.END})  # parse until 'end'

    self._expect(TokenType.END)  # consume 'end'

    return MyNode(body=body, line=start.line, column=start.column)
```

### Pattern 2: Keyword with expression

```python
def parse_keyword_with_expr(self) -> MyNode:
    start = self._current_token()
    self._expect(TokenType.KEYWORD)

    expr = self.parse_expression()  # parse the expression

    return MyNode(expression=expr, line=start.line, column=start.column)
```

### Pattern 3: Optional parts

```python
def parse_with_optional(self) -> MyNode:
    start = self._current_token()
    self._expect(TokenType.KEYWORD)

    expr = self.parse_expression()

    # Optional 'then'
    self._match(TokenType.THEN)  # consume if present, ignore if not

    # Optional else clause
    else_body = None
    if self._match(TokenType.ELSE):
        else_body = self.parse_statements(until={TokenType.END})

    self._expect(TokenType.END)

    return MyNode(expr=expr, else_body=else_body, ...)
```

### Pattern 4: List of things

```python
def parse_list(self) -> List[MyNode]:
    items = []

    while not self._check(TokenType.END_MARKER):
        items.append(self.parse_single_item())

        if not self._match(TokenType.COMMA):
            break  # No more items

    return items
```

### Pattern 5: Binary operator precedence

```python
def parse_my_level(self) -> ASTNode:
    # First, parse the higher-precedence level
    expr = self.parse_higher_level()

    # Then handle operators at this level
    while self._match(TokenType.MY_OP):
        right = self.parse_higher_level()
        expr = BinaryOpNode(
            operator='my_op',
            left=expr,
            right=right,
            line=expr.line,
            column=expr.column
        )

    return expr
```

---

## Quick Reference

### Files to modify for:

| Task | Files |
|------|-------|
| New keyword | `tokens.py`, `lexer.py`, `ast_nodes.py`, `parser.py`, `emitter.py` |
| New operator | `tokens.py`, `lexer.py`, (maybe `parser.py`, `emitter.py`) |
| Method rename | `ruby_mappings.py` |
| Complex method | `ruby_mappings.py` (add handler) |
| New statement | `ast_nodes.py`, `parser.py`, `emitter.py` |
| New expression | `ast_nodes.py`, `parser.py`, `emitter.py` |
| Fix conversion | Usually just `emitter.py` or `ruby_mappings.py` |

### Testing a change

```bash
# Quick test
echo 'your ruby code' | python -m src.converter /dev/stdin

# From file
python -m src.converter test.rb

# See tokens
python -m src.converter test.rb --tokens

# See AST
python -m src.converter test.rb --ast
```

---

## Need Help?

1. Look at existing similar implementations in the code
2. Check the test files for examples
3. Use `--tokens` and `--ast` flags to understand what's happening
4. Add debug prints liberally - you can remove them later!
