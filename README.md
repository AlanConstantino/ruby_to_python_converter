# Ruby to Python AST Converter

A Python-based converter that translates Ruby source code to idiomatic Python 3.9 code. Specifically tuned for the [COSMOS codebase](https://github.com/BallAerospace/COSMOS).

## Features

- **No Ruby Required**: Pure Python implementation using a custom lexer and parser
- **AST-Based**: Produces clean, maintainable Python code (not simple text substitution)
- **Idiomatic Output**: Converts Ruby patterns to Pythonic equivalents
- **Graceful Degradation**: Unrecognized patterns are flagged with TODO comments
- **Syntax Validation**: Output is checked with Python's `ast.parse()`

## Supported Ruby Patterns

- Classes with inheritance (`class Foo < Bar`)
- Modules (converted to nested classes)
- Methods with default arguments, splat (`*args`), and keyword arguments (`**kwargs`)
- Instance variables (`@foo`), class variables (`@@foo`), and constants
- String interpolation (`"Hello, #{name}"` → f-strings)
- Symbols (`:foo` → `'foo'`)
- Hashes with both syntaxes (`{a: 1}` and `{'a' => 1}`)
- Blocks with `each`, `map`, `select`, `reject`, `each_with_index`, `times`
- Conditionals: `if/elsif/else/unless`, ternary, and postfix forms
- Loops: `while`, `until`, `for`
- Exception handling: `begin/rescue/ensure/raise`
- `attr_reader`, `attr_writer`, `attr_accessor` → Python properties
- `require` and `require_relative` → Python imports
- Ranges (`1..10`, `1...10`)
- Regular expressions
- Binary `pack`/`unpack` operations

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd ruby_to_python_converter

# No dependencies to install - uses Python standard library only
```

## Usage

### Command Line

```bash
# Convert a single file
python -m src.converter input.rb -o output.py

# Print converted code to stdout
python -m src.converter input.rb

# Convert an entire directory
python -m src.converter -d ruby_dir/ -o python_dir/

# Skip Python syntax validation
python -m src.converter input.rb --no-validate

# Debug: print tokens
python -m src.converter input.rb --tokens

# Debug: print AST
python -m src.converter input.rb --ast
```

### As a Library

```python
from src.converter import convert_file, convert_string

# Convert a file
result = convert_file('path/to/file.rb')
print(result.python_code)
print(f"Success: {result.success}")
print(f"TODOs: {result.todo_count}")

# Convert a string
ruby_code = '''
class Foo
  def bar(x)
    x + 1
  end
end
'''
result = convert_string(ruby_code)
print(result.python_code)

# Check if output is valid Python
if result.is_valid_python():
    print("Valid Python syntax!")
```

## Example

### Input (Ruby)

```ruby
class Calculator
  attr_reader :result

  def initialize(initial_value = 0)
    @result = initial_value
  end

  def add(x)
    @result += x
    self
  end

  def multiply(x)
    @result *= x
    self
  end
end

calc = Calculator.new(10)
calc.add(5).multiply(2)
puts calc.result
```

### Output (Python)

```python
class Calculator:
    @property
    def result(self):
        return self._result

    def initialize(self, initial_value=0):
        self._result = initial_value

    def add(self, x):
        self._result += x
        self

    def multiply(self, x):
        self._result *= x
        self

calc = Calculator.new(10)
calc.add(5).multiply(2)
print(calc.result)
```

## Architecture

```
src/
├── tokens.py      # Token type definitions
├── lexer.py       # Ruby tokenizer
├── ast_nodes.py   # AST node classes
├── parser.py      # Ruby parser
├── emitter.py     # Python code generator
├── ruby_mappings.py # Ruby → Python method mappings
└── converter.py   # Main entry point
```

## Limitations

Some Ruby features require manual attention after conversion:

- **Metaprogramming**: `method_missing`, `class_eval`, `define_method` - flagged with TODO
- **Procs vs Lambdas**: Subtle semantic differences
- **Symbol equality**: `:foo == :foo` is always true in Ruby
- **Monkey patching**: Adding methods to built-in classes
- **Ruby blocks**: Complex blocks may need restructuring
- **Special globals**: `$1`, `$2`, etc. from regex matches

## Testing

```bash
# Run all tests
python -m unittest discover -s tests -v

# Run specific test files
python -m unittest tests.test_lexer
python -m unittest tests.test_parser
python -m unittest tests.test_emitter
```

## Contributing

See TECHNICAL.md for architecture decisions and CLAUDE.md for project guidelines.

## License

MIT License
