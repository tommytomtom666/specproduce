"""Runs the script of the phone page without a browser. Knows only the part of JavaScript the page uses.

Everything else raises an error, so the page cannot quietly outgrow this test.
"""
import json
import math
import re

TOKEN = re.compile(r'\s+|(?P<num>\d+)|(?P<str>"(?:[^"\\]|\\.)*")|(?P<id>[A-Za-z_]\w*)'
                   r'|(?P<op>===|!==|<=|>=|&&|\|\||[-+*/%<>!?:=(){};,.])')
LEVELS = [["||"], ["&&"], ["===", "!=="], ["<", ">", "<=", ">="], ["+", "-"], ["*", "/", "%"]]


class Return(Exception):
    pass


def text(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value)


def same(a, b):
    return isinstance(a, bool) == isinstance(b, bool) and a == b


OPERATORS = {
    "===": same, "!==": lambda a, b: not same(a, b),
    "<": lambda a, b: a < b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b,
    "+": lambda a, b: text(a) + text(b) if isinstance(a, str) or isinstance(b, str) else a + b,
    "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b, "%": math.fmod,
}


class Scope:
    def __init__(self, parent=None, names=None):
        self.parent, self.names = parent, dict(names or {})

    def find(self, name):
        scope = self
        while scope is not None:
            if name in scope.names:
                return scope.names
            scope = scope.parent
        raise NameError(name)


def get(target, name):
    return target[name] if isinstance(target, dict) else getattr(target, name)


class Parser:
    def __init__(self, source):
        self.tokens, position = [], 0
        while position < len(source):
            match = TOKEN.match(source, position)
            if not match:
                raise SyntaxError(source[position:position + 30])
            if match.lastgroup:
                self.tokens.append((match.lastgroup, match.group()))
            position = match.end()
        self.tokens.append(("end", ""))

    def peek(self, word):
        return self.tokens[0][1] == word and self.tokens[0][0] != "str"

    def take(self, word=None):
        if word is not None and not self.peek(word):
            raise SyntaxError("expected {} before {}".format(word, self.tokens[:5]))
        return self.tokens.pop(0)

    def accept(self, word):
        return bool(self.peek(word) and self.take())

    def block(self):
        self.take("{")
        body = []
        while not self.accept("}"):
            body.append(self.statement())
        return lambda s: [step(s) for step in body]

    def statement(self):
        if self.peek("{"):
            return self.block()
        if self.accept("var"):
            name = self.take()[1]
            self.take("=")
            value = self.expression()
            self.take(";")
            return lambda s: s.names.__setitem__(name, value(s))
        if self.accept("function"):
            name = self.take()[1]
            function = self.function()
            return lambda s: s.names.__setitem__(name, function(s))
        if self.accept("if"):
            self.take("(")
            test = self.expression()
            self.take(")")
            then = self.statement()
            return lambda s: then(s) if test(s) else None
        if self.accept("return"):
            value = (lambda s: None) if self.peek(";") else self.expression()
            self.take(";")

            def leave(s):
                raise Return(value(s))
            return leave
        value = self.expression()
        self.take(";")
        return value

    def function(self):
        self.take("(")
        names = []
        while not self.accept(")"):
            names.append(self.take()[1])
            self.accept(",")
        body = self.block()

        def make(s):
            def call(*values):
                try:
                    body(Scope(s, zip(names, values)))
                except Return as result:
                    return result.args[0]
            return call
        return make

    def expression(self):
        left = self.conditional()
        if self.accept("="):
            value = self.expression()
            return lambda s: left.store(s, value(s))
        return left

    def conditional(self):
        test = self.binary(0)
        if not self.accept("?"):
            return test
        yes = self.expression()
        self.take(":")
        no = self.expression()
        return lambda s: yes(s) if test(s) else no(s)

    def binary(self, level):
        if level == len(LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while self.tokens[0][0] == "op" and self.tokens[0][1] in LEVELS[level]:
            left = self.join(self.take()[1], left, self.binary(level + 1))
        return left

    @staticmethod
    def join(operator, left, right):
        if operator == "||":
            return lambda s: left(s) or right(s)
        if operator == "&&":
            return lambda s: left(s) and right(s)
        return lambda s: OPERATORS[operator](left(s), right(s))

    def unary(self):
        if self.accept("!"):
            value = self.unary()
            return lambda s: not value(s)
        self.accept("new")           # classes of the simulation are simply called
        return self.postfix(self.primary())

    def primary(self):
        kind, word = self.take()
        if kind == "num":
            return lambda s: int(word)
        if kind == "str":
            return lambda s: json.loads(word)
        if word == "(":
            value = self.expression()
            self.take(")")
            return value
        if word == "function":
            return self.function()
        if kind != "id":
            raise SyntaxError(word)
        if word in ("null", "true", "false"):
            return lambda s: {"null": None, "true": True, "false": False}[word]

        def load(s):
            return s.find(word)[word]
        load.store = lambda s, value: s.find(word).__setitem__(word, value)
        return load

    def postfix(self, value):
        while True:
            if self.accept("."):
                value = self.member(value, self.take()[1])
            elif self.accept("("):
                arguments = []
                while not self.accept(")"):
                    arguments.append(self.expression())
                    self.accept(",")
                value = self.call(value, arguments)
            else:
                return value

    @staticmethod
    def call(value, arguments):
        return lambda s: value(s)(*[a(s) for a in arguments])

    @staticmethod
    def member(owner, name):
        def load(s):
            return get(owner(s), name)

        def store(s, value):
            target = owner(s)
            target.__setitem__(name, value) if isinstance(target, dict) else setattr(target, name, value)
        load.store = store
        return load


def run(source, names):
    scope = Scope(None, {"Math": {"floor": math.floor}, "JSON": {"parse": json.loads}, **names})
    parser = Parser(source)
    while parser.tokens[0][0] != "end":
        parser.statement()(scope)
    return scope.names
