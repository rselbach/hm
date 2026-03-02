"""CLI for homie dotfiles manager"""

import argparse
import sys
from pathlib import Path

from .parser import parse_file
from .evaluator import Evaluator
from .generator import Generator


def cmd_init(args):
    """Initialize a new homie configuration"""
    config_dir = Path(args.config_dir).expanduser()
    modules_dir = config_dir / 'modules'
    
    modules_dir.mkdir(parents=True, exist_ok=True)
    
    # Create example variables module
    variables_file = modules_dir / 'variables.hm'
    if not variables_file.exists():
        variables_file.write_text("""# variables.hm - Global variables
user = "roberto"
hostname = "my-machine"
theme = "gruvbox"
""")
    
    # Create platform detection module
    platform_file = modules_dir / 'platform.hm'
    if not platform_file.exists():
        platform_file.write_text("""# platform.hm - Platform detection (auto-populated)
# This module is provided by homie built-ins
# Access via platform.name, platform.arch, platform.os
""")
    
    print(f"Initialized homie config in {config_dir}")
    print(f"  Created: {modules_dir}")
    print(f"  Example: {variables_file}")
    return 0


def cmd_check(args):
    """Check configuration for errors"""
    config_dir = Path(args.config_dir).expanduser()
    modules_dir = config_dir / 'modules'
    
    if not modules_dir.exists():
        print(f"Error: No homie config found in {config_dir}", file=sys.stderr)
        print("Run 'homie init' first", file=sys.stderr)
        return 1
    
    # Parse and evaluate all modules
    evaluator = Evaluator(modules_dir)
    errors = []
    
    for module_file in modules_dir.glob('*.hm'):
        try:
            module = parse_file(module_file)
            evaluator.evaluate(module)
            print(f"✓ {module_file.name}")
        except Exception as e:
            print(f"✗ {module_file.name}: {e}")
            errors.append((module_file, e))
    
    if errors:
        print(f"\n{len(errors)} error(s) found")
        return 1
    
    print("\nAll modules valid!")
    return 0


def cmd_apply(args):
    """Apply configuration (generate files)"""
    config_dir = Path(args.config_dir).expanduser()
    modules_dir = config_dir / 'modules'
    
    if not modules_dir.exists():
        print(f"Error: No homie config found in {config_dir}", file=sys.stderr)
        return 1
    
    # Parse and evaluate main module
    main_module = config_dir / 'main.hm'
    if not main_module.exists():
        print(f"Error: No main.hm found in {config_dir}", file=sys.stderr)
        return 1
    
    try:
        module = parse_file(main_module)
        evaluator = Evaluator(modules_dir)
        evaluated = evaluator.evaluate(module)
        
        # Generate files
        generator = Generator(config_dir, dry_run=args.dry_run)
        results = generator.generate(evaluated, evaluated.variables)
        
        for result in results:
            status = result.get('status', 'unknown')
            if status == 'dry-run':
                print(f"[DRY-RUN] {result['action']}: {result['path']}")
            else:
                print(f"[{status.upper()}] {result['path']}")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def cmd_show(args):
    """Show evaluated configuration"""
    config_dir = Path(args.config_dir).expanduser()
    modules_dir = config_dir / 'modules'
    
    if not modules_dir.exists():
        print(f"Error: No homie config found in {config_dir}", file=sys.stderr)
        return 1
    
    # Parse and evaluate module
    module_name = args.module
    module_file = modules_dir / f"{module_name}.hm"
    
    if not module_file.exists():
        print(f"Error: Module '{module_name}' not found", file=sys.stderr)
        return 1
    
    try:
        module = parse_file(module_file)
        evaluator = Evaluator(modules_dir)
        evaluated = evaluator.evaluate(module)
        
        print(f"# {module_name}.hm evaluated variables:")
        for name, value in evaluated.variables.items():
            print(f"{name} = {value!r}")
        
        return 0
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def main():
    parser = argparse.ArgumentParser(
        prog='homie',
        description='Dotfiles manager with custom config language'
    )
    parser.add_argument(
        '--config-dir', '-C',
        default='~/.homie',
        help='Configuration directory (default: ~/.homie)'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # init command
    init_parser = subparsers.add_parser('init', help='Initialize configuration')
    init_parser.set_defaults(func=cmd_init)
    
    # check command
    check_parser = subparsers.add_parser('check', help='Check configuration')
    check_parser.set_defaults(func=cmd_check)
    
    # apply command
    apply_parser = subparsers.add_parser('apply', help='Apply configuration')
    apply_parser.add_argument('--dry-run', '-n', action='store_true',
                             help='Show what would be done')
    apply_parser.set_defaults(func=cmd_apply)
    
    # show command
    show_parser = subparsers.add_parser('show', help='Show evaluated variables')
    show_parser.add_argument('module', help='Module name to show')
    show_parser.set_defaults(func=cmd_show)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
