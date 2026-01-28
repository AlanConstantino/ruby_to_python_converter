"""
Ruby to Python Method and Operator Mappings

This module contains the translation tables and special handlers for
converting Ruby constructs to Python.

=============================================================================
HOW TO ADD A NEW METHOD MAPPING
=============================================================================

## Simple Rename

If a Ruby method just needs to be renamed in Python, add it to
RUBY_TO_PYTHON_METHODS:

```python
RUBY_TO_PYTHON_METHODS = {
    ...
    'ruby_method': 'python_method',  # Add this line
}
```

## Special Handling

If a Ruby method needs complex transformation (like .each → for loop),
add it to SPECIAL_HANDLERS:

```python
def handle_my_method(emitter, node):
    '''
    Convert Ruby .my_method to Python equivalent.

    Ruby: obj.my_method { |x| ... }
    Python: for x in obj: ...
    '''
    # Return the Python code, or None to fall back to default handling
    receiver = emitter._visit(node.receiver)
    # ... build Python code ...
    return python_code

SPECIAL_HANDLERS = {
    ...
    'my_method': handle_my_method,  # Add this line
}
```

=============================================================================
"""

from typing import Dict, Callable, Optional, Any, TYPE_CHECKING

if TYPE_CHECKING:
    from .emitter import PythonEmitter
    from .ast_nodes import CallNode


# =============================================================================
# Method Name Translations
# =============================================================================
# Simple Ruby → Python method name mappings
# Used when the method just needs renaming without structural changes

RUBY_TO_PYTHON_METHODS: Dict[str, str] = {
    # String methods
    'to_s': '__str__',
    'to_str': '__str__',
    'to_i': '__int__',
    'to_f': '__float__',
    'to_a': 'list',
    'to_h': 'dict',
    'length': '__len__',
    'size': '__len__',
    'chars': 'list',
    'bytes': 'bytes',
    'upcase': 'upper',
    'downcase': 'lower',
    'capitalize': 'capitalize',
    'strip': 'strip',
    'lstrip': 'lstrip',
    'rstrip': 'rstrip',
    'chomp': 'rstrip',
    'chop': '__getitem__(slice(None, -1))',  # Special case
    'reverse': '__reversed__',
    'split': 'split',
    'join': 'join',
    'replace': 'replace',
    'gsub': 'replace',  # Note: gsub with regex needs special handling
    'sub': 'replace',   # Note: sub with regex needs special handling
    'include?': '__contains__',
    'start_with?': 'startswith',
    'end_with?': 'endswith',
    'index': 'find',
    'rindex': 'rfind',
    'count': 'count',
    'center': 'center',
    'ljust': 'ljust',
    'rjust': 'rjust',

    # Array/List methods
    'push': 'append',
    'pop': 'pop',
    'shift': 'pop(0)',  # Different signature
    'unshift': 'insert(0, ...)',  # Different signature
    'first': '[0]',
    'last': '[-1]',
    'flatten': 'flatten',  # Needs custom implementation
    'compact': '[x for x in ... if x is not None]',  # Needs special handling
    'uniq': 'list(set(...))',  # Needs special handling
    'sort': 'sorted',
    'sort!': 'sort',
    'reverse!': 'reverse',
    'shuffle': 'random.shuffle',  # Needs import
    'sample': 'random.choice',  # Needs import
    'take': '__getitem__(slice(...))',
    'drop': '__getitem__(slice(...))',
    'zip': 'zip',

    # Hash/Dict methods
    'keys': 'keys',
    'values': 'values',
    'merge': 'update',  # Note: merge returns new hash
    'merge!': 'update',
    'delete': 'pop',
    'has_key?': '__contains__',
    'has_value?': '__contains__',  # For values
    'fetch': 'get',
    'store': '__setitem__',
    'invert': '{v: k for k, v in ...items()}',  # Needs special handling

    # Numeric methods
    'abs': 'abs',
    'ceil': 'math.ceil',
    'floor': 'math.floor',
    'round': 'round',
    'even?': '% 2 == 0',  # Needs special handling
    'odd?': '% 2 == 1',   # Needs special handling
    'zero?': '== 0',      # Needs special handling
    'positive?': '> 0',   # Needs special handling
    'negative?': '< 0',   # Needs special handling
    'between?': 'between',  # Needs special handling

    # Object methods
    'class': '__class__',
    'is_a?': 'isinstance',
    'kind_of?': 'isinstance',
    'instance_of?': 'type(...) ==',  # Needs special handling
    'respond_to?': 'hasattr',
    'send': 'getattr(...)()',  # Needs special handling
    'method': 'getattr',
    'dup': 'copy.copy',
    'clone': 'copy.deepcopy',
    'freeze': '# frozen',  # No direct equivalent
    'frozen?': '# check frozen',  # No direct equivalent
    'nil?': 'is None',
    'object_id': 'id',
    'hash': '__hash__',
    'eql?': '__eq__',
    'equal?': 'is',

    # I/O methods
    'puts': 'print',
    'print': 'print(..., end="")',
    'p': 'print(repr(...))',
    'gets': 'input',
    'read': 'read',
    'write': 'write',
    'close': 'close',
    'closed?': 'closed',

    # File methods
    'exist?': 'os.path.exists',
    'exists?': 'os.path.exists',
    'directory?': 'os.path.isdir',
    'file?': 'os.path.isfile',
    'dirname': 'os.path.dirname',
    'basename': 'os.path.basename',
    'extname': 'os.path.splitext(...)[1]',
    'expand_path': 'os.path.abspath',
    'join': 'os.path.join',

    # Exception methods
    'message': 'args[0]',
    'backtrace': '__traceback__',

    # Range methods
    'cover?': '__contains__',
    'min': 'min',
    'max': 'max',

    # Time/Date methods
    'now': 'datetime.now',
    'today': 'date.today',
    'year': 'year',
    'month': 'month',
    'day': 'day',
    'hour': 'hour',
    'min': 'minute',
    'sec': 'second',
    'strftime': 'strftime',
    'strptime': 'strptime',
}


# =============================================================================
# Operator Translations
# =============================================================================

RUBY_TO_PYTHON_OPERATORS: Dict[str, str] = {
    # Most operators are the same
    '&&': 'and',
    '||': 'or',
    '!': 'not ',  # Note: space after 'not'

    # These are handled specially in the emitter
    '<=>': '_cmp',  # Spaceship operator
    '===': '==',    # Case equality (simplified)
    '=~': 're.search',  # Regex match
    '!~': 'not re.search',  # Negative regex match
}


# =============================================================================
# Special Method Handlers
# =============================================================================
# These are called when a method needs more than simple renaming


def handle_nil_check(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .nil? method."""
    receiver = emitter._visit(node.receiver)
    return f"({receiver} is None)"


def handle_empty_check(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .empty? method."""
    receiver = emitter._visit(node.receiver)
    return f"(len({receiver}) == 0)"


def handle_any_check(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .any? method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        # With block: any? { |x| condition }
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            cond = emitter._visit(node.block.body[0])
            return f"any({cond} for {var} in {receiver})"
    return f"bool({receiver})"


def handle_all_check(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .all? method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            cond = emitter._visit(node.block.body[0])
            return f"all({cond} for {var} in {receiver})"
    return f"all({receiver})"


def handle_none_check(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .none? method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            cond = emitter._visit(node.block.body[0])
            return f"not any({cond} for {var} in {receiver})"
    return f"not any({receiver})"


def handle_find(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .find method (returns first matching element)."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            cond = emitter._visit(node.block.body[0])
            return f"next(({var} for {var} in {receiver} if {cond}), None)"
    return None  # Fall back to default


def handle_reduce(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .reduce/.inject method."""
    receiver = emitter._visit(node.receiver)
    emitter._add_import('functools', 'reduce')

    if node.block and len(node.block.params) >= 2:
        acc = node.block.params[0].name
        item = node.block.params[1].name
        if len(node.block.body) == 1:
            expr = emitter._visit(node.block.body[0])
            lambda_expr = f"lambda {acc}, {item}: {expr}"
            if node.arguments:
                initial = emitter._visit(node.arguments[0])
                return f"reduce({lambda_expr}, {receiver}, {initial})"
            return f"reduce({lambda_expr}, {receiver})"
    return None


def handle_tap(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """
    Handle .tap method (yields self to block, returns self).

    Ruby: obj.tap { |x| puts x }
    Python: (lambda x: (print(x), x)[1])(obj)

    For simple cases, we can inline. For complex, emit helper.
    """
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            body = emitter._visit(node.block.body[0])
            return f"(lambda {var}: ({body}, {var})[1])({receiver})"
    return None


def handle_then(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """
    Handle .then/.yield_self method (passes self to block, returns result).

    Ruby: obj.then { |x| x + 1 }
    Python: (lambda x: x + 1)(obj)
    """
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            body = emitter._visit(node.block.body[0])
            return f"(lambda {var}: {body})({receiver})"
    return None


def handle_flat_map(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .flat_map method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            expr = emitter._visit(node.block.body[0])
            return f"[item for {var} in {receiver} for item in {expr}]"
    return None


def handle_partition(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .partition method (splits into two arrays based on condition)."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            cond = emitter._visit(node.block.body[0])
            # Returns tuple of (matches, non-matches)
            return (f"([{var} for {var} in {receiver} if {cond}], "
                   f"[{var} for {var} in {receiver} if not ({cond})])")
    return None


def handle_group_by(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .group_by method."""
    receiver = emitter._visit(node.receiver)
    emitter._add_import('itertools', 'groupby')
    emitter._add_import('collections', 'defaultdict')

    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            key_expr = emitter._visit(node.block.body[0])
            # Use defaultdict for grouping
            return (f"{{k: list(v) for k, v in groupby("
                   f"sorted({receiver}, key=lambda {var}: {key_expr}), "
                   f"key=lambda {var}: {key_expr})}}")
    return None


def handle_sort_by(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .sort_by method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            key_expr = emitter._visit(node.block.body[0])
            return f"sorted({receiver}, key=lambda {var}: {key_expr})"
    return None


def handle_max_by(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .max_by method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            key_expr = emitter._visit(node.block.body[0])
            return f"max({receiver}, key=lambda {var}: {key_expr})"
    return None


def handle_min_by(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .min_by method."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            key_expr = emitter._visit(node.block.body[0])
            return f"min({receiver}, key=lambda {var}: {key_expr})"
    return None


def handle_compact(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .compact method (removes nil values)."""
    receiver = emitter._visit(node.receiver)
    return f"[x for x in {receiver} if x is not None]"


def handle_uniq(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .uniq method (removes duplicates)."""
    receiver = emitter._visit(node.receiver)
    if node.block:
        var = node.block.params[0].name if node.block.params else "_"
        if len(node.block.body) == 1:
            key_expr = emitter._visit(node.block.body[0])
            return f"list({{(lambda {var}: {key_expr})(x): x for x in {receiver}[::-1]}}.values())[::-1]"
    return f"list(dict.fromkeys({receiver}))"


def handle_flatten(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .flatten method."""
    receiver = emitter._visit(node.receiver)
    depth = "None"
    if node.arguments:
        depth = emitter._visit(node.arguments[0])
    # Simple one-level flatten
    if depth == "1" or depth == "None":
        return f"[item for sublist in {receiver} for item in (sublist if isinstance(sublist, list) else [sublist])]"
    return None


def handle_zip(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .zip method."""
    receiver = emitter._visit(node.receiver)
    if node.arguments:
        others = ', '.join(emitter._visit(a) for a in node.arguments)
        return f"list(zip({receiver}, {others}))"
    return f"list(zip({receiver}))"


def handle_take(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .take method."""
    receiver = emitter._visit(node.receiver)
    if node.arguments:
        n = emitter._visit(node.arguments[0])
        return f"{receiver}[:{n}]"
    return None


def handle_drop(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .drop method."""
    receiver = emitter._visit(node.receiver)
    if node.arguments:
        n = emitter._visit(node.arguments[0])
        return f"{receiver}[{n}:]"
    return None


def handle_respond_to(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .respond_to? method."""
    receiver = emitter._visit(node.receiver)
    if node.arguments:
        method_name = emitter._visit(node.arguments[0])
        return f"hasattr({receiver}, {method_name})"
    return None


def handle_is_a(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .is_a? / .kind_of? method."""
    receiver = emitter._visit(node.receiver)
    if node.arguments:
        type_name = emitter._visit(node.arguments[0])
        return f"isinstance({receiver}, {type_name})"
    return None


def handle_to_s(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .to_s method."""
    receiver = emitter._visit(node.receiver)
    return f"str({receiver})"


def handle_to_i(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .to_i method."""
    receiver = emitter._visit(node.receiver)
    return f"int({receiver})"


def handle_to_f(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .to_f method."""
    receiver = emitter._visit(node.receiver)
    return f"float({receiver})"


def handle_puts(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle puts method."""
    if node.arguments:
        args = ', '.join(emitter._visit(a) for a in node.arguments)
        return f"{emitter._indent()}print({args})"
    return f"{emitter._indent()}print()"


def handle_pack(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .pack method (binary packing)."""
    receiver = emitter._visit(node.receiver)
    emitter._add_import('struct')

    if node.arguments:
        # Try to translate Ruby pack format to Python struct format
        format_str = node.arguments[0]
        if hasattr(format_str, 'value'):
            # It's a string literal
            ruby_fmt = format_str.value
            py_fmt = _translate_pack_format(ruby_fmt)
            return f"struct.pack('{py_fmt}', *{receiver})"

    return f"struct.pack(..., *{receiver})  # TODO: Translate pack format"


def handle_unpack(emitter: 'PythonEmitter', node: 'CallNode') -> Optional[str]:
    """Handle .unpack method (binary unpacking)."""
    receiver = emitter._visit(node.receiver)
    emitter._add_import('struct')

    if node.arguments:
        format_str = node.arguments[0]
        if hasattr(format_str, 'value'):
            ruby_fmt = format_str.value
            py_fmt = _translate_pack_format(ruby_fmt)
            return f"struct.unpack('{py_fmt}', {receiver})"

    return f"struct.unpack(..., {receiver})  # TODO: Translate unpack format"


def _translate_pack_format(ruby_fmt: str) -> str:
    """
    Translate Ruby pack/unpack format string to Python struct format.

    This is a simplified translation - Ruby has many more format options.
    """
    # Ruby → Python format mappings
    mappings = {
        'c': 'b',   # signed char
        'C': 'B',   # unsigned char
        's': 'h',   # signed short (native)
        'S': 'H',   # unsigned short (native)
        'l': 'i',   # signed long (native)
        'L': 'I',   # unsigned long (native)
        'q': 'q',   # signed long long
        'Q': 'Q',   # unsigned long long
        'n': '>H',  # unsigned short (network/big-endian)
        'N': '>I',  # unsigned long (network/big-endian)
        'v': '<H',  # unsigned short (little-endian)
        'V': '<I',  # unsigned long (little-endian)
        'f': 'f',   # float
        'd': 'd',   # double
        'a': 's',   # ASCII string (padded with null)
        'A': 's',   # ASCII string (padded with space)
        'Z': 's',   # null-terminated string
    }

    result = []
    i = 0
    while i < len(ruby_fmt):
        char = ruby_fmt[i]
        if char in mappings:
            result.append(mappings[char])
        elif char.isdigit():
            result.append(char)
        elif char == '*':
            result.append('*')
        elif char == '<':
            result.append('<')
        elif char == '>':
            result.append('>')
        else:
            result.append(char)  # Pass through unknown
        i += 1

    return ''.join(result)


# =============================================================================
# Special Handlers Registry
# =============================================================================

SPECIAL_HANDLERS: Dict[str, Callable[['PythonEmitter', 'CallNode'], Optional[str]]] = {
    # Predicate methods
    'nil?': handle_nil_check,
    'empty?': handle_empty_check,
    'any?': handle_any_check,
    'all?': handle_all_check,
    'none?': handle_none_check,

    # Enumerable methods
    'find': handle_find,
    'detect': handle_find,  # alias
    'reduce': handle_reduce,
    'inject': handle_reduce,  # alias
    'tap': handle_tap,
    'then': handle_then,
    'yield_self': handle_then,  # alias
    'flat_map': handle_flat_map,
    'collect_concat': handle_flat_map,  # alias
    'partition': handle_partition,
    'group_by': handle_group_by,
    'sort_by': handle_sort_by,
    'max_by': handle_max_by,
    'min_by': handle_min_by,

    # Array methods
    'compact': handle_compact,
    'uniq': handle_uniq,
    'flatten': handle_flatten,
    'zip': handle_zip,
    'take': handle_take,
    'drop': handle_drop,

    # Type checking
    'respond_to?': handle_respond_to,
    'is_a?': handle_is_a,
    'kind_of?': handle_is_a,

    # Type conversion
    'to_s': handle_to_s,
    'to_i': handle_to_i,
    'to_f': handle_to_f,

    # I/O
    'puts': handle_puts,

    # Binary
    'pack': handle_pack,
    'unpack': handle_unpack,
}


# =============================================================================
# Public Functions
# =============================================================================

def translate_method_name(ruby_name: str) -> str:
    """
    Translate a Ruby method name to Python.

    Args:
        ruby_name: The Ruby method name

    Returns:
        The Python method name (or original if no mapping)
    """
    # Handle ? and ! suffixes
    if ruby_name.endswith('?'):
        base = ruby_name[:-1]
        if base in RUBY_TO_PYTHON_METHODS:
            return RUBY_TO_PYTHON_METHODS[base]
        return f"is_{base}"

    if ruby_name.endswith('!'):
        base = ruby_name[:-1]
        if base in RUBY_TO_PYTHON_METHODS:
            return RUBY_TO_PYTHON_METHODS[base]
        return base  # Just remove the !

    return RUBY_TO_PYTHON_METHODS.get(ruby_name, ruby_name)


def translate_operator(ruby_op: str) -> str:
    """
    Translate a Ruby operator to Python.

    Args:
        ruby_op: The Ruby operator

    Returns:
        The Python operator
    """
    return RUBY_TO_PYTHON_OPERATORS.get(ruby_op, ruby_op)


def needs_special_handling(method_name: str) -> bool:
    """Check if a method needs special handling."""
    return method_name in SPECIAL_HANDLERS


def get_special_handler(method_name: str) -> Optional[Callable]:
    """Get the special handler for a method."""
    return SPECIAL_HANDLERS.get(method_name)
