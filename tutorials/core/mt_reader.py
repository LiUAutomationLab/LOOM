# %% Tokenize a small, explicit subset of MT
"""A teaching parser: parameters, signatures, one identity frame, and modules."""
import json
import re

UNITS = {"m", "mm", "cm", "deg", "rad"}
TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<comment>//[^\n]*)|'
    r'(?P<string>"(?:\\.|[^"\\])*")|'
    r'(?P<number>(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)|'
    r'(?P<name>[A-Za-z_]\w*)|(?P<symbol>[{}\[\]().,;=+*/-])'
)


def tokenize(source):
    tokens, offset = [], 0
    while offset < len(source):
        match = TOKEN.match(source, offset)
        if match is None:
            raise ValueError(f"Unsupported character at offset {offset}: {source[offset:offset+12]!r}")
        if match.lastgroup not in {"space", "comment"}:
            tokens.append((match.lastgroup, match.group(), offset))
        offset = match.end()
    return tokens + [("end", "<end>", offset)]


# %% Parse expressions into trees, rather than executing text
class Parser:
    def __init__(self, source):
        self.tokens, self.index = tokenize(source), 0

    def peek(self):
        return self.tokens[self.index][1]

    def take(self, expected=None):
        kind, value, offset = self.tokens[self.index]
        if kind == "end" or expected is not None and value != expected:
            raise ValueError(f"Offset {offset}: expected {expected or 'a token'}, got {value!r}")
        self.index += 1
        return value

    def name(self):
        if self.tokens[self.index][0] != "name":
            raise ValueError(f"Expected an identifier, got {self.peek()!r}")
        return self.take()

    def path(self):
        parts = [self.name()]
        while self.peek() == ".":
            self.take(".")
            parts.append(self.name())
        return ".".join(parts)

    def expression(self, minimum=0, depth=0):
        if depth > 40:
            raise ValueError("Expression nesting limit reached")
        kind = self.tokens[self.index][0]
        if self.peek() in {"+", "-"}:
            operator = self.take()
            left = {"kind": "unary", "op": operator, "value": self.expression(30, depth+1)}
        elif self.peek() == "(":
            self.take("(")
            left = self.expression(depth=depth+1)
            self.take(")")
        elif self.peek() == "[":
            self.take("[")
            items = []
            while self.peek() != "]":
                items.append(self.expression(depth=depth+1))
                if self.peek() != ",":
                    break
                self.take(",")
            self.take("]")
            left = {"kind": "list", "items": items}
        elif kind == "number":
            left = {"kind": "number", "value": float(self.take()), "unit": ""}
            if self.peek() in UNITS:
                left["unit"] = self.take()
        elif kind == "string":
            left = {"kind": "string", "value": json.loads(self.take())}
        elif kind == "name":
            left = {"kind": "ref", "path": self.path()}
        else:
            raise ValueError(f"Expected an expression, got {self.peek()!r}")
        precedence = {"+": 10, "-": 10, "*": 20, "/": 20}
        while self.peek() in precedence and precedence[self.peek()] >= minimum:
            operator = self.take()
            right = self.expression(precedence[operator]+1, depth+1)
            left = {"kind": "binary", "op": operator, "left": left, "right": right}
        return left


# %% Parse declarations and keep their meanings distinct
    def assignments(self, equals=True):
        self.take("{")
        result = {}
        while self.peek() != "}":
            key = self.name()
            if key in result:
                raise ValueError(f"Duplicate field {key}")
            if equals:
                self.take("=")
            result[key] = self.expression()
            self.take(";")
        self.take("}")
        return result

    def configuration(self):
        self.take("{")
        rows = []
        while self.peek() != "}":
            self.take("parameter")
            row = {"type": self.name(), "name": self.name(), "domain": None}
            if self.peek() == "domain":
                self.take()
                row["domain"] = self.expression()
            self.take("default")
            row["default"] = self.expression()
            self.take(";")
            rows.append(row)
        self.take("}")
        return rows

    def signature(self):
        self.take("{")
        result = {"inputs": [], "values": [], "output": None}
        while self.peek() != "}":
            direction = self.take()
            if direction not in {"input", "value", "output"}:
                raise ValueError(f"Unsupported signature declaration {direction}")
            row = {"type": self.name(), "name": self.name()}
            if direction == "input":
                row.update(minimum=1, maximum=1)
                if self.peek() == "cardinality":
                    self.take(); self.take("[")
                    row["minimum"] = int(self.take()); self.take(",")
                    maximum = self.take()
                    row["maximum"] = None if maximum == "*" else int(maximum)
                    self.take("]")
                result["inputs"].append(row)
            elif direction == "value":
                row["source"] = row["name"]
                if self.peek() == "source":
                    self.take()
                    path = self.path()
                    if not path.startswith("configuration."):
                        raise ValueError("Value sources must name configuration parameters")
                    row["source"] = path.split(".", 1)[1]
                result["values"].append(row)
            else:
                if result["output"] is not None:
                    raise ValueError("A method must have exactly one primary output")
                result["output"] = row
            self.take(";")
        self.take("}")
        return result


# %% Assemble one class and reject unsupported constructs
    def parse(self):
        self.take("MT")
        document = {"name": self.name(), "parameters": [], "modules": [], "frames": [],
                    "signature": {"inputs": [], "values": [], "output": None}, "operation": None}
        self.take("{")
        sections = set()
        while self.peek() != "}":
            section = self.take()
            if section in sections:
                raise ValueError(f"Duplicate section {section}")
            sections.add(section)
            if section == "configuration":
                document["parameters"] = self.configuration()
            elif section == "methodSignature":
                document["signature"] = self.signature()
            elif section == "geometry":
                self.take("{")
                while self.peek() != "}":
                    declaration = self.take()
                    if declaration == "frame":
                        self.take("CoordinateFrame")
                        document["frames"].append({"name": self.name(), "fields": self.assignments(False)})
                    elif declaration == "module":
                        module = {"class": self.path(), "name": self.name()}
                        module["arguments"] = self.assignments()
                        self.take(";")
                        document["modules"].append(module)
                    elif declaration == "operation":
                        if document["operation"] is not None:
                            raise ValueError("Duplicate operation")
                        document["operation"] = self.name(); self.take(";")
                    else:
                        raise ValueError(f"Unsupported geometry declaration {declaration}")
                self.take("}")
            else:
                raise ValueError(f"Unsupported section {section}")
        self.take("}")
        if self.peek() != "<end>":
            raise ValueError("Unexpected text after the class")
        for rows in (document["parameters"], document["modules"], document["signature"]["inputs"],
                     document["signature"]["values"]):
            names = [row["name"] for row in rows]
            if len(names) != len(set(names)):
                raise ValueError("Duplicate declarations")
        return document


def parse_mt(source):
    return Parser(source).parse()
