"""Tests for the Ruby lexer."""

import unittest
from src.lexer import Lexer, tokenize, LexerError
from src.tokens import Token, TokenType


class TestLexerBasics(unittest.TestCase):
    """Test basic lexer functionality."""

    def test_empty_input(self):
        tokens = tokenize("")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_whitespace_only(self):
        tokens = tokenize("   \t   ")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0].type, TokenType.EOF)

    def test_newlines(self):
        tokens = tokenize("\n\n\n")
        # Should have 3 newlines + EOF
        newline_count = sum(1 for t in tokens if t.type == TokenType.NEWLINE)
        self.assertEqual(newline_count, 3)


class TestLexerKeywords(unittest.TestCase):
    """Test keyword recognition."""

    def test_def_keyword(self):
        tokens = tokenize("def")
        self.assertEqual(tokens[0].type, TokenType.DEF)

    def test_end_keyword(self):
        tokens = tokenize("end")
        self.assertEqual(tokens[0].type, TokenType.END)

    def test_class_keyword(self):
        tokens = tokenize("class")
        self.assertEqual(tokens[0].type, TokenType.CLASS)

    def test_if_elsif_else(self):
        tokens = tokenize("if elsif else")
        self.assertEqual(tokens[0].type, TokenType.IF)
        self.assertEqual(tokens[1].type, TokenType.ELSIF)
        self.assertEqual(tokens[2].type, TokenType.ELSE)

    def test_true_false_nil(self):
        tokens = tokenize("true false nil")
        self.assertEqual(tokens[0].type, TokenType.TRUE)
        self.assertEqual(tokens[1].type, TokenType.FALSE)
        self.assertEqual(tokens[2].type, TokenType.NIL)


class TestLexerIdentifiers(unittest.TestCase):
    """Test identifier recognition."""

    def test_simple_identifier(self):
        tokens = tokenize("foo")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "foo")

    def test_identifier_with_underscore(self):
        tokens = tokenize("foo_bar")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "foo_bar")

    def test_identifier_with_numbers(self):
        tokens = tokenize("foo123")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "foo123")

    def test_identifier_with_question(self):
        tokens = tokenize("empty?")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "empty?")

    def test_identifier_with_bang(self):
        tokens = tokenize("save!")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[0].value, "save!")

    def test_constant(self):
        tokens = tokenize("FOO")
        self.assertEqual(tokens[0].type, TokenType.CONSTANT)
        self.assertEqual(tokens[0].value, "FOO")

    def test_constant_camel_case(self):
        tokens = tokenize("FooBar")
        self.assertEqual(tokens[0].type, TokenType.CONSTANT)


class TestLexerVariables(unittest.TestCase):
    """Test variable recognition."""

    def test_instance_variable(self):
        tokens = tokenize("@foo")
        self.assertEqual(tokens[0].type, TokenType.IVAR)
        self.assertEqual(tokens[0].value, "@foo")

    def test_class_variable(self):
        tokens = tokenize("@@foo")
        self.assertEqual(tokens[0].type, TokenType.CVAR)
        self.assertEqual(tokens[0].value, "@@foo")

    def test_global_variable(self):
        tokens = tokenize("$foo")
        self.assertEqual(tokens[0].type, TokenType.GLOBAL)
        self.assertEqual(tokens[0].value, "$foo")


class TestLexerNumbers(unittest.TestCase):
    """Test number recognition."""

    def test_integer(self):
        tokens = tokenize("42")
        self.assertEqual(tokens[0].type, TokenType.INTEGER)
        self.assertEqual(tokens[0].value, 42)

    def test_integer_with_underscores(self):
        tokens = tokenize("1_000_000")
        self.assertEqual(tokens[0].type, TokenType.INTEGER)
        self.assertEqual(tokens[0].value, 1000000)

    def test_hex_integer(self):
        tokens = tokenize("0xFF")
        self.assertEqual(tokens[0].type, TokenType.INTEGER)
        self.assertEqual(tokens[0].value, 255)

    def test_binary_integer(self):
        tokens = tokenize("0b1010")
        self.assertEqual(tokens[0].type, TokenType.INTEGER)
        self.assertEqual(tokens[0].value, 10)

    def test_float(self):
        tokens = tokenize("3.14")
        self.assertEqual(tokens[0].type, TokenType.FLOAT)
        self.assertEqual(tokens[0].value, 3.14)

    def test_scientific_notation(self):
        tokens = tokenize("1.5e10")
        self.assertEqual(tokens[0].type, TokenType.FLOAT)


class TestLexerStrings(unittest.TestCase):
    """Test string recognition."""

    def test_double_quoted_string(self):
        tokens = tokenize('"hello"')
        self.assertEqual(tokens[0].type, TokenType.STRING)
        self.assertEqual(tokens[0].value, "hello")

    def test_single_quoted_string(self):
        tokens = tokenize("'hello'")
        self.assertEqual(tokens[0].type, TokenType.STRING)
        self.assertEqual(tokens[0].value, "hello")

    def test_string_with_escape(self):
        tokens = tokenize(r'"hello\nworld"')
        self.assertEqual(tokens[0].type, TokenType.STRING)
        self.assertIn('\n', tokens[0].value)

    def test_string_with_interpolation(self):
        tokens = tokenize('"hello #{name}"')
        self.assertEqual(tokens[0].type, TokenType.STRING)
        self.assertIn('#{', tokens[0].value)


class TestLexerSymbols(unittest.TestCase):
    """Test symbol recognition."""

    def test_simple_symbol(self):
        tokens = tokenize(":foo")
        self.assertEqual(tokens[0].type, TokenType.SYMBOL)
        self.assertEqual(tokens[0].value, "foo")

    def test_quoted_symbol(self):
        tokens = tokenize(':"foo bar"')
        self.assertEqual(tokens[0].type, TokenType.SYMBOL)
        self.assertEqual(tokens[0].value, "foo bar")


class TestLexerOperators(unittest.TestCase):
    """Test operator recognition."""

    def test_arithmetic_operators(self):
        tokens = tokenize("+ - * / %")
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(types, [
            TokenType.PLUS, TokenType.MINUS, TokenType.STAR,
            TokenType.SLASH, TokenType.PERCENT
        ])

    def test_comparison_operators(self):
        tokens = tokenize("== != < > <= >=")
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(types, [
            TokenType.EQ, TokenType.NEQ, TokenType.LT, TokenType.GT,
            TokenType.LTE, TokenType.GTE
        ])

    def test_logical_operators(self):
        tokens = tokenize("&& || !")
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(types, [
            TokenType.AMPAMP, TokenType.PIPEPIPE, TokenType.BANG
        ])

    def test_assignment_operators(self):
        tokens = tokenize("= += -= ||=")
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(types, [
            TokenType.EQUALS, TokenType.PLUS_EQ, TokenType.MINUS_EQ,
            TokenType.PIPEPIPE_EQ
        ])

    def test_range_operators(self):
        tokens = tokenize(".. ...")
        types = [t.type for t in tokens if t.type != TokenType.EOF]
        self.assertEqual(types, [TokenType.RANGE_INCL, TokenType.RANGE_EXCL])

    def test_hash_rocket(self):
        tokens = tokenize("=>")
        self.assertEqual(tokens[0].type, TokenType.HASH_ROCKET)

    def test_double_colon(self):
        tokens = tokenize("::")
        self.assertEqual(tokens[0].type, TokenType.DOUBLE_COLON)


class TestLexerComments(unittest.TestCase):
    """Test comment handling."""

    def test_comment(self):
        tokens = tokenize("# this is a comment")
        self.assertEqual(tokens[0].type, TokenType.COMMENT)

    def test_comment_with_code(self):
        tokens = tokenize("foo # comment")
        self.assertEqual(tokens[0].type, TokenType.IDENTIFIER)
        self.assertEqual(tokens[1].type, TokenType.COMMENT)


class TestLexerComplexCode(unittest.TestCase):
    """Test lexing of complex Ruby code."""

    def test_method_definition(self):
        code = "def foo(x, y)\n  x + y\nend"
        tokens = tokenize(code)

        # Should have: DEF, IDENTIFIER, LPAREN, IDENTIFIER, COMMA, IDENTIFIER,
        #              RPAREN, NEWLINE, IDENTIFIER, PLUS, IDENTIFIER, NEWLINE, END, EOF
        types = [t.type for t in tokens]
        self.assertIn(TokenType.DEF, types)
        self.assertIn(TokenType.END, types)

    def test_class_definition(self):
        code = "class Foo < Bar\nend"
        tokens = tokenize(code)

        types = [t.type for t in tokens]
        self.assertIn(TokenType.CLASS, types)
        self.assertIn(TokenType.CONSTANT, types)
        self.assertIn(TokenType.LT, types)
        self.assertIn(TokenType.END, types)


if __name__ == '__main__':
    unittest.main()
