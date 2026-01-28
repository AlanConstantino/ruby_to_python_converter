# TECHNICAL.md - Architecture & Implementation Details

## Overview

This project implements a Ruby-to-Python converter using a classic three-stage compiler architecture:

```
Ruby Source → [Lexer] → Tokens → [Parser] → AST → [Emitter] → Python Source
```

Each stage is independent and testable.

---

## Architecture Decisions

### Why Recursive Descent Parser?

1. **Readable:** The code structure mirrors the grammar
2. **Debuggable:** Easy to add logging, set breakpoints
3. **Extensible:** Adding new syntax = adding new parse methods
4. **No dependencies:** Pure Python stdlib

### Why Not Regex-Based?

Regex can't handle:
- Nested structures (blocks within blocks)
- Context-dependent parsing (is `end` closing a method or a class?)
- Proper error recovery and reporting

### Why Not a Parser Generator (like PLY)?

- PLY is not in stdlib
- Hand-written parsers are more maintainable for domain-specific languages
- We control exactly how errors are handled

---

## Project Structure

```
ruby_to_python_converter/
├── CLAUDE.md              # Project context for AI/humans
├── TECHNICAL.md           # This file
├── src/
│   ├── __init__.py
│   ├── lexer.py           # Tokenizer - converts source to tokens
│   ├── tokens.py          # Token type definitions
│   ├── parser.py          # Recursive descent parser - builds AST
│   ├── ast_nodes.py       # AST node class definitions
│   ├── emitter.py         # Python code generator
│   ├── converter.py       # Main entry point - ties it all together
│   └── ruby_mappings.py   # Ruby-to-Python translations (methods, etc.)
├── tests/
│   ├── __init__.py
│   ├── test_lexer.py
│   ├── test_parser.py
│   ├── test_emitter.py
│   └── test_integration.py
├── docs/
│   └── EXTENDING.md       # Guide for adding new syntax support
└── COSMOS/                # Cloned COSMOS repo (git ignored)
```

---

## Stage 1: Lexer (Tokenizer)

**File:** `src/lexer.py`

**Purpose:** Convert raw Ruby source code into a stream of tokens.

**Token Examples:**
```ruby
def foo(bar)        →  [DEF, IDENTIFIER("foo"), LPAREN, IDENTIFIER("bar"), RPAREN]
@instance_var = 5   →  [IVAR("@instance_var"), EQUALS, INTEGER(5)]
"Hello #{name}"     →  [STRING_START, STRING_CONTENT("Hello "), INTERP_START, IDENTIFIER("name"), INTERP_END, STRING_END]
```

**Key Design Choices:**
- Tokens carry position info (line, column) for error messages
- String interpolation is tokenized as multiple tokens (not one blob)
- Keywords are distinguished from identifiers during lexing
- Comments are preserved as tokens (for potential comment transfer)

---

## Stage 2: Parser

**File:** `src/parser.py`

**Purpose:** Convert token stream into an Abstract Syntax Tree (AST).

**Grammar Approach:**
Each Ruby construct has a corresponding `parse_*` method:
- `parse_class()` - handles class definitions
- `parse_method()` - handles def/end
- `parse_block()` - handles do/end and { }
- `parse_expression()` - handles operators, calls, literals
- etc.

**Key Design Choices:**
- Methods return AST nodes (never raw strings)
- Parser maintains position for error reporting
- Lookahead is limited (LL(1) where possible, LL(k) when needed)
- Unknown constructs emit `UnknownNode` with source text preserved

---

## Stage 3: Emitter

**File:** `src/emitter.py`

**Purpose:** Walk the AST and generate Python code.

**Key Design Choices:**
- Visitor pattern: each node type has a corresponding `emit_*` method
- Tracks indentation level for proper Python formatting
- Uses `ruby_mappings.py` for method name translations
- Emits TODO comments for unhandled nodes

---

## Ruby-to-Python Mappings

**File:** `src/ruby_mappings.py`

Common translations:
```
Ruby                    Python
----                    ------
.each { |x| ... }   →   for x in ...:
.map { |x| ... }    →   [... for x in ...]
.select { |x| ... } →   [x for x in ... if ...]
.nil?               →   is None
.empty?             →   len(...) == 0  or  not ...
puts                →   print
require             →   import
attr_reader :foo    →   @property def foo(self): return self._foo
@instance_var       →   self._instance_var
@@class_var         →   cls._class_var (or class-level attr)
:symbol             →   "symbol" (string) or Enum member
```

---

## Error Handling Strategy

1. **Lexer errors:** Invalid characters, unterminated strings → raise with position
2. **Parser errors:** Unexpected tokens → emit `UnknownNode`, continue parsing
3. **Emitter errors:** Unknown node types → emit TODO comment in output

This allows partial conversion even when some constructs aren't supported.

---

## Testing Strategy

1. **Unit tests:** Test each stage in isolation
   - Lexer: source → tokens
   - Parser: tokens → AST
   - Emitter: AST → Python

2. **Integration tests:** Full pipeline on COSMOS files
   - Parse real COSMOS Ruby files
   - Generate Python output
   - Verify output is valid Python (ast.parse)
   - Eventually: verify output runs correctly

3. **Regression tests:** Saved input/output pairs for known-good conversions

---

## Performance Considerations

Not a primary concern for this project. Correctness > Speed.

However:
- Lexer uses compiled regex patterns (cached)
- Parser is single-pass (no backtracking except for specific constructs)
- No intermediate string allocations in hot paths

---

## Future Extensions

Potential enhancements (not in initial scope):
- Comment preservation and transfer
- Automatic import generation based on method usage
- Ruby stdlib → Python stdlib mapping
- Type inference for better Python type hints
- Integration with Black/autopep8 for output formatting
