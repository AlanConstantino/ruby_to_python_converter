"""
Python Code Emitter

This module transforms the Ruby AST into Python source code.

=============================================================================
HOW THE EMITTER WORKS
=============================================================================

The emitter uses the Visitor pattern to walk the AST and generate Python code.
Each visit_* method handles one type of AST node and returns a Python string.

The emitter tracks:
- Indentation level (for proper Python formatting)
- Class context (for self. prefix decisions)
- Method context (for return handling)

=============================================================================
HOW TO ADD SUPPORT FOR A NEW NODE TYPE
=============================================================================

1. In ast_nodes.py, ensure the node class exists with accept() method

2. Add a visit_* method here:

```python
def visit_my_node(self, node: MyNode) -> str:
    '''
    Convert MyNode to Python.

    Ruby: some_ruby_syntax
    Python: corresponding_python_syntax
    '''
    # Generate Python code
    result = ...
    return result
```

3. The method should return a string of Python code

4. Use helper methods:
   - self._indent(): Get current indentation string
   - self._emit_block(): Emit an indented block
   - self._visit(): Visit a child node
   - self._emit_statements(): Emit a list of statements

Example - Adding support for a retry statement:

```python
def visit_retry(self, node: RetryNode) -> str:
    '''
    Convert retry to Python.

    Ruby: retry
    Python: continue  # In a loop context, or raise for re-raise
    '''
    # In Ruby, retry restarts a begin block or loop
    # Python doesn't have direct equivalent
    return f"{self._indent()}continue  # TODO: Ruby 'retry' - verify behavior"
```

=============================================================================
RUBY TO PYTHON MAPPING PRINCIPLES
=============================================================================

1. Instance variables (@foo) → self._foo (underscore prefix convention)
2. Class variables (@@foo) → cls._foo or ClassName._foo
3. Symbols (:foo) → "foo" (strings) or Enum members
4. Blocks → Lambdas, comprehensions, or for loops depending on method
5. attr_accessor → @property decorator
6. nil → None
7. true/false → True/False
8. elsif → elif
9. unless → if not
10. Method calls without parens → Add parens

=============================================================================
"""

from typing import List, Optional, Any

from .ast_nodes import (
    ASTNode, ASTVisitor, ProgramNode, ClassNode, ModuleNode, MethodNode,
    ParameterNode, AssignmentNode, MultiAssignmentNode, IfNode, CaseNode,
    WhenClause, WhileNode, ForNode, BeginNode, RescueClause, ReturnNode,
    BreakNode, NextNode, RequireNode, AttrAccessorNode, RaiseNode,
    BinaryOpNode, UnaryOpNode, CallNode, IndexNode, RangeNode, TernaryNode,
    IntegerNode, FloatNode, StringNode, SymbolNode, ArrayNode, HashNode,
    RegexpNode, NilNode, BooleanNode, SelfNode,
    IdentifierNode, InstanceVarNode, ClassVarNode, GlobalVarNode,
    ConstantNode, ScopeResolutionNode,
    BlockNode, LambdaNode, YieldNode, SuperNode, AliasNode, SplatNode,
    CommentNode, UnknownNode,
)

from .ruby_mappings import (
    RUBY_TO_PYTHON_METHODS,
    translate_method_name,
    translate_operator,
    needs_special_handling,
    get_special_handler,
)


class PythonEmitter(ASTVisitor):
    """
    Transforms Ruby AST to Python source code.

    Usage:
        emitter = PythonEmitter()
        python_code = emitter.emit(ast)

    Configuration:
        emitter = PythonEmitter(
            indent_size=4,          # Spaces per indent level
            use_type_hints=True,    # Add type hints where inferrable
        )
    """

    def __init__(self, indent_size: int = 4, use_type_hints: bool = False):
        """
        Initialize the emitter.

        Args:
            indent_size: Number of spaces per indentation level
            use_type_hints: Whether to add type hints
        """
        self.indent_size = indent_size
        self.use_type_hints = use_type_hints

        # State tracking
        self._indent_level = 0
        self._in_class = False
        self._class_name = ""
        self._in_method = False
        self._method_is_classmethod = False

        # Track imports needed
        self._imports: set = set()

        # Output buffer
        self._output: List[str] = []

    def emit(self, ast: ProgramNode) -> str:
        """
        Generate Python code from AST.

        Args:
            ast: The root ProgramNode

        Returns:
            Python source code string
        """
        self._imports = set()
        self._output = []

        # Visit the AST
        result = self.visit_program(ast)

        # Prepend imports if any
        if self._imports:
            import_lines = sorted(self._imports)
            result = '\n'.join(import_lines) + '\n\n' + result

        return result

    # =========================================================================
    # Helper Methods
    # =========================================================================

    def _indent(self) -> str:
        """Get the current indentation string."""
        return ' ' * (self._indent_level * self.indent_size)

    def _visit(self, node: ASTNode) -> str:
        """Visit a node and return its Python representation."""
        if node is None:
            return ""
        return node.accept(self)

    def _emit_statements(self, statements: List[ASTNode], separator: str = '\n') -> str:
        """Emit a list of statements."""
        if not statements:
            return f"{self._indent()}pass"

        lines = []
        for stmt in statements:
            result = self._visit(stmt)
            if result:
                # Ensure statement-level expressions are properly indented
                # Check if result already has indentation (statement-level methods add it)
                stripped = result.lstrip()
                if result == stripped and not result.startswith('#'):
                    # No leading whitespace - this is an expression used as statement
                    result = f"{self._indent()}{result}"
                lines.append(result)

        return separator.join(lines) if lines else f"{self._indent()}pass"

    def _emit_block(self, statements: List[ASTNode]) -> str:
        """Emit an indented block of statements."""
        self._indent_level += 1
        result = self._emit_statements(statements)
        self._indent_level -= 1
        return result

    def _add_import(self, module: str, name: str = None) -> None:
        """Add an import to the imports set."""
        if name:
            self._imports.add(f"from {module} import {name}")
        else:
            self._imports.add(f"import {module}")

    def _ruby_string_to_python(self, s: str) -> str:
        """Convert Ruby string (possibly with interpolation) to Python f-string."""
        if '#{' not in s:
            # Simple string - just ensure proper escaping
            return repr(s)

        # Has interpolation - convert to f-string
        # We need to convert Ruby expressions inside #{} to Python
        import re
        
        def convert_interpolation(match):
            expr = match.group(1)
            # Convert instance variables @foo to self._foo
            expr = re.sub(r'@(\w+)', r'self._\1', expr)
            # Convert class variables @@foo to cls._foo or ClassName._foo
            expr = re.sub(r'@@(\w+)', r'self.__class__._\1', expr)
            return '{' + expr + '}'
        
        # Escape any existing braces that aren't part of interpolation
        result = s.replace('{', '{{').replace('}', '}}')
        # Now convert #{...} back to {...} with Ruby-to-Python conversion
        result = re.sub(r'#\{\{([^}]+)\}\}', lambda m: convert_interpolation(type('M', (), {'group': lambda self, n: m.group(1)})()), result)
        # Also handle the original pattern if escaping didn't apply
        result = re.sub(r'#\{([^}]+)\}', convert_interpolation, result)
        return f'f"{result}"'

    def _sanitize_identifier(self, name: str) -> str:
        """Convert Ruby identifier to valid Python identifier."""
        # Remove ? and ! suffixes, convert to Python conventions
        if name.endswith('?'):
            name = 'is_' + name[:-1]
        elif name.endswith('!'):
            name = name[:-1] + '_bang'

        # Replace invalid characters
        name = name.replace('-', '_')

        # Handle Python keywords
        python_keywords = {
            'and', 'as', 'assert', 'async', 'await', 'break', 'class',
            'continue', 'def', 'del', 'elif', 'else', 'except', 'finally',
            'for', 'from', 'global', 'if', 'import', 'in', 'is', 'lambda',
            'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
            'while', 'with', 'yield', 'None', 'True', 'False',
        }
        if name in python_keywords:
            name = name + '_'

        return name

    # =========================================================================
    # Program Structure
    # =========================================================================

    def visit_program(self, node: ProgramNode) -> str:
        """Emit the entire program."""
        return self._emit_statements(node.statements, separator='\n\n')

    def visit_class(self, node: ClassNode) -> str:
        """
        Emit class definition.

        Ruby:
            class Foo < Bar
              ...
            end

        Python:
            class Foo(Bar):
                ...
        """
        old_in_class = self._in_class
        old_class_name = self._class_name
        self._in_class = True
        self._class_name = node.name

        # Handle scope resolution in name
        name = node.name.replace('::', '_')

        # Superclass
        superclass = ""
        if node.superclass:
            superclass = f"({self._visit(node.superclass)})"

        header = f"{self._indent()}class {name}{superclass}:"

        # Body
        body = self._emit_block(node.body) if node.body else f"{self._indent()}    pass"

        self._in_class = old_in_class
        self._class_name = old_class_name

        return f"{header}\n{body}"

    def visit_module(self, node: ModuleNode) -> str:
        """
        Emit module definition.

        Ruby modules become Python classes (could also be plain modules).
        Using class allows for the mixin pattern.
        """
        old_in_class = self._in_class
        old_class_name = self._class_name
        self._in_class = True
        self._class_name = node.name

        name = node.name.replace('::', '_')
        header = f"{self._indent()}class {name}:"
        body = self._emit_block(node.body) if node.body else f"{self._indent()}    pass"

        self._in_class = old_in_class
        self._class_name = old_class_name

        return f"{header}\n{body}"

    def visit_method(self, node: MethodNode) -> str:
        """
        Emit method definition.

        Ruby:
            def foo(a, b = 1)
              ...
            end

        Python:
            def foo(self, a, b=1):
                ...
        """
        old_in_method = self._in_method
        old_is_classmethod = self._method_is_classmethod
        self._in_method = True
        self._method_is_classmethod = node.is_singleton

        name = self._sanitize_identifier(node.name)

        # Build parameter list
        params = []

        # Add self/cls for instance/class methods
        if self._in_class:
            if node.is_singleton:
                params.append('cls')
            else:
                params.append('self')

        # Add regular parameters
        for param in node.params:
            params.append(self._visit(param))

        param_str = ', '.join(params)

        # Decorator for class methods
        decorator = ""
        if node.is_singleton and self._in_class:
            decorator = f"{self._indent()}@classmethod\n"

        header = f"{decorator}{self._indent()}def {name}({param_str}):"

        # Body
        if node.body:
            body = self._emit_block(node.body)
        else:
            body = f"{self._indent()}    pass"

        self._in_method = old_in_method
        self._method_is_classmethod = old_is_classmethod

        return f"{header}\n{body}"

    def visit_parameter(self, node: ParameterNode) -> str:
        """Emit method parameter."""
        name = self._sanitize_identifier(node.name)

        if node.is_block:
            return f"{name}=None"  # Block params become optional callable
        if node.is_double_splat:
            return f"**{name}"
        if node.is_splat:
            return f"*{name}"
        if node.default:
            default = self._visit(node.default)
            return f"{name}={default}"
        return name

    # =========================================================================
    # Statements
    # =========================================================================

    def visit_assignment(self, node: AssignmentNode) -> str:
        """Emit assignment."""
        target = self._visit(node.target)
        value = self._visit(node.value)

        # Handle compound assignment operators
        if node.operator == '||=':
            # Ruby: x ||= y means x = x || y (assign if nil/false)
            return f"{self._indent()}{target} = {target} if {target} is not None else {value}"
        elif node.operator == '&&=':
            # Ruby: x &&= y means x = x && y (assign if truthy)
            return f"{self._indent()}{target} = {value} if {target} else {target}"

        return f"{self._indent()}{target} {node.operator} {value}"

    def visit_multi_assignment(self, node: MultiAssignmentNode) -> str:
        """Emit multiple assignment."""
        targets = ', '.join(self._visit(t) for t in node.targets)
        value = self._visit(node.value)
        return f"{self._indent()}{targets} = {value}"

    def visit_if(self, node: IfNode) -> str:
        """
        Emit if statement.

        Ruby:
            if x
              ...
            elsif y
              ...
            else
              ...
            end

        Python:
            if x:
                ...
            elif y:
                ...
            else:
                ...
        """
        keyword = "if not" if node.is_unless else "if"
        condition = self._visit(node.condition)

        lines = [f"{self._indent()}{keyword} {condition}:"]
        lines.append(self._emit_block(node.then_body))

        for elsif_cond, elsif_body in node.elsif_clauses:
            lines.append(f"{self._indent()}elif {self._visit(elsif_cond)}:")
            lines.append(self._emit_block(elsif_body))

        if node.else_body:
            lines.append(f"{self._indent()}else:")
            lines.append(self._emit_block(node.else_body))

        return '\n'.join(lines)

    def visit_case(self, node: CaseNode) -> str:
        """
        Emit case statement.

        Ruby:
            case x
            when 1 then ...
            when 2, 3 then ...
            else ...
            end

        Python 3.10+:
            match x:
                case 1: ...
                case 2 | 3: ...
                case _: ...

        Python 3.9 (our target):
            if x == 1:
                ...
            elif x in (2, 3):
                ...
            else:
                ...
        """
        if not node.expression:
            # case without expression - each when is a boolean test
            return self._emit_case_without_expr(node)

        expr = self._visit(node.expression)
        lines = []

        for i, when_clause in enumerate(node.when_clauses):
            conditions = when_clause.conditions
            if len(conditions) == 1:
                cond_str = f"{expr} == {self._visit(conditions[0])}"
            else:
                values = ', '.join(self._visit(c) for c in conditions)
                cond_str = f"{expr} in ({values})"

            keyword = "if" if i == 0 else "elif"
            lines.append(f"{self._indent()}{keyword} {cond_str}:")
            lines.append(self._emit_block(when_clause.body))

        if node.else_body:
            lines.append(f"{self._indent()}else:")
            lines.append(self._emit_block(node.else_body))

        return '\n'.join(lines)

    def _emit_case_without_expr(self, node: CaseNode) -> str:
        """Emit case statement without expression (each when is a test)."""
        lines = []

        for i, when_clause in enumerate(node.when_clauses):
            if len(when_clause.conditions) == 1:
                cond_str = self._visit(when_clause.conditions[0])
            else:
                conds = ' or '.join(self._visit(c) for c in when_clause.conditions)
                cond_str = f"({conds})"

            keyword = "if" if i == 0 else "elif"
            lines.append(f"{self._indent()}{keyword} {cond_str}:")
            lines.append(self._emit_block(when_clause.body))

        if node.else_body:
            lines.append(f"{self._indent()}else:")
            lines.append(self._emit_block(node.else_body))

        return '\n'.join(lines)

    def visit_when_clause(self, node: WhenClause) -> str:
        """This is handled by visit_case."""
        return ""

    def visit_while(self, node: WhileNode) -> str:
        """
        Emit while/until loop.

        Ruby until → Python while not
        """
        condition = self._visit(node.condition)
        if node.is_until:
            condition = f"not ({condition})"

        lines = [f"{self._indent()}while {condition}:"]
        lines.append(self._emit_block(node.body))

        return '\n'.join(lines)

    def visit_for(self, node: ForNode) -> str:
        """Emit for loop."""
        var = self._visit(node.variable)
        iterable = self._visit(node.iterable)

        lines = [f"{self._indent()}for {var} in {iterable}:"]
        lines.append(self._emit_block(node.body))

        return '\n'.join(lines)

    def visit_begin(self, node: BeginNode) -> str:
        """
        Emit begin/rescue/ensure block.

        Ruby:
            begin
              ...
            rescue SomeError => e
              ...
            ensure
              ...
            end

        Python:
            try:
                ...
            except SomeError as e:
                ...
            finally:
                ...
        """
        lines = [f"{self._indent()}try:"]
        lines.append(self._emit_block(node.body))

        for rescue in node.rescue_clauses:
            lines.append(self._visit(rescue))

        if node.else_body:
            # Python's try/except/else
            lines.append(f"{self._indent()}else:")
            lines.append(self._emit_block(node.else_body))

        if node.ensure_body:
            lines.append(f"{self._indent()}finally:")
            lines.append(self._emit_block(node.ensure_body))

        return '\n'.join(lines)

    def visit_rescue_clause(self, node: RescueClause) -> str:
        """Emit rescue (except) clause."""
        if node.exception_types:
            exc_types = ', '.join(self._visit(e) for e in node.exception_types)
            if len(node.exception_types) > 1:
                exc_types = f"({exc_types})"
        else:
            exc_types = "Exception"

        if node.variable:
            header = f"{self._indent()}except {exc_types} as {node.variable}:"
        else:
            header = f"{self._indent()}except {exc_types}:"

        body = self._emit_block(node.body)
        return f"{header}\n{body}"

    def visit_return(self, node: ReturnNode) -> str:
        """Emit return statement."""
        if node.value:
            return f"{self._indent()}return {self._visit(node.value)}"
        return f"{self._indent()}return"

    def visit_break(self, node: BreakNode) -> str:
        """Emit break statement."""
        if node.value:
            # Ruby break can return a value; Python can't
            return f"{self._indent()}# break with value: {self._visit(node.value)}\n{self._indent()}break"
        return f"{self._indent()}break"

    def visit_next(self, node: NextNode) -> str:
        """Emit next (continue) statement."""
        if node.value:
            return f"{self._indent()}# next with value: {self._visit(node.value)}\n{self._indent()}continue"
        return f"{self._indent()}continue"

    def visit_require(self, node: RequireNode) -> str:
        """
        Emit require as import.

        Ruby: require 'json'
        Python: import json

        Note: Path translation is approximate.
        """
        # Convert Ruby path to Python module name
        path = node.path.replace('/', '.').replace('-', '_')
        if path.endswith('.rb'):
            path = path[:-3]

        return f"{self._indent()}import {path}  # TODO: Verify import path"

    def visit_attr_accessor(self, node: AttrAccessorNode) -> str:
        """
        Emit attr_reader/writer/accessor as properties.

        Ruby:
            attr_accessor :foo, :bar

        Python:
            @property
            def foo(self):
                return self._foo

            @foo.setter
            def foo(self, value):
                self._foo = value
        """
        lines = []

        for name in node.names:
            safe_name = self._sanitize_identifier(name)

            if node.accessor_type in ('reader', 'accessor'):
                lines.append(f"{self._indent()}@property")
                lines.append(f"{self._indent()}def {safe_name}(self):")
                self._indent_level += 1
                lines.append(f"{self._indent()}return self._{safe_name}")
                self._indent_level -= 1
                lines.append("")

            if node.accessor_type in ('writer', 'accessor'):
                lines.append(f"{self._indent()}@{safe_name}.setter")
                lines.append(f"{self._indent()}def {safe_name}(self, value):")
                self._indent_level += 1
                lines.append(f"{self._indent()}self._{safe_name} = value")
                self._indent_level -= 1
                lines.append("")

        return '\n'.join(lines).rstrip()

    def visit_raise(self, node: RaiseNode) -> str:
        """Emit raise statement."""
        if not node.exception:
            return f"{self._indent()}raise"

        exc = self._visit(node.exception)
        if node.message:
            msg = self._visit(node.message)
            return f"{self._indent()}raise {exc}({msg})"
        return f"{self._indent()}raise {exc}"

    # =========================================================================
    # Expressions
    # =========================================================================

    def visit_binary_op(self, node: BinaryOpNode) -> str:
        """Emit binary operation."""
        left = self._visit(node.left)
        right = self._visit(node.right)
        op = translate_operator(node.operator)

        # Handle Ruby-specific operators
        if node.operator == '<=>':
            # Spaceship operator: returns -1, 0, or 1
            self._add_import('functools', 'cmp_to_key')
            return f"(({left} > {right}) - ({left} < {right}))"

        if node.operator == '===':
            # Case equality - depends on left operand type
            # For now, use ==
            return f"({left} == {right})"

        if node.operator in ('and', 'or'):
            op = node.operator  # Keep as Python keywords

        return f"({left} {op} {right})"

    def visit_unary_op(self, node: UnaryOpNode) -> str:
        """Emit unary operation."""
        operand = self._visit(node.operand)
        op = node.operator

        if op == 'not':
            return f"(not {operand})"
        if op == '!':
            return f"(not {operand})"

        return f"({op}{operand})"

    def visit_call(self, node: CallNode) -> str:
        """
        Emit method call.

        This is one of the most complex methods because Ruby method calls
        can translate to many different Python constructs.
        """
        method_name = node.method

        # Check for special handling (like .each → for loop)
        if needs_special_handling(method_name):
            handler = get_special_handler(method_name)
            result = handler(self, node)
            if result:
                return result

        # Translate method name
        py_method = translate_method_name(method_name)

        # Build argument list
        args = ', '.join(self._visit(arg) for arg in node.arguments)

        # Build the call
        if node.receiver:
            receiver = self._visit(node.receiver)
            if node.safe_navigation:
                # Safe navigation: obj&.method → obj.method if obj else None
                call = f"({receiver}.{py_method}({args}) if {receiver} is not None else None)"
            else:
                call = f"{receiver}.{py_method}({args})"
        else:
            call = f"{py_method}({args})"

        # Handle block - depends on context
        if node.block:
            return self._emit_call_with_block(call, node)

        # Check if this is a statement
        if self._indent_level > 0 or not node.receiver:
            return f"{self._indent()}{call}"
        return call

    def _emit_call_with_block(self, call: str, node: CallNode) -> str:
        """Handle method call with block."""
        method = node.method

        # Common block methods that become loops/comprehensions
        if method == 'each':
            return self._emit_each(node)
        if method in ('each_byte', 'each_char', 'each_line'):
            return self._emit_each_iterator(node, method)
        if method == 'map':
            return self._emit_map(node)
        if method == 'select':
            return self._emit_select(node)
        if method == 'reject':
            return self._emit_reject(node)
        if method == 'each_with_index':
            return self._emit_each_with_index(node)
        if method == 'times':
            return self._emit_times(node)

        # Generic block handling - pass as lambda
        block = node.block
        params = ', '.join(p.name for p in block.params)
        if len(block.body) == 1:
            body = self._visit(block.body[0])
            lambda_expr = f"lambda {params}: {body}" if params else f"lambda: {body}"
        else:
            # Multi-line block - emit as function definition
            return self._emit_block_as_function(call, node)

        return f"{call.rstrip(')')}, {lambda_expr})" if ')' in call else f"{call}({lambda_expr})"

    def _emit_each(self, node: CallNode) -> str:
        """Convert .each { |x| ... } to for loop."""
        receiver = self._visit(node.receiver)
        block = node.block

        if block.params:
            var = ', '.join(p.name for p in block.params)
        else:
            var = "_"

        lines = [f"{self._indent()}for {var} in {receiver}:"]
        lines.append(self._emit_block(block.body))
        return '\n'.join(lines)

    def _emit_each_iterator(self, node: CallNode, method: str) -> str:
        """Convert .each_byte/.each_char/.each_line to for loop."""
        receiver = self._visit(node.receiver)
        block = node.block

        if block.params:
            var = ', '.join(p.name for p in block.params)
        else:
            var = "_"

        # Map Ruby iterator methods to Python equivalents
        iterator_map = {
            'each_byte': f"{receiver}.encode('latin-1')",  # bytes iteration
            'each_char': receiver,  # strings are iterable by char
            'each_line': f"{receiver}.splitlines()",
        }
        iterable = iterator_map.get(method, f"{receiver}.{method}()")

        lines = [f"{self._indent()}for {var} in {iterable}:"]
        lines.append(self._emit_block(block.body))
        return '\n'.join(lines)

    def _emit_map(self, node: CallNode) -> str:
        """Convert .map { |x| expr } to list comprehension."""
        receiver = self._visit(node.receiver)
        block = node.block

        var = block.params[0].name if block.params else "_"

        if len(block.body) == 1:
            expr = self._visit(block.body[0])
            return f"[{expr} for {var} in {receiver}]"

        # Multi-statement block - use explicit loop
        return self._emit_block_as_loop_with_result(node, "result")

    def _emit_select(self, node: CallNode) -> str:
        """Convert .select { |x| cond } to list comprehension with filter."""
        receiver = self._visit(node.receiver)
        block = node.block

        var = block.params[0].name if block.params else "_"

        if len(block.body) == 1:
            cond = self._visit(block.body[0])
            return f"[{var} for {var} in {receiver} if {cond}]"

        return self._emit_block_as_loop_with_result(node, "result")

    def _emit_reject(self, node: CallNode) -> str:
        """Convert .reject { |x| cond } to list comprehension with negated filter."""
        receiver = self._visit(node.receiver)
        block = node.block

        var = block.params[0].name if block.params else "_"

        if len(block.body) == 1:
            cond = self._visit(block.body[0])
            return f"[{var} for {var} in {receiver} if not ({cond})]"

        return self._emit_block_as_loop_with_result(node, "result")

    def _emit_each_with_index(self, node: CallNode) -> str:
        """Convert .each_with_index { |x, i| ... } to enumerate loop."""
        receiver = self._visit(node.receiver)
        block = node.block

        if len(block.params) >= 2:
            item_var = block.params[0].name
            index_var = block.params[1].name
        else:
            item_var = "_item"
            index_var = "_index"

        lines = [f"{self._indent()}for {index_var}, {item_var} in enumerate({receiver}):"]
        lines.append(self._emit_block(block.body))
        return '\n'.join(lines)

    def _emit_times(self, node: CallNode) -> str:
        """Convert n.times { |i| ... } to range loop."""
        receiver = self._visit(node.receiver)
        block = node.block

        var = block.params[0].name if block.params else "_"

        lines = [f"{self._indent()}for {var} in range({receiver}):"]
        lines.append(self._emit_block(block.body))
        return '\n'.join(lines)

    def _emit_block_as_function(self, call: str, node: CallNode) -> str:
        """Emit block as a separate function passed to the call."""
        block = node.block
        func_name = "_block_func"

        params = ', '.join(p.name for p in block.params)
        lines = [f"{self._indent()}def {func_name}({params}):"]
        lines.append(self._emit_block(block.body))
        lines.append(f"{self._indent()}{call.rstrip(')')}, {func_name})")

        return '\n'.join(lines)

    def _emit_block_as_loop_with_result(self, node: CallNode, result_var: str) -> str:
        """Emit block method as explicit loop building a result."""
        receiver = self._visit(node.receiver)
        block = node.block
        var = block.params[0].name if block.params else "_"

        lines = [
            f"{self._indent()}{result_var} = []",
            f"{self._indent()}for {var} in {receiver}:",
        ]
        self._indent_level += 1
        for stmt in block.body[:-1]:
            lines.append(self._visit(stmt))
        # Assume last statement is the value to collect
        last = self._visit(block.body[-1])
        lines.append(f"{self._indent()}{result_var}.append({last})")
        self._indent_level -= 1

        return '\n'.join(lines)

    def visit_index(self, node: IndexNode) -> str:
        """Emit index access."""
        receiver = self._visit(node.receiver)
        indices = ', '.join(self._visit(i) for i in node.indices)
        return f"{receiver}[{indices}]"

    def visit_range(self, node: RangeNode) -> str:
        """
        Emit range.

        Ruby: 1..5 (inclusive), 1...5 (exclusive)
        Python: range(1, 6), range(1, 5)
        """
        start = self._visit(node.start)
        end = self._visit(node.end)

        if node.exclusive:
            return f"range({start}, {end})"
        else:
            return f"range({start}, {end} + 1)"

    def visit_ternary(self, node: TernaryNode) -> str:
        """Emit ternary conditional."""
        cond = self._visit(node.condition)
        true_val = self._visit(node.true_value)
        false_val = self._visit(node.false_value)
        return f"({true_val} if {cond} else {false_val})"

    # =========================================================================
    # Literals
    # =========================================================================

    def visit_integer(self, node: IntegerNode) -> str:
        return str(node.value)

    def visit_float(self, node: FloatNode) -> str:
        return str(node.value)

    def visit_string(self, node: StringNode) -> str:
        """Emit string literal."""
        if node.has_interpolation and node.parts:
            # Build f-string from parts
            parts_str = []
            for part in node.parts:
                if isinstance(part, StringNode) and not part.has_interpolation:
                    # Literal string part - escape braces for f-string
                    escaped = part.value.replace('{', '{{').replace('}', '}}')
                    parts_str.append(escaped)
                else:
                    # Expression part - visit it to convert Ruby to Python
                    expr = self._visit(part)
                    # Strip any leading indentation from the expression
                    expr = expr.strip()
                    parts_str.append('{' + expr + '}')
            return 'f"' + ''.join(parts_str) + '"'
        elif node.has_interpolation:
            # Fallback to regex if no parts (shouldn't happen normally)
            return self._ruby_string_to_python(node.value)
        return repr(node.value)

    def visit_symbol(self, node: SymbolNode) -> str:
        """Emit symbol as string (most common Python equivalent)."""
        return repr(node.name)

    def visit_array(self, node: ArrayNode) -> str:
        """Emit array literal."""
        elements = ', '.join(self._visit(e) for e in node.elements)
        return f"[{elements}]"

    def visit_hash(self, node: HashNode) -> str:
        """Emit hash literal."""
        pairs = []
        for key, value in node.pairs:
            if value is None:
                # Splat
                pairs.append(f"**{self._visit(key.expression)}")
            else:
                pairs.append(f"{self._visit(key)}: {self._visit(value)}")
        return '{' + ', '.join(pairs) + '}'

    def visit_regexp(self, node: RegexpNode) -> str:
        """Emit regular expression."""
        self._add_import('re')

        # Translate flags
        py_flags = []
        for flag in node.flags:
            if flag == 'i':
                py_flags.append('re.IGNORECASE')
            elif flag == 'm':
                py_flags.append('re.MULTILINE')
            elif flag == 'x':
                py_flags.append('re.VERBOSE')

        pattern = repr(node.pattern)
        if py_flags:
            flags_str = ' | '.join(py_flags)
            return f"re.compile({pattern}, {flags_str})"
        return f"re.compile({pattern})"

    def visit_nil(self, node: NilNode) -> str:
        return "None"

    def visit_boolean(self, node: BooleanNode) -> str:
        return "True" if node.value else "False"

    def visit_self(self, node: SelfNode) -> str:
        if self._method_is_classmethod:
            return "cls"
        return "self"

    # =========================================================================
    # Identifiers
    # =========================================================================

    def visit_identifier(self, node: IdentifierNode) -> str:
        return self._sanitize_identifier(node.name)

    def visit_instance_var(self, node: InstanceVarNode) -> str:
        """Convert @foo to self._foo."""
        name = node.name[1:]  # Remove @
        name = self._sanitize_identifier(name)
        prefix = "cls" if self._method_is_classmethod else "self"
        return f"{prefix}._{name}"

    def visit_class_var(self, node: ClassVarNode) -> str:
        """Convert @@foo to class-level attribute."""
        name = node.name[2:]  # Remove @@
        name = self._sanitize_identifier(name)
        if self._class_name:
            return f"{self._class_name}._{name}"
        return f"_{name}"

    def visit_global_var(self, node: GlobalVarNode) -> str:
        """Convert $foo to module-level variable."""
        name = node.name[1:]  # Remove $
        return f"GLOBAL_{self._sanitize_identifier(name).upper()}"

    def visit_constant(self, node: ConstantNode) -> str:
        return node.name

    def visit_scope_resolution(self, node: ScopeResolutionNode) -> str:
        """Convert Foo::Bar to Foo.Bar."""
        if node.scope:
            scope = self._visit(node.scope)
            return f"{scope}.{node.name}"
        return node.name  # Top-level ::Foo

    # =========================================================================
    # Special Constructs
    # =========================================================================

    def visit_block(self, node: BlockNode) -> str:
        """Emit block (usually handled by caller)."""
        params = ', '.join(p.name for p in node.params)
        if len(node.body) == 1:
            body = self._visit(node.body[0])
            return f"lambda {params}: {body}" if params else f"lambda: {body}"

        # Multi-statement - this shouldn't happen standalone
        return "# TODO: Multi-statement block"

    def visit_lambda(self, node: LambdaNode) -> str:
        """Emit lambda."""
        params = ', '.join(self._visit(p) for p in node.params)

        if len(node.body) == 1:
            body = self._visit(node.body[0])
            return f"lambda {params}: {body}" if params else f"lambda: {body}"

        # Multi-statement lambda - define as function
        lines = [f"def _lambda({params}):"]
        self._indent_level += 1
        lines.append(self._emit_statements(node.body))
        self._indent_level -= 1
        return '\n'.join(lines)

    def visit_yield(self, node: YieldNode) -> str:
        """Emit yield."""
        if node.arguments:
            args = ', '.join(self._visit(a) for a in node.arguments)
            return f"{self._indent()}yield {args}"
        return f"{self._indent()}yield"

    def visit_super(self, node: SuperNode) -> str:
        """Emit super call."""
        if node.arguments is not None:
            args = ', '.join(self._visit(a) for a in node.arguments)
            return f"super().{self._sanitize_identifier('__init__')}({args})"
        return "super()"

    def visit_alias(self, node: AliasNode) -> str:
        """Emit alias as assignment."""
        new = self._sanitize_identifier(node.new_name)
        old = self._sanitize_identifier(node.old_name)
        return f"{self._indent()}{new} = {old}"

    def visit_splat(self, node: SplatNode) -> str:
        """Emit splat."""
        expr = self._visit(node.expression)
        if node.is_double:
            return f"**{expr}"
        return f"*{expr}"

    def visit_comment(self, node: CommentNode) -> str:
        """Emit comment."""
        return f"{self._indent()}# {node.text}"

    def visit_unknown(self, node: UnknownNode) -> str:
        """Emit unknown node as TODO comment."""
        return f"{self._indent()}# TODO: Could not convert: {node.description}\n{self._indent()}# Original: {node.raw_text}"


# =============================================================================
# Convenience Function
# =============================================================================

def emit(ast: ProgramNode, **kwargs) -> str:
    """
    Generate Python code from AST.

    Args:
        ast: The root ProgramNode
        **kwargs: Options passed to PythonEmitter

    Returns:
        Python source code string
    """
    emitter = PythonEmitter(**kwargs)
    return emitter.emit(ast)
