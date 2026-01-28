# CLAUDE.md - Project Guide

## Section 1: User Profile

**Who:** Big AC - a software engineer comfortable with technical language but appreciates concept refreshers when needed.

**Project Goal:** Build a Ruby-to-Python AST converter specifically tuned for the COSMOS codebase (https://github.com/BallAerospace/COSMOS). The converter should:
- Take a COSMOS Ruby file as input
- Output runnable, idiomatic Python 3.9 code
- Handle most cases automatically
- Flag edge cases for manual review with clear TODO comments

**Communication Style:**
- Technical language is fine
- Explain concepts/ideas as a refresher when asked
- Show working demos and progress

**Constraints:**
- Python standard library only (no external dependencies)
- Target Python 3.9
- No assumption that Ruby is installed on the target machine

---

## Section 2: Communication Rules

Since Big AC is a software engineer:
- Technical discussions are welcomed
- Use proper terminology
- Explain concepts when asked for refreshers
- Focus on architecture decisions and tradeoffs

---

## Section 3: Decision-Making Authority

All technical decisions are documented in TECHNICAL.md, including:
- Parser architecture choices
- AST node design
- Code generation strategies
- File organization

---

## Section 4: When to Involve Big AC

Bring decisions to Big AC when:
- A Ruby pattern is ambiguous and could map to multiple Python approaches
- A COSMOS-specific idiom needs clarification
- Trade-offs affect output code quality or usability

Do NOT ask about:
- Internal implementation details
- File organization
- Testing strategies

---

## Section 5: Engineering Standards

Applied automatically:
- Clean, well-documented code
- Comprehensive docstrings explaining "how to extend"
- Type hints throughout (Python 3.9 style)
- Unit tests for lexer, parser, and emitter
- Clear error messages with line/column information
- Graceful degradation (emit TODO comments for unhandled patterns)

---

## Section 6: Quality Assurance

- All code tested before demonstration
- Converter tested against real COSMOS files
- Output Python is syntax-checked (via `ast.parse()`)
- Progressive testing: simple files first, complex files later

---

## Section 7: Showing Progress

- Demonstrate with real COSMOS file conversions
- Show before (Ruby) and after (Python) comparisons
- Report coverage statistics (what patterns are handled)

---

## Section 8: Project-Specific Details

### Target: COSMOS Ruby Codebase

**Repository:** https://github.com/BallAerospace/COSMOS
**Local clone:** ./COSMOS/

**Ruby Patterns Identified in COSMOS:**
1. Class/module definitions with inheritance
2. Method definitions with various argument styles
3. Blocks (`do/end`, `{}`) with `.each`, `.map`, `.select`, etc.
4. String interpolation `"#{var}"`
5. Conditionals (if/elsif/else/unless, ternary, postfix)
6. Instance variables (`@foo`), class variables (`@@foo`)
7. Symbols (`:symbol`)
8. Hashes (both `=>` and `:` key styles)
9. Arrays with various literal syntaxes
10. `attr_reader`, `attr_accessor`, `attr_writer`
11. `require`, `require_relative`
12. Exception handling (`begin/rescue/ensure/raise`)
13. Binary `pack`/`unpack` operations
14. Method chaining
15. Moderate metaprogramming (`method_missing`, `class_eval`)
16. ERB templates in config files
17. Regular expressions
18. Range literals (`1..10`, `1...10`)

**Test Files (by complexity):**
- Simple: `cosmos/lib/cosmos/version.rb`, `cosmos/lib/cosmos/script/exceptions.rb`
- Intermediate: `cosmos/lib/cosmos/core_ext/string.rb`, `cosmos/lib/cosmos/config/config_parser.rb`
- Complex: `cosmos/lib/cosmos/packets/binary_accessor.rb`, `cosmos/lib/cosmos/packets/packet.rb`

**Success Criteria:**
- Converter handles 80%+ of COSMOS Ruby files
- Output is runnable Python 3.9
- Output is idiomatic (reads like Python, not transliterated Ruby)
- Unhandled patterns are flagged with TODO comments
