"""Evaluator for .hm modules"""

import os
import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .parser import Module, ParseError


@dataclass
class EvaluationError(Exception):
    """Error during evaluation"""
    message: str
    file: Path | None = None

    def __str__(self):
        return f"{self.file}: {self.message}" if self.file else self.message


@dataclass
class EvaluatedModule:
    """Fully evaluated module with all imports resolved"""
    name: str
    variables: dict[str, Any]
    outputs: list[dict]


class Evaluator:
    """Evaluates .hm modules with imports and conditionals"""

    def __init__(self, module_dir: Path):
        self.module_dir = module_dir
        self.cache: dict[str, EvaluatedModule] = {}
        self.evaluating: set[str] = set()

    def evaluate(self, module: Module) -> EvaluatedModule:
        """Evaluate a module and all its imports"""
        if module.name in self.cache:
            return self.cache[module.name]

        if module.name in self.evaluating:
            raise EvaluationError(
                f"Circular import detected: {module.name}",
                module.path
            )

        self.evaluating.add(module.name)

        context = {
            'platform': self._builtin_platform(),
            'env': self._builtin_env(),
            'host': self._builtin_host(),
        }

        for import_name in module.imports:
            imported = self._load_and_evaluate(import_name)
            context[imported.name] = imported.variables

        variables = {}
        for name, expr in module.variables.items():
            variables[name] = self._evaluate_expr(expr, context, variables)

        for conditional in module.conditionals:
            for cond_type, condition in conditional['conditions']:
                if cond_type == 'else' or self._evaluate_expr(condition, context, variables):
                    for var_name, var_expr in conditional['body'].items():
                        variables[var_name] = self._evaluate_expr(var_expr, context, variables)
                    break

        current_host = platform.node()
        if current_host in module.host_blocks:
            for var_name, value in module.host_blocks[current_host].items():
                variables[var_name] = self._evaluate_expr(value, context, variables)

        self.evaluating.remove(module.name)

        result = EvaluatedModule(
            name=module.name,
            variables=variables,
            outputs=module.outputs
        )
        self.cache[module.name] = result
        return result

    def _load_and_evaluate(self, import_name: str) -> EvaluatedModule:
        """Load and evaluate an imported module"""
        import_path = self.module_dir / f"{import_name}.hm"
        if not import_path.exists():
            raise EvaluationError(f"Module not found: {import_name}")

        from .parser import parse_file
        module = parse_file(import_path)
        return self.evaluate(module)

    def _evaluate_expr(self, expr, context: dict, variables: dict) -> Any:
        """Evaluate an expression"""
        if isinstance(expr, tuple):
            expr_type = expr[0]

            if expr_type == 'string':
                return self._interpolate_string(expr[1], context, variables)
            elif expr_type == 'number':
                return expr[1]
            elif expr_type == 'bool':
                return expr[1]
            elif expr_type == 'null':
                return None
            elif expr_type == 'list':
                return [self._evaluate_expr(item, context, variables) for item in expr[1]]
            elif expr_type == 'identifier':
                return self._resolve_identifier(expr[1], context, variables)
            elif expr_type == 'concat':
                left = self._evaluate_expr(expr[1], context, variables)
                right = self._evaluate_expr(expr[2], context, variables)
                if isinstance(left, list) and isinstance(right, list):
                    return left + right
                return str(left) + str(right)
            elif expr_type == 'compare':
                op = expr[1]
                left = self._evaluate_expr(expr[2], context, variables)
                right = self._evaluate_expr(expr[3], context, variables)
                return self._compare(op, left, right)
            elif expr_type == 'and':
                return (self._evaluate_expr(expr[1], context, variables) and
                        self._evaluate_expr(expr[2], context, variables))
            elif expr_type == 'or':
                return (self._evaluate_expr(expr[1], context, variables) or
                        self._evaluate_expr(expr[2], context, variables))
            elif expr_type == 'not':
                return not self._evaluate_expr(expr[1], context, variables)
            elif expr_type == 'binop':
                op = expr[1]
                left = self._evaluate_expr(expr[2], context, variables)
                right = self._evaluate_expr(expr[3], context, variables)
                if op == '+':
                    return left + right
                elif op == '-':
                    return left - right
                elif op == '*':
                    return left * right
                elif op == '/':
                    return left / right
            else:
                raise EvaluationError(f"Unknown expression type: {expr_type}")
        return expr

    def _interpolate_string(self, text: str, context: dict, variables: dict) -> str:
        """Interpolate {{module.var}} references in string"""
        import re

        def replace(match):
            ref = match.group(1).strip()
            parts = ref.split('.')
            value = self._resolve_identifier(parts, context, variables)
            return str(value)

        return re.sub(pattern=r'\{\{([^}]+)\}\}', repl=replace, string=text)

    def _resolve_identifier(self, parts: list, context: dict, variables: dict) -> Any:
        """Resolve an identifier like module.var or just var"""
        if len(parts) == 1:
            name = parts[0]
            if name in variables:
                return variables[name]
            raise EvaluationError(f"Undefined variable: {name}")
        else:
            module_name = parts[0]
            var_name = parts[1]
            if module_name not in context:
                raise EvaluationError(f"Undefined module: {module_name}")
            if var_name not in context[module_name]:
                raise EvaluationError(f"Undefined variable: {module_name}.{var_name}")
            return context[module_name][var_name]

    def _compare(self, op: str, left: Any, right: Any) -> bool:
        """Perform comparison"""
        if op == '==':
            return left == right
        elif op == '!=':
            return left != right
        elif op == '<':
            return left < right
        elif op == '>':
            return left > right
        elif op == '<=':
            return left <= right
        elif op == '>=':
            return left >= right
        raise EvaluationError(f"Unknown operator: {op}")

    def _builtin_platform(self) -> dict:
        """Built-in platform module"""
        system = platform.system().lower()
        name = 'darwin' if system == 'darwin' else 'linux' if system == 'linux' else system
        machine = platform.machine()
        arch = 'aarch64' if machine == 'arm64' else 'x86_64' if machine == 'x86_64' else machine

        return {
            'name': name,
            'arch': arch,
            'os': system,
            'machine': machine,
        }

    def _builtin_env(self) -> dict:
        """Built-in environment variables module"""
        return dict(os.environ)

    def _builtin_host(self) -> dict:
        """Built-in host module"""
        return {
            'name': platform.node(),
        }
