"""Conservative formatting of the restricted arithmetic expression language."""
import ast
import math


def simplify_expression(expression):
    if not isinstance(expression, str):
        return expression
    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, RecursionError):
        return expression

    def constant(node):
        return node.value if isinstance(node, ast.Constant) and type(node.value) in {int, float} else None

    class Simplifier(ast.NodeTransformer):
        def visit_BinOp(self, node):
            node = self.generic_visit(node)
            left, right = constant(node.left), constant(node.right)
            if left is not None and right is not None:
                try:
                    if isinstance(node.op, ast.Add): value = left + right
                    elif isinstance(node.op, ast.Sub): value = left - right
                    elif isinstance(node.op, ast.Mult): value = left * right
                    elif isinstance(node.op, ast.Div): value = left / right
                    else: return node
                    if math.isfinite(value): return ast.copy_location(ast.Constant(value=value), node)
                except (ZeroDivisionError, OverflowError):
                    return node
            if isinstance(node.op, ast.Add):
                if left == 0: return node.right
                if right == 0: return node.left
            if isinstance(node.op, ast.Sub) and right == 0: return node.left
            if isinstance(node.op, ast.Mult):
                if left == 1: return node.right
                # A trailing numeric coordinate can carry an implicit length dimension.
                # Keep x * 1 when x's dimension is not known by this formatter.
            if isinstance(node.op, ast.Div) and right == 1: return node.left
            return node

        def visit_UnaryOp(self, node):
            node = self.generic_visit(node)
            value = constant(node.operand)
            if value is not None and isinstance(node.op, (ast.UAdd, ast.USub)):
                return ast.copy_location(ast.Constant(value=value if isinstance(node.op, ast.UAdd) else -value), node)
            return node

    try:
        return ast.unparse(ast.fix_missing_locations(Simplifier().visit(tree)))
    except (RecursionError, ValueError):
        return expression
