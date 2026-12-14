"""Calculator nodes: derived responses written as small arithmetic expressions.

Only numbers, response/variable names, + - * / ** %, comparisons-free arithmetic and a few
maths functions are allowed, so a study file can never run arbitrary code.
"""
import ast
import math
import operator

BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
          ast.Pow: operator.pow, ast.Mod: operator.mod}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
FUNCTIONS = {'abs': abs, 'min': min, 'max': max, 'sqrt': math.sqrt, 'sin': math.sin, 'cos': math.cos,
             'tan': math.tan, 'exp': math.exp, 'log': math.log, 'log10': math.log10, 'pow': math.pow,
             'floor': math.floor, 'ceil': math.ceil, 'hypot': math.hypot}
CONSTANTS = {'pi': math.pi, 'e': math.e}


def parse(text):
    try:
        tree = ast.parse(str(text), mode='eval')
    except SyntaxError as exc:
        raise ValueError(f'Cannot read expression {text!r}: {exc.msg}') from None
    for node in ast.walk(tree):
        if isinstance(node, (ast.Expression, ast.Load, ast.operator, ast.unaryop)):
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            continue
        if isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Name)):
            continue
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS and not node.keywords:
            continue
        raise ValueError(f'Expression {text!r} uses something that is not allowed ({type(node).__name__})')
    return tree


def names_used(text):
    tree = parse(text)
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call)}
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id not in called and n.id not in CONSTANTS}


def evaluate(text, values):
    tree = parse(text)

    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id in values:
                return float(values[node.id])
            if node.id in CONSTANTS:
                return CONSTANTS[node.id]
            raise KeyError(node.id)
        if isinstance(node, ast.UnaryOp):
            return UNARY[type(node.op)](walk(node.operand))
        if isinstance(node, ast.BinOp):
            return BINARY[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.Call):
            return float(FUNCTIONS[node.func.id](*[walk(a) for a in node.args]))
        raise ValueError('Unsupported expression')   # parse() already rejects everything else
    return float(walk(tree))
