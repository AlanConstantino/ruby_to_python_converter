"""
Ruby to Python Converter - Main Entry Point

This module provides the high-level interface for converting Ruby to Python.

=============================================================================
USAGE
=============================================================================

## Command Line

```bash
python -m src.converter input.rb -o output.py
python -m src.converter input.rb  # Prints to stdout
```

## As a Library

```python
from src.converter import convert_file, convert_string

# Convert a file
python_code = convert_file('path/to/file.rb')

# Convert a string
ruby_code = '''
class Foo
  def bar
    puts "hello"
  end
end
'''
python_code = convert_string(ruby_code)
```

=============================================================================
"""

import argparse
import sys
import ast as python_ast
from pathlib import Path
from typing import Optional, List, Tuple

from .lexer import Lexer, LexerError, tokenize
from .parser import Parser, ParseError, parse
from .emitter import PythonEmitter, emit
from .ast_nodes import ProgramNode


class ConversionError(Exception):
    """Raised when conversion fails."""

    def __init__(self, message: str, errors: List[str] = None):
        self.message = message
        self.errors = errors or []
        super().__init__(message)


class ConversionResult:
    """
    Result of a conversion operation.

    Attributes:
        python_code: The generated Python code
        success: Whether conversion fully succeeded
        warnings: List of warnings (non-fatal issues)
        errors: List of errors (fatal issues that prevented conversion)
        todo_count: Number of TODO comments in output
    """

    def __init__(
        self,
        python_code: str = "",
        success: bool = True,
        warnings: List[str] = None,
        errors: List[str] = None,
    ):
        self.python_code = python_code
        self.success = success
        self.warnings = warnings or []
        self.errors = errors or []

        # Count TODOs in output
        self.todo_count = python_code.count("# TODO:")

    def __str__(self) -> str:
        return self.python_code

    def is_valid_python(self) -> bool:
        """Check if the output is syntactically valid Python."""
        try:
            python_ast.parse(self.python_code)
            return True
        except SyntaxError:
            return False


def convert_string(
    ruby_code: str,
    filename: str = "<string>",
    validate: bool = True,
) -> ConversionResult:
    """
    Convert Ruby source code to Python.

    Args:
        ruby_code: Ruby source code string
        filename: Optional filename for error messages
        validate: Whether to validate output is valid Python

    Returns:
        ConversionResult with the Python code and metadata
    """
    warnings = []
    errors = []

    try:
        # Step 1: Tokenize
        lexer = Lexer(ruby_code)
        tokens = lexer.tokenize()

    except LexerError as e:
        return ConversionResult(
            python_code=f"# Lexer error: {e}",
            success=False,
            errors=[str(e)],
        )

    try:
        # Step 2: Parse
        parser = Parser(tokens)
        ast = parser.parse()

        # Collect parse errors as warnings (parser does recovery)
        for error in parser.errors:
            warnings.append(f"Parse warning: {error}")

    except ParseError as e:
        return ConversionResult(
            python_code=f"# Parse error: {e}",
            success=False,
            errors=[str(e)],
        )

    try:
        # Step 3: Emit Python
        emitter = PythonEmitter()
        python_code = emitter.emit(ast)

    except Exception as e:
        return ConversionResult(
            python_code=f"# Emitter error: {e}",
            success=False,
            errors=[str(e)],
        )

    # Step 4: Validate (optional)
    if validate:
        try:
            python_ast.parse(python_code)
        except SyntaxError as e:
            warnings.append(f"Output has syntax error: {e}")
            # Try to add a comment to help debugging
            python_code = f"# WARNING: Output may have syntax errors\n{python_code}"

    return ConversionResult(
        python_code=python_code,
        success=len(errors) == 0,
        warnings=warnings,
        errors=errors,
    )


def convert_file(
    input_path: str,
    output_path: Optional[str] = None,
    validate: bool = True,
) -> ConversionResult:
    """
    Convert a Ruby file to Python.

    Args:
        input_path: Path to Ruby source file
        output_path: Optional path for Python output (if None, doesn't write)
        validate: Whether to validate output is valid Python

    Returns:
        ConversionResult with the Python code and metadata
    """
    input_path = Path(input_path)

    if not input_path.exists():
        return ConversionResult(
            python_code="",
            success=False,
            errors=[f"File not found: {input_path}"],
        )

    ruby_code = input_path.read_text(encoding='utf-8')

    result = convert_string(ruby_code, filename=str(input_path), validate=validate)

    if output_path and result.success:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(result.python_code, encoding='utf-8')

    return result


def convert_directory(
    input_dir: str,
    output_dir: str,
    recursive: bool = True,
    validate: bool = True,
) -> Tuple[int, int, List[str]]:
    """
    Convert all Ruby files in a directory.

    Args:
        input_dir: Source directory with Ruby files
        output_dir: Destination directory for Python files
        recursive: Whether to process subdirectories
        validate: Whether to validate output

    Returns:
        Tuple of (success_count, failure_count, list of failed files)
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    if recursive:
        ruby_files = list(input_path.rglob("*.rb"))
    else:
        ruby_files = list(input_path.glob("*.rb"))

    success_count = 0
    failure_count = 0
    failed_files = []

    for ruby_file in ruby_files:
        # Calculate output path
        relative = ruby_file.relative_to(input_path)
        python_file = output_path / relative.with_suffix('.py')

        result = convert_file(str(ruby_file), str(python_file), validate=validate)

        if result.success:
            success_count += 1
            if result.warnings:
                print(f"  Warnings for {ruby_file}:")
                for warning in result.warnings:
                    print(f"    - {warning}")
        else:
            failure_count += 1
            failed_files.append(str(ruby_file))
            print(f"  Failed: {ruby_file}")
            for error in result.errors:
                print(f"    - {error}")

    return success_count, failure_count, failed_files


# =============================================================================
# CLI Interface
# =============================================================================

def main():
    """Command-line interface for the converter."""
    parser = argparse.ArgumentParser(
        description="Convert Ruby source code to Python",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s file.rb                    Convert and print to stdout
  %(prog)s file.rb -o output.py       Convert and write to file
  %(prog)s -d src/ -o out/            Convert entire directory
  %(prog)s file.rb --no-validate      Skip Python syntax validation
        """,
    )

    parser.add_argument(
        "input",
        help="Ruby file or directory to convert",
    )

    parser.add_argument(
        "-o", "--output",
        help="Output file or directory",
    )

    parser.add_argument(
        "-d", "--directory",
        action="store_true",
        help="Treat input as directory",
    )

    parser.add_argument(
        "-r", "--recursive",
        action="store_true",
        default=True,
        help="Process directories recursively (default: True)",
    )

    parser.add_argument(
        "--no-validate",
        action="store_true",
        help="Skip Python syntax validation",
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output",
    )

    parser.add_argument(
        "--tokens",
        action="store_true",
        help="Print tokens instead of converting (for debugging)",
    )

    parser.add_argument(
        "--ast",
        action="store_true",
        help="Print AST instead of converting (for debugging)",
    )

    args = parser.parse_args()

    validate = not args.no_validate

    # Handle debug modes
    if args.tokens:
        ruby_code = Path(args.input).read_text()
        tokens = tokenize(ruby_code)
        for token in tokens:
            print(token)
        return 0

    if args.ast:
        ruby_code = Path(args.input).read_text()
        ast = parse(ruby_code)
        _print_ast(ast)
        return 0

    # Directory mode
    if args.directory:
        if not args.output:
            print("Error: Output directory required for directory mode", file=sys.stderr)
            return 1

        print(f"Converting directory: {args.input} → {args.output}")
        success, failure, failed = convert_directory(
            args.input,
            args.output,
            recursive=args.recursive,
            validate=validate,
        )
        print(f"\nResults: {success} succeeded, {failure} failed")
        if failed:
            print("Failed files:")
            for f in failed:
                print(f"  - {f}")
        return 0 if failure == 0 else 1

    # Single file mode
    result = convert_file(args.input, args.output, validate=validate)

    if args.verbose:
        print(f"# Converted from: {args.input}", file=sys.stderr)
        if result.warnings:
            for warning in result.warnings:
                print(f"# Warning: {warning}", file=sys.stderr)
        if result.todo_count > 0:
            print(f"# Contains {result.todo_count} TODO items", file=sys.stderr)

    if not args.output:
        print(result.python_code)

    if not result.success:
        for error in result.errors:
            print(f"Error: {error}", file=sys.stderr)
        return 1

    return 0


def _print_ast(node, indent=0):
    """Pretty-print an AST node (for debugging)."""
    prefix = "  " * indent
    class_name = node.__class__.__name__

    # Get attributes
    attrs = []
    for key, value in node.__dict__.items():
        if key.startswith('_') or key in ('line', 'column'):
            continue
        if isinstance(value, list):
            if value and hasattr(value[0], '__dict__'):
                continue  # Will print children separately
            attrs.append(f"{key}={value!r}")
        elif hasattr(value, '__dict__'):
            continue  # Will print as child
        else:
            attrs.append(f"{key}={value!r}")

    attr_str = ", ".join(attrs)
    print(f"{prefix}{class_name}({attr_str})")

    # Print children
    for key, value in node.__dict__.items():
        if key.startswith('_') or key in ('line', 'column'):
            continue
        if isinstance(value, list) and value and hasattr(value[0], '__dict__'):
            print(f"{prefix}  {key}:")
            for item in value:
                _print_ast(item, indent + 2)
        elif hasattr(value, '__dict__') and value is not None:
            print(f"{prefix}  {key}:")
            _print_ast(value, indent + 2)


if __name__ == "__main__":
    sys.exit(main())
