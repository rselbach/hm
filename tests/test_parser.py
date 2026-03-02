"""Tests for homie parser"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from homie.parser import parse_file, ParseError
from homie.evaluator import Evaluator, EvaluationError


def test_parse_simple_assignment():
    """Test parsing simple variable assignment"""
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.hm', delete=False) as f:
        f.write('name = "test"\n')
        f.write('count = 42\n')
        f.write('enabled = true\n')
        f.flush()
        
        module = parse_file(Path(f.name))
        assert module.variables['name'] == ('string', 'test')
        assert module.variables['count'] == ('number', 42)
        assert module.variables['enabled'] == ('bool', True)


def test_parse_imports():
    """Test parsing imports"""
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.hm', delete=False) as f:
        f.write('import foo\n')
        f.write('import bar\n')
        f.write('x = 1\n')
        f.flush()
        
        module = parse_file(Path(f.name))
        assert module.imports == ['foo', 'bar']


def test_parse_conditionals():
    """Test parsing conditionals"""
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.hm', delete=False) as f:
        f.write('if x == 1 {\n')
        f.write('    a = 1\n')
        f.write('} else if x == 2 {\n')
        f.write('    a = 2\n')
        f.write('} else {\n')
        f.write('    a = 0\n')
        f.write('}\n')
        f.flush()
        
        module = parse_file(Path(f.name))
        assert len(module.conditionals) == 1
        assert module.conditionals[0]['conditions'] == [
            ('if', ('compare', '==', ('identifier', ['x']), ('number', 1))),
            ('elif', ('compare', '==', ('identifier', ['x']), ('number', 2))),
            ('else', None),
        ]


def test_parse_host_blocks():
    """Test parsing host-specific blocks"""
    import tempfile
    with tempfile.NamedTemporaryFile(mode='w', suffix='.hm', delete=False) as f:
        f.write('@host "myhost" {\n')
        f.write('    special = true\n')
        f.write('}\n')
        f.flush()
        
        module = parse_file(Path(f.name))
        assert 'myhost' in module.host_blocks
        assert module.host_blocks['myhost']['special'] == ('bool', True)


def test_evaluate_with_imports():
    """Test evaluation with module imports"""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create variables module
        (tmpdir / 'vars.hm').write_text('user = "alice"\n')
        
        # Create main module
        (tmpdir / 'main.hm').write_text('import vars\nname = vars.user\n')
        
        evaluator = Evaluator(tmpdir)
        module = parse_file(tmpdir / 'main.hm')
        evaluated = evaluator.evaluate(module)
        
        assert evaluated.variables['name'] == 'alice'


def test_evaluate_conditionals():
    """Test evaluation of conditionals"""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        
        # Create platform module (will use built-in)
        (tmpdir / 'test.hm').write_text('''
import platform
if platform.name == "linux" {
    os_type = "linux"
} else {
    os_type = "other"
}
''')
        
        evaluator = Evaluator(tmpdir)
        module = parse_file(tmpdir / 'test.hm')
        evaluated = evaluator.evaluate(module)
        
        # Should evaluate to linux on Linux systems
        assert evaluated.variables['os_type'] == 'linux'


if __name__ == '__main__':
    test_parse_simple_assignment()
    test_parse_imports()
    test_parse_conditionals()
    test_parse_host_blocks()
    test_evaluate_with_imports()
    test_evaluate_conditionals()
    print("All tests passed!")
