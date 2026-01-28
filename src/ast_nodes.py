"""
AST Node Definitions for Ruby Parser

This module defines the Abstract Syntax Tree (AST) node classes.
Each node represents a syntactic construct in Ruby.

=============================================================================
AST OVERVIEW
=============================================================================

The AST is a tree structure where:
- Each node represents a syntactic element (class, method, expression, etc.)
- Leaf nodes represent literals (numbers, strings, identifiers)
- Internal nodes contain other nodes as children

Example Ruby:
    class Foo
      def bar(x)
        x + 1
      end
    end

Becomes AST:
    ClassNode(
      name="Foo",
      body=[
        MethodNode(
          name="bar",
          params=[ParameterNode(name="x")],
          body=[
            BinaryOpNode(
              operator="+",
              left=IdentifierNode(name="x"),
              right=IntegerNode(value=1)
            )
          ]
        )
      ]
    )

=============================================================================
HOW TO ADD A NEW AST NODE
=============================================================================

1. Create a new class that inherits from ASTNode
2. Define __init__ with the data the node needs
3. Implement accept() method for the visitor pattern
4. Add corresponding parse_* method in parser.py
5. Add corresponding emit_* method in emitter.py

Example - Adding a 'case/when' node:

    @dataclass
    class CaseNode(ASTNode):
        '''
        case expr
        when val1 then ...
        when val2 then ...
        else ...
        end
        '''
        expression: ASTNode                    # The value being matched
        when_clauses: List['WhenClause']       # List of when branches
        else_body: Optional[List[ASTNode]]     # Optional else branch

        def accept(self, visitor: 'ASTVisitor') -> Any:
            return visitor.visit_case(self)

    @dataclass
    class WhenClause(ASTNode):
        '''A single when branch in a case statement.'''
        conditions: List[ASTNode]              # Values to match
        body: List[ASTNode]                    # Body of this branch

        def accept(self, visitor: 'ASTVisitor') -> Any:
            return visitor.visit_when_clause(self)

=============================================================================
NODE CATEGORIES
=============================================================================

1. Program Structure
   - ProgramNode: The root of the AST
   - ClassNode: Class definitions
   - ModuleNode: Module definitions
   - MethodNode: Method definitions

2. Statements
   - AssignmentNode: Variable assignment
   - IfNode: If/elsif/else
   - WhileNode: While loops
   - ForNode: For loops
   - BeginNode: Exception handling
   - ReturnNode: Return statements
   - RequireNode: Require/require_relative

3. Expressions
   - BinaryOpNode: Binary operations (a + b)
   - UnaryOpNode: Unary operations (!a, -a)
   - CallNode: Method calls (foo.bar(x))
   - IndexNode: Array/hash indexing (a[b])
   - RangeNode: Range literals (1..10)
   - TernaryNode: Ternary operator (a ? b : c)

4. Literals
   - IntegerNode, FloatNode, StringNode, SymbolNode
   - ArrayNode, HashNode
   - RegexpNode

5. Identifiers
   - IdentifierNode: Local variables, method names
   - InstanceVarNode: @foo
   - ClassVarNode: @@foo
   - GlobalVarNode: $foo
   - ConstantNode: FOO, FooBar

6. Special
   - BlockNode: do/end or { } blocks
   - LambdaNode: -> { } or lambda { }
   - YieldNode: yield statements
   - UnknownNode: Unrecognized syntax (for error recovery)

=============================================================================
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple, TYPE_CHECKING

if TYPE_CHECKING:
    from .emitter import ASTVisitor


# =============================================================================
# Base Node
# =============================================================================

@dataclass
class ASTNode(ABC):
    """
    Base class for all AST nodes.

    All nodes have:
    - line: Source line number (for error reporting)
    - column: Source column number

    All nodes must implement:
    - accept(): Visitor pattern method
    """
    line: int = 0
    column: int = 0

    @abstractmethod
    def accept(self, visitor: 'ASTVisitor') -> Any:
        """Accept a visitor (for code generation, analysis, etc.)."""
        pass


# =============================================================================
# Program Structure Nodes
# =============================================================================

@dataclass
class ProgramNode(ASTNode):
    """
    Root node of the AST representing an entire Ruby file.

    Attributes:
        statements: List of top-level statements/expressions
    """
    statements: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_program(self)


@dataclass
class ClassNode(ASTNode):
    """
    Class definition.

    Ruby:
        class Foo < Bar
          ...
        end

    Attributes:
        name: Class name (string)
        superclass: Optional superclass (ConstantNode or ScopeResolutionNode)
        body: List of statements in the class body
    """
    name: str = ""
    superclass: Optional[ASTNode] = None
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_class(self)


@dataclass
class ModuleNode(ASTNode):
    """
    Module definition.

    Ruby:
        module Foo
          ...
        end

    Attributes:
        name: Module name
        body: List of statements in the module body
    """
    name: str = ""
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_module(self)


@dataclass
class MethodNode(ASTNode):
    """
    Method definition.

    Ruby:
        def foo(a, b = 1, *args, **kwargs, &block)
          ...
        end

    Attributes:
        name: Method name (string)
        params: List of ParameterNode
        body: List of statements in method body
        is_singleton: True if def self.foo (class method)
        singleton_object: For def obj.foo, the object
    """
    name: str = ""
    params: List['ParameterNode'] = field(default_factory=list)
    body: List[ASTNode] = field(default_factory=list)
    is_singleton: bool = False
    singleton_object: Optional[ASTNode] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_method(self)


@dataclass
class ParameterNode(ASTNode):
    """
    Method parameter.

    Attributes:
        name: Parameter name
        default: Optional default value expression
        is_splat: True if *args
        is_double_splat: True if **kwargs
        is_block: True if &block
    """
    name: str = ""
    default: Optional[ASTNode] = None
    is_splat: bool = False
    is_double_splat: bool = False
    is_block: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_parameter(self)


# =============================================================================
# Statement Nodes
# =============================================================================

@dataclass
class AssignmentNode(ASTNode):
    """
    Variable assignment.

    Ruby:
        x = 1
        @foo = bar
        a, b = [1, 2]

    Attributes:
        target: What's being assigned to (identifier, ivar, etc.)
        value: The value being assigned
        operator: The assignment operator (=, +=, ||=, etc.)
    """
    target: ASTNode = None  # type: ignore
    value: ASTNode = None  # type: ignore
    operator: str = "="

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_assignment(self)


@dataclass
class MultiAssignmentNode(ASTNode):
    """
    Multiple assignment (destructuring).

    Ruby:
        a, b, c = [1, 2, 3]
        x, *rest = array

    Attributes:
        targets: List of assignment targets
        value: The value being unpacked
    """
    targets: List[ASTNode] = field(default_factory=list)
    value: ASTNode = None  # type: ignore

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_multi_assignment(self)


@dataclass
class IfNode(ASTNode):
    """
    If/elsif/else statement or expression.

    Ruby:
        if cond
          ...
        elsif cond2
          ...
        else
          ...
        end

    Also handles postfix: `x = 1 if condition`

    Attributes:
        condition: The test expression
        then_body: Statements when condition is true
        elsif_clauses: List of (condition, body) tuples
        else_body: Optional else clause statements
        is_unless: True if this is 'unless' instead of 'if'
    """
    condition: ASTNode = None  # type: ignore
    then_body: List[ASTNode] = field(default_factory=list)
    elsif_clauses: List[Tuple[ASTNode, List[ASTNode]]] = field(default_factory=list)
    else_body: Optional[List[ASTNode]] = None
    is_unless: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_if(self)


@dataclass
class CaseNode(ASTNode):
    """
    Case/when statement.

    Ruby:
        case expr
        when val1 then ...
        when val2, val3 then ...
        else ...
        end

    Attributes:
        expression: The value being matched (can be None for case without expr)
        when_clauses: List of WhenClause nodes
        else_body: Optional else clause
    """
    expression: Optional[ASTNode] = None
    when_clauses: List['WhenClause'] = field(default_factory=list)
    else_body: Optional[List[ASTNode]] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_case(self)


@dataclass
class WhenClause(ASTNode):
    """
    A single when branch in a case statement.

    Attributes:
        conditions: Values to match against
        body: Statements to execute when matched
    """
    conditions: List[ASTNode] = field(default_factory=list)
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_when_clause(self)


@dataclass
class WhileNode(ASTNode):
    """
    While loop.

    Ruby:
        while cond
          ...
        end

    Also handles postfix: `x += 1 while x < 10`

    Attributes:
        condition: Loop condition
        body: Loop body statements
        is_until: True if this is 'until' instead of 'while'
    """
    condition: ASTNode = None  # type: ignore
    body: List[ASTNode] = field(default_factory=list)
    is_until: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_while(self)


@dataclass
class ForNode(ASTNode):
    """
    For loop.

    Ruby:
        for x in collection
          ...
        end

    Attributes:
        variable: Loop variable(s)
        iterable: The collection being iterated
        body: Loop body statements
    """
    variable: ASTNode = None  # type: ignore
    iterable: ASTNode = None  # type: ignore
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_for(self)


@dataclass
class BeginNode(ASTNode):
    """
    Begin/rescue/ensure block.

    Ruby:
        begin
          ...
        rescue SomeError => e
          ...
        ensure
          ...
        end

    Attributes:
        body: Main body statements
        rescue_clauses: List of RescueClause nodes
        else_body: Optional else clause (runs if no exception)
        ensure_body: Optional ensure clause (always runs)
    """
    body: List[ASTNode] = field(default_factory=list)
    rescue_clauses: List['RescueClause'] = field(default_factory=list)
    else_body: Optional[List[ASTNode]] = None
    ensure_body: Optional[List[ASTNode]] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_begin(self)


@dataclass
class RescueClause(ASTNode):
    """
    A rescue clause in a begin block.

    Attributes:
        exception_types: List of exception types to catch
        variable: Optional variable to bind the exception to
        body: Statements to execute when caught
    """
    exception_types: List[ASTNode] = field(default_factory=list)
    variable: Optional[str] = None
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_rescue_clause(self)


@dataclass
class ReturnNode(ASTNode):
    """
    Return statement.

    Ruby:
        return
        return value
        return a, b

    Attributes:
        value: Optional return value(s)
    """
    value: Optional[ASTNode] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_return(self)


@dataclass
class BreakNode(ASTNode):
    """Break statement (exits loop)."""
    value: Optional[ASTNode] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_break(self)


@dataclass
class NextNode(ASTNode):
    """Next statement (continues to next iteration)."""
    value: Optional[ASTNode] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_next(self)


@dataclass
class RequireNode(ASTNode):
    """
    Require/require_relative statement.

    Ruby:
        require 'foo'
        require_relative 'bar'

    Attributes:
        path: The required path (string)
        is_relative: True if require_relative
    """
    path: str = ""
    is_relative: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_require(self)


@dataclass
class AttrAccessorNode(ASTNode):
    """
    Attribute accessor declaration.

    Ruby:
        attr_reader :foo, :bar
        attr_writer :baz
        attr_accessor :qux

    Attributes:
        names: List of attribute names (strings)
        accessor_type: 'reader', 'writer', or 'accessor'
    """
    names: List[str] = field(default_factory=list)
    accessor_type: str = "accessor"  # 'reader', 'writer', or 'accessor'

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_attr_accessor(self)


@dataclass
class RaiseNode(ASTNode):
    """
    Raise/fail statement.

    Ruby:
        raise
        raise "error"
        raise SomeError, "message"
        raise SomeError.new("message")

    Attributes:
        exception: Optional exception class or instance
        message: Optional message (if raised separately)
    """
    exception: Optional[ASTNode] = None
    message: Optional[ASTNode] = None

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_raise(self)


# =============================================================================
# Expression Nodes
# =============================================================================

@dataclass
class BinaryOpNode(ASTNode):
    """
    Binary operation.

    Ruby:
        a + b
        x && y
        1 <=> 2

    Attributes:
        operator: The operator string (+, -, *, /, etc.)
        left: Left operand
        right: Right operand
    """
    operator: str = ""
    left: ASTNode = None  # type: ignore
    right: ASTNode = None  # type: ignore

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_binary_op(self)


@dataclass
class UnaryOpNode(ASTNode):
    """
    Unary operation.

    Ruby:
        !x
        -y
        ~z
        not foo

    Attributes:
        operator: The operator string (!, -, ~, not)
        operand: The operand
    """
    operator: str = ""
    operand: ASTNode = None  # type: ignore

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_unary_op(self)


@dataclass
class CallNode(ASTNode):
    """
    Method call.

    Ruby:
        foo()
        obj.bar(x, y)
        items.map { |i| i * 2 }
        some_method arg1, arg2

    Attributes:
        receiver: Optional receiver (None for bare function calls)
        method: Method name
        arguments: List of argument expressions
        block: Optional block passed to the method
        safe_navigation: True if using &. operator
    """
    receiver: Optional[ASTNode] = None
    method: str = ""
    arguments: List[ASTNode] = field(default_factory=list)
    block: Optional['BlockNode'] = None
    safe_navigation: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_call(self)


@dataclass
class IndexNode(ASTNode):
    """
    Index access.

    Ruby:
        array[0]
        hash[:key]
        obj[a, b]

    Attributes:
        receiver: The object being indexed
        indices: List of index expressions
    """
    receiver: ASTNode = None  # type: ignore
    indices: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_index(self)


@dataclass
class RangeNode(ASTNode):
    """
    Range literal.

    Ruby:
        1..10   (inclusive)
        1...10  (exclusive)

    Attributes:
        start: Start of range
        end: End of range
        exclusive: True if ... (excludes end)
    """
    start: ASTNode = None  # type: ignore
    end: ASTNode = None  # type: ignore
    exclusive: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_range(self)


@dataclass
class TernaryNode(ASTNode):
    """
    Ternary conditional.

    Ruby:
        cond ? true_val : false_val

    Attributes:
        condition: The test expression
        true_value: Value when true
        false_value: Value when false
    """
    condition: ASTNode = None  # type: ignore
    true_value: ASTNode = None  # type: ignore
    false_value: ASTNode = None  # type: ignore

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_ternary(self)


# =============================================================================
# Literal Nodes
# =============================================================================

@dataclass
class IntegerNode(ASTNode):
    """Integer literal."""
    value: int = 0

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_integer(self)


@dataclass
class FloatNode(ASTNode):
    """Float literal."""
    value: float = 0.0

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_float(self)


@dataclass
class StringNode(ASTNode):
    """
    String literal.

    For interpolated strings, the parts list contains alternating
    string content and interpolation expressions.

    Attributes:
        value: The string value (for simple strings)
        parts: List of parts (for interpolated strings)
        has_interpolation: True if the string has interpolation
    """
    value: str = ""
    parts: List[ASTNode] = field(default_factory=list)
    has_interpolation: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_string(self)


@dataclass
class SymbolNode(ASTNode):
    """
    Symbol literal.

    Ruby:
        :foo
        :"foo bar"

    Attributes:
        name: The symbol name (without :)
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_symbol(self)


@dataclass
class ArrayNode(ASTNode):
    """
    Array literal.

    Ruby:
        [1, 2, 3]
        %w[a b c]
        %i[foo bar]

    Attributes:
        elements: List of element expressions
    """
    elements: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_array(self)


@dataclass
class HashNode(ASTNode):
    """
    Hash literal.

    Ruby:
        { a: 1, b: 2 }
        { 'key' => value }

    Attributes:
        pairs: List of (key, value) tuples
    """
    pairs: List[Tuple[ASTNode, ASTNode]] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_hash(self)


@dataclass
class RegexpNode(ASTNode):
    """
    Regular expression literal.

    Ruby:
        /pattern/flags

    Attributes:
        pattern: The regex pattern string
        flags: The flags string (i, m, x, etc.)
    """
    pattern: str = ""
    flags: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_regexp(self)


@dataclass
class NilNode(ASTNode):
    """Nil literal."""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_nil(self)


@dataclass
class BooleanNode(ASTNode):
    """Boolean literal (true/false)."""
    value: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_boolean(self)


@dataclass
class SelfNode(ASTNode):
    """Self reference."""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_self(self)


# =============================================================================
# Identifier Nodes
# =============================================================================

@dataclass
class IdentifierNode(ASTNode):
    """
    Local variable or method name.

    Attributes:
        name: The identifier name
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_identifier(self)


@dataclass
class InstanceVarNode(ASTNode):
    """
    Instance variable (@foo).

    Attributes:
        name: The variable name (including @)
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_instance_var(self)


@dataclass
class ClassVarNode(ASTNode):
    """
    Class variable (@@foo).

    Attributes:
        name: The variable name (including @@)
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_class_var(self)


@dataclass
class GlobalVarNode(ASTNode):
    """
    Global variable ($foo).

    Attributes:
        name: The variable name (including $)
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_global_var(self)


@dataclass
class ConstantNode(ASTNode):
    """
    Constant reference (FOO, FooBar).

    Attributes:
        name: The constant name
    """
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_constant(self)


@dataclass
class ScopeResolutionNode(ASTNode):
    """
    Scope resolution (Foo::Bar, ::TopLevel).

    Ruby:
        Foo::Bar
        ::TopLevel
        Foo::Bar::Baz

    Attributes:
        scope: The left side (can be None for ::TopLevel)
        name: The name being resolved
    """
    scope: Optional[ASTNode] = None
    name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_scope_resolution(self)


# =============================================================================
# Special Nodes
# =============================================================================

@dataclass
class BlockNode(ASTNode):
    """
    Block (do/end or { }).

    Ruby:
        items.each do |item|
          ...
        end

        items.map { |x| x * 2 }

    Attributes:
        params: List of block parameter names
        body: Block body statements
    """
    params: List[ParameterNode] = field(default_factory=list)
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_block(self)


@dataclass
class LambdaNode(ASTNode):
    """
    Lambda expression.

    Ruby:
        -> { x + 1 }
        ->(x, y) { x + y }
        lambda { |x| x * 2 }

    Attributes:
        params: Lambda parameters
        body: Lambda body
    """
    params: List[ParameterNode] = field(default_factory=list)
    body: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_lambda(self)


@dataclass
class YieldNode(ASTNode):
    """
    Yield statement.

    Ruby:
        yield
        yield value
        yield a, b

    Attributes:
        arguments: Optional arguments to yield
    """
    arguments: List[ASTNode] = field(default_factory=list)

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_yield(self)


@dataclass
class SuperNode(ASTNode):
    """
    Super call.

    Ruby:
        super
        super()
        super(a, b)

    Attributes:
        arguments: Optional explicit arguments (None means pass through args)
        has_parens: True if super(), which means no arguments
    """
    arguments: Optional[List[ASTNode]] = None
    has_parens: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_super(self)


@dataclass
class AliasNode(ASTNode):
    """
    Alias statement.

    Ruby:
        alias new_name old_name
        alias :new :old

    Attributes:
        new_name: The new name
        old_name: The existing name
    """
    new_name: str = ""
    old_name: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_alias(self)


@dataclass
class SplatNode(ASTNode):
    """
    Splat expression (*args or **kwargs).

    Ruby:
        *array
        **hash

    Attributes:
        expression: The splatted expression
        is_double: True if ** (hash splat)
    """
    expression: ASTNode = None  # type: ignore
    is_double: bool = False

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_splat(self)


@dataclass
class CommentNode(ASTNode):
    """
    Comment (preserved for potential transfer to Python).

    Attributes:
        text: The comment text (without #)
    """
    text: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_comment(self)


@dataclass
class UnknownNode(ASTNode):
    """
    Unknown/unrecognized syntax.

    Used for error recovery - the parser can continue past syntax
    it doesn't understand by wrapping it in UnknownNode.

    Attributes:
        raw_text: The original source text
        description: Human-readable description of what wasn't understood
    """
    raw_text: str = ""
    description: str = ""

    def accept(self, visitor: 'ASTVisitor') -> Any:
        return visitor.visit_unknown(self)


# =============================================================================
# Visitor Base Class
# =============================================================================

class ASTVisitor(ABC):
    """
    Base class for AST visitors.

    Subclass this and implement visit_* methods to process the AST.
    Used by the emitter to generate Python code.

    Example:
        class PythonEmitter(ASTVisitor):
            def visit_integer(self, node: IntegerNode) -> str:
                return str(node.value)

            def visit_binary_op(self, node: BinaryOpNode) -> str:
                left = node.left.accept(self)
                right = node.right.accept(self)
                return f"({left} {node.operator} {right})"
    """

    def visit(self, node: ASTNode) -> Any:
        """Visit any node by calling its accept method."""
        return node.accept(self)

    # Override these in subclasses
    def visit_program(self, node: ProgramNode) -> Any: pass
    def visit_class(self, node: ClassNode) -> Any: pass
    def visit_module(self, node: ModuleNode) -> Any: pass
    def visit_method(self, node: MethodNode) -> Any: pass
    def visit_parameter(self, node: ParameterNode) -> Any: pass
    def visit_assignment(self, node: AssignmentNode) -> Any: pass
    def visit_multi_assignment(self, node: MultiAssignmentNode) -> Any: pass
    def visit_if(self, node: IfNode) -> Any: pass
    def visit_case(self, node: CaseNode) -> Any: pass
    def visit_when_clause(self, node: WhenClause) -> Any: pass
    def visit_while(self, node: WhileNode) -> Any: pass
    def visit_for(self, node: ForNode) -> Any: pass
    def visit_begin(self, node: BeginNode) -> Any: pass
    def visit_rescue_clause(self, node: RescueClause) -> Any: pass
    def visit_return(self, node: ReturnNode) -> Any: pass
    def visit_break(self, node: BreakNode) -> Any: pass
    def visit_next(self, node: NextNode) -> Any: pass
    def visit_require(self, node: RequireNode) -> Any: pass
    def visit_attr_accessor(self, node: AttrAccessorNode) -> Any: pass
    def visit_raise(self, node: RaiseNode) -> Any: pass
    def visit_binary_op(self, node: BinaryOpNode) -> Any: pass
    def visit_unary_op(self, node: UnaryOpNode) -> Any: pass
    def visit_call(self, node: CallNode) -> Any: pass
    def visit_index(self, node: IndexNode) -> Any: pass
    def visit_range(self, node: RangeNode) -> Any: pass
    def visit_ternary(self, node: TernaryNode) -> Any: pass
    def visit_integer(self, node: IntegerNode) -> Any: pass
    def visit_float(self, node: FloatNode) -> Any: pass
    def visit_string(self, node: StringNode) -> Any: pass
    def visit_symbol(self, node: SymbolNode) -> Any: pass
    def visit_array(self, node: ArrayNode) -> Any: pass
    def visit_hash(self, node: HashNode) -> Any: pass
    def visit_regexp(self, node: RegexpNode) -> Any: pass
    def visit_nil(self, node: NilNode) -> Any: pass
    def visit_boolean(self, node: BooleanNode) -> Any: pass
    def visit_self(self, node: SelfNode) -> Any: pass
    def visit_identifier(self, node: IdentifierNode) -> Any: pass
    def visit_instance_var(self, node: InstanceVarNode) -> Any: pass
    def visit_class_var(self, node: ClassVarNode) -> Any: pass
    def visit_global_var(self, node: GlobalVarNode) -> Any: pass
    def visit_constant(self, node: ConstantNode) -> Any: pass
    def visit_scope_resolution(self, node: ScopeResolutionNode) -> Any: pass
    def visit_block(self, node: BlockNode) -> Any: pass
    def visit_lambda(self, node: LambdaNode) -> Any: pass
    def visit_yield(self, node: YieldNode) -> Any: pass
    def visit_super(self, node: SuperNode) -> Any: pass
    def visit_alias(self, node: AliasNode) -> Any: pass
    def visit_splat(self, node: SplatNode) -> Any: pass
    def visit_comment(self, node: CommentNode) -> Any: pass
    def visit_unknown(self, node: UnknownNode) -> Any: pass
