"""File generator for evaluated .hm modules"""

import re
from pathlib import Path
from typing import Any

from .evaluator import EvaluatedModule


class Generator:
    """Generates dotfiles from evaluated modules"""

    def __init__(self, template_dir: Path, dry_run: bool = False):
        self.template_dir = template_dir
        self.dry_run = dry_run

    def generate(self, module: EvaluatedModule, variables: dict[str, Any]) -> list[dict]:
        """Generate files from a module"""
        results = []
        
        for output in module.outputs:
            result = self._generate_output(output, variables)
            results.append(result)
        
        return results

    def _generate_output(self, output: dict, variables: dict[str, Any]) -> dict:
        """Generate a single output file"""
        path = self._expand_path(output['path'], variables)
        generate = output.get('generate', True)
        executable = output.get('executable', False)
        
        result = {
            'path': path,
            'action': 'generate' if generate else 'symlink',
            'executable': executable,
        }
        
        if self.dry_run:
            result['status'] = 'dry-run'
            return result
        
        if generate:
            content = self._generate_content(path, variables)
            self._write_file(path, content, executable)
            result['status'] = 'generated'
        else:
            source = self.template_dir / f"{Path(output['path']).name}"
            self._create_symlink(source, path)
            result['status'] = 'symlinked'
        
        return result

    def _expand_path(self, path: str, variables: dict[str, Any]) -> Path:
        """Expand ~ and variables in path"""
        expanded = re.sub(r'\{\{([^}]+)\}\}', lambda m: str(self._resolve_ref(m.group(1), variables)), path)
        return Path(expanded).expanduser()

    def _generate_content(self, path: Path, variables: dict[str, Any]) -> str:
        """Generate content for a file by interpolating variables"""
        template_path = self.template_dir / f"{path.name}.tmpl"
        
        if template_path.exists():
            content = template_path.read_text()
        else:
            content = path.name
        
        content = re.sub(
            r'\{\{([^}]+)\}\}',
            lambda m: str(self._resolve_ref(m.group(1), variables)),
            content
        )
        
        return content

    def _resolve_ref(self, ref: str, variables: dict[str, Any]) -> Any:
        """Resolve a variable reference like module.var"""
        parts = ref.strip().split('.')
        
        if len(parts) == 1:
            name = parts[0]
            if name in variables:
                return variables[name]
            raise KeyError(f"Undefined variable: {name}")
        else:
            module_name = parts[0]
            var_name = parts[1]
            if module_name not in variables:
                raise KeyError(f"Undefined module: {module_name}")
            if var_name not in variables[module_name]:
                raise KeyError(f"Undefined variable: {module_name}.{var_name}")
            return variables[module_name][var_name]

    def _write_file(self, path: Path, content: str, executable: bool = False):
        """Write content to file"""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        
        if executable:
            path.chmod(0o755)

    def _create_symlink(self, source: Path, target: Path):
        """Create symlink"""
        if target.exists() or target.is_symlink():
            target.unlink()
        
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(source)
