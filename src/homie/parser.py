"""Parser for .hm config files"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ParseError(Exception):
    """Error during parsing"""
    message: str
    file: Path
    line: int = 0

    def __str__(self):
        return f"{self.file}:{self.line}: {self.message}"


@dataclass
class Module:
    """Parsed .hm module"""
    name: str
    path: Path
    variables: dict[str, Any] = field(default_factory=dict)
    imports: list[str] = field(default_factory=list)
    host_blocks: dict[str, dict[str, Any]] = field(default_factory=dict)
    conditionals: list[dict] = field(default_factory=list)
    outputs: list[dict] = field(default_factory=list)


class Tokenizer:
    """Simple tokenizer for .hm files"""

    TOKEN_PATTERNS = [
        ('COMMENT', r'#[^\n]*'),
        ('STRING', r'"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\''),
        ('IMPORT', r'\bimport\b'),
        ('IF', r'\bif\b'),
        ('ELSE_IF', r'\belse\s+if\b'),
        ('ELSE', r'\belse\b'),
        ('HOST', r'@host\b'),
        ('OUTPUT', r'\boutput\b'),
        ('GENERATE', r'\bgenerate\b'),
        ('SYMLINK', r'\bsymlink\b'),
        ('EXECUTABLE', r'\bexecutable\b'),
        ('TRUE', r'\btrue\b'),
        ('FALSE', r'\bfalse\b'),
        ('NULL', r'\bnull\b'),
        ('NUMBER', r'-?\d+(?:\.\d+)?'),
        ('LBRACE', r'\{'),
        ('RBRACE', r'\}'),
        ('LBRACKET', r'\['),
        ('RBRACKET', r'\]'),
        ('LPAREN', r'\('),
        ('RPAREN', r'\)'),
        ('ASSIGN', r'='),
        ('EQ', r'=='),
        ('NEQ', r'!='),
        ('LTE', r'<='),
        ('GTE', r'>='),
        ('LT', r'<'),
        ('GT', r'>'),
        ('CONCAT', r'\+\+'),
        ('AND', r'&&'),
        ('OR', r'\|\|'),
        ('NOT', r'!'),
        ('DOT', r'\.'),
        ('COMMA', r','),
        ('IDENT', r'[a-zA-Z_][a-zA-Z0-9_]*'),
        ('NEWLINE', r'\n'),
        ('WHITESPACE', r'[ \t]+'),
    ]

    def __init__(self, text: str, filepath: Path):
        self.text = text
        self.filepath = filepath
        self.pos = 0
        self.line = 1
        self.tokens = []
        self._tokenize()

    def _tokenize(self):
        while self.pos < len(self.text):
            match = None
            for token_type, pattern in self.TOKEN_PATTERNS:
                regex = re.compile(pattern)
                match = regex.match(self.text, self.pos)
                if match:
                    value = match.group(0)
                    if token_type == 'NEWLINE':
                        self.line += 1
                    if token_type not in ('WHITESPACE', 'NEWLINE', 'COMMENT'):
                        self.tokens.append((token_type, value, self.line))
                    self.pos = match.end()
                    break
            if not match:
                raise ParseError(
                    f"Unexpected character: {self.text[self.pos]!r}",
                    self.filepath,
                    self.line
                )


class Parser:
    """Parser for .hm files"""

    def __init__(self, tokens: list, filepath: Path):
        self.tokens = tokens
        self.filepath = filepath
        self.pos = 0

    def current(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def consume(self, expected_type=None):
        token = self.current()
        if token is None:
            raise ParseError("Unexpected end of file", self.filepath)
        if expected_type and token[0] != expected_type:
            raise ParseError(
                f"Expected {expected_type}, got {token[0]}",
                self.filepath,
                token[2]
            )
        self.pos += 1
        return token

    def parse(self) -> Module:
        module = Module(name=self.filepath.stem, path=self.filepath)
        self._parse_module(module)
        return module

    def _parse_module(self, module: Module):
        while self.current():
            token = self.current()
            if token is None:
                break
            if token[0] == 'IMPORT':
                self._parse_import(module)
            elif token[0] == 'HOST':
                self._parse_host_block(module)
            elif token[0] == 'OUTPUT':
                self._parse_output(module)
            elif token[0] == 'IF':
                self._parse_conditional(module)
            elif token[0] == 'IDENT':
                self._parse_assignment(module)
            else:
                raise ParseError(
                    f"Unexpected token: {token[1]}",
                    self.filepath,
                    token[2]
                )

    def _parse_import(self, module: Module):
        self.consume('IMPORT')
        token = self.consume('IDENT')
        module.imports.append(token[1])

    def _parse_host_block(self, module: Module):
        self.consume('HOST')
        hostname_token = self.consume('STRING')
        hostname = hostname_token[1][1:-1]
        self.consume('LBRACE')
        
        host_vars = {}
        while True:
            token = self.current()
            if not token or token[0] == 'RBRACE':
                break
            if token[0] == 'IDENT':
                name, value = self._parse_assignment_simple()
                host_vars[name] = value
            else:
                self.pos += 1
        
        self.consume('RBRACE')
        module.host_blocks[hostname] = host_vars

    def _parse_conditional(self, module: Module):
        conditional = {'conditions': [], 'body': {}}
        
        self.consume('IF')
        condition = self._parse_expression()
        conditional['conditions'].append(('if', condition))
        
        self.consume('LBRACE')
        while True:
            token = self.current()
            if not token or token[0] == 'RBRACE':
                break
            if token[0] == 'IDENT':
                name, value = self._parse_assignment_simple()
                conditional['body'][name] = value
            else:
                self.pos += 1
        self.consume('RBRACE')
        
        while True:
            token = self.current()
            if not token or token[0] != 'ELSE':
                break
            self.consume('ELSE')
            token = self.current()
            if token and token[0] == 'IF':
                self.consume('IF')
                condition = self._parse_expression()
                conditional['conditions'].append(('elif', condition))
                self.consume('LBRACE')
                while True:
                    tok = self.current()
                    if not tok or tok[0] == 'RBRACE':
                        break
                    if tok[0] == 'IDENT':
                        name, value = self._parse_assignment_simple()
                        conditional['body'][name] = value
                    else:
                        self.pos += 1
                self.consume('RBRACE')
            else:
                conditional['conditions'].append(('else', None))
                self.consume('LBRACE')
                while True:
                    tok = self.current()
                    if not tok or tok[0] == 'RBRACE':
                        break
                    if tok[0] == 'IDENT':
                        name, value = self._parse_assignment_simple()
                        conditional['body'][name] = value
                    else:
                        self.pos += 1
                self.consume('RBRACE')
                break
        
        module.conditionals.append(conditional)

    def _parse_output(self, module: Module):
        output = {}
        self.consume('OUTPUT')
        
        path_token = self.consume('STRING')
        output['path'] = path_token[1][1:-1]
        
        self.consume('LBRACE')
        while True:
            token = self.current()
            if not token or token[0] == 'RBRACE':
                break
            if token[0] == 'GENERATE':
                self.consume('GENERATE')
                output['generate'] = True
            elif token[0] == 'SYMLINK':
                self.consume('SYMLINK')
                output['generate'] = False
            elif token[0] == 'EXECUTABLE':
                self.consume('EXECUTABLE')
                self.consume('ASSIGN')
                val_token = self.current()
                if val_token and val_token[0] == 'TRUE':
                    self.consume('TRUE')
                    output['executable'] = True
                else:
                    self.consume('FALSE')
                    output['executable'] = False
            self.pos += 1
        
        self.consume('RBRACE')
        module.outputs.append(output)

    def _parse_assignment(self, module: Module):
        name, value = self._parse_assignment_simple()
        module.variables[name] = value

    def _parse_assignment_simple(self):
        name_token = self.consume('IDENT')
        self.consume('ASSIGN')
        value = self._parse_expression()
        return name_token[1], value

    def _parse_expression(self):
        return self._parse_or()

    def _parse_or(self):
        left = self._parse_and()
        while True:
            token = self.current()
            if not token or token[0] != 'OR':
                break
            self.consume('OR')
            right = self._parse_and()
            left = ('or', left, right)
        return left

    def _parse_and(self):
        left = self._parse_not()
        while True:
            token = self.current()
            if not token or token[0] != 'AND':
                break
            self.consume('AND')
            right = self._parse_not()
            left = ('and', left, right)
        return left

    def _parse_not(self):
        token = self.current()
        if token and token[0] == 'NOT':
            self.consume('NOT')
            return ('not', self._parse_not())
        return self._parse_comparison()

    def _parse_comparison(self):
        left = self._parse_concat()
        token = self.current()
        if token and token[0] in ('EQ', 'NEQ', 'LT', 'GT', 'LTE', 'GTE'):
            op = token[1]
            self.pos += 1
            right = self._parse_concat()
            return ('compare', op, left, right)
        return left

    def _parse_concat(self):
        left = self._parse_additive()
        while True:
            token = self.current()
            if not token or token[0] != 'CONCAT':
                break
            self.consume('CONCAT')
            right = self._parse_additive()
            left = ('concat', left, right)
        return left

    def _parse_additive(self):
        left = self._parse_multiplicative()
        while True:
            token = self.current()
            if not token or token[0] not in ('PLUS', 'MINUS'):
                break
            op = token[1]
            self.pos += 1
            right = self._parse_multiplicative()
            left = ('binop', op, left, right)
        return left

    def _parse_multiplicative(self):
        left = self._parse_primary()
        while True:
            token = self.current()
            if not token or token[0] not in ('STAR', 'SLASH'):
                break
            op = token[1]
            self.pos += 1
            right = self._parse_primary()
            left = ('binop', op, left, right)
        return left

    def _parse_primary(self):
        token = self.current()
        if not token:
            raise ParseError("Unexpected end of expression", self.filepath)

        if token[0] == 'STRING':
            self.pos += 1
            return ('string', token[1][1:-1])
        elif token[0] == 'NUMBER':
            self.pos += 1
            if '.' in token[1]:
                return ('number', float(token[1]))
            return ('number', int(token[1]))
        elif token[0] == 'TRUE':
            self.pos += 1
            return ('bool', True)
        elif token[0] == 'FALSE':
            self.pos += 1
            return ('bool', False)
        elif token[0] == 'NULL':
            self.pos += 1
            return ('null', None)
        elif token[0] == 'IDENT':
            return self._parse_identifier()
        elif token[0] == 'LBRACKET':
            return self._parse_list()
        elif token[0] == 'LPAREN':
            self.consume('LPAREN')
            expr = self._parse_expression()
            self.consume('RPAREN')
            return expr
        else:
            raise ParseError(
                f"Unexpected token in expression: {token[1]}",
                self.filepath,
                token[2]
            )

    def _parse_identifier(self):
        parts = []
        while True:
            token = self.consume('IDENT')
            parts.append(token[1])
            dot_token = self.current()
            if dot_token and dot_token[0] == 'DOT':
                self.consume('DOT')
            else:
                break
        return ('identifier', parts)

    def _parse_list(self):
        self.consume('LBRACKET')
        items = []
        while True:
            token = self.current()
            if not token or token[0] == 'RBRACKET':
                break
            items.append(self._parse_expression())
            comma_token = self.current()
            if comma_token and comma_token[0] == 'COMMA':
                self.consume('COMMA')
        self.consume('RBRACKET')
        return ('list', items)


def parse_file(filepath: Path) -> Module:
    """Parse a .hm file"""
    text = filepath.read_text()
    tokenizer = Tokenizer(text, filepath)
    parser = Parser(tokenizer.tokens, filepath)
    return parser.parse()
