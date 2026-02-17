#!/usr/bin/env python3
"""diff-cli: File and text differ with multiple output formats."""

import os
import sys
import json
import time
import difflib
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any

import click


def colorize_diff_line(line: str, color_enabled: bool = True) -> str:
    """Add color to diff lines if color is enabled."""
    if not color_enabled or not sys.stdout.isatty():
        return line
    
    if line.startswith('+++') or line.startswith('---'):
        return click.style(line, fg='white', bold=True)
    elif line.startswith('@@'):
        return click.style(line, fg='cyan', bold=True)
    elif line.startswith('+'):
        return click.style(line, fg='green')
    elif line.startswith('-'):
        return click.style(line, fg='red')
    elif line.startswith('?'):
        return click.style(line, fg='yellow')
    else:
        return line


def normalize_text(text: str, ignore_whitespace: bool = False, 
                  ignore_case: bool = False, ignore_blank_lines: bool = False) -> str:
    """Normalize text according to ignore options."""
    if ignore_case:
        text = text.lower()
    
    if ignore_blank_lines:
        lines = [line for line in text.split('\n') if line.strip()]
        text = '\n'.join(lines)
    
    if ignore_whitespace:
        # Replace multiple whitespace with single space, strip line ends
        lines = [' '.join(line.split()) for line in text.split('\n')]
        text = '\n'.join(lines)
    
    return text


def files_are_identical(file1: Path, file2: Path, ignore_whitespace: bool = False,
                       ignore_case: bool = False, ignore_blank_lines: bool = False) -> bool:
    """Check if two files are identical after normalization."""
    try:
        with open(file1, 'r', encoding='utf-8') as f1, open(file2, 'r', encoding='utf-8') as f2:
            text1 = normalize_text(f1.read(), ignore_whitespace, ignore_case, ignore_blank_lines)
            text2 = normalize_text(f2.read(), ignore_whitespace, ignore_case, ignore_blank_lines)
            return text1 == text2
    except UnicodeDecodeError:
        # Binary comparison for non-text files
        with open(file1, 'rb') as f1, open(file2, 'rb') as f2:
            return f1.read() == f2.read()


def unified_diff(text1: str, text2: str, filename1: str = 'file1', 
                filename2: str = 'file2', context: int = 3) -> List[str]:
    """Generate unified diff between two texts."""
    lines1 = text1.splitlines(keepends=True)
    lines2 = text2.splitlines(keepends=True)
    
    return list(difflib.unified_diff(
        lines1, lines2,
        fromfile=filename1,
        tofile=filename2,
        n=context
    ))


def side_by_side_diff(text1: str, text2: str, width: int = 80) -> List[str]:
    """Generate side-by-side diff between two texts."""
    lines1 = text1.splitlines()
    lines2 = text2.splitlines()
    
    max_len = max(len(lines1), len(lines2))
    col_width = width // 2 - 2
    
    result = []
    result.append(f"{'File 1':<{col_width}} | {'File 2':<{col_width}}")
    result.append(f"{'-' * col_width} | {'-' * col_width}")
    
    for i in range(max_len):
        left = lines1[i] if i < len(lines1) else ""
        right = lines2[i] if i < len(lines2) else ""
        
        # Truncate long lines
        if len(left) > col_width:
            left = left[:col_width-3] + "..."
        if len(right) > col_width:
            right = right[:col_width-3] + "..."
        
        # Determine line status
        if i >= len(lines1):
            marker = "+"
        elif i >= len(lines2):
            marker = "-"
        elif left != right:
            marker = "!"
        else:
            marker = " "
            
        result.append(f"{left:<{col_width}} {marker} {right:<{col_width}}")
    
    return result


def context_diff(text1: str, text2: str, filename1: str = 'file1', 
                filename2: str = 'file2', context: int = 3) -> List[str]:
    """Generate context diff between two texts."""
    lines1 = text1.splitlines(keepends=True)
    lines2 = text2.splitlines(keepends=True)
    
    return list(difflib.context_diff(
        lines1, lines2,
        fromfile=filename1,
        tofile=filename2,
        n=context
    ))


def minimal_diff(text1: str, text2: str) -> Dict[str, Any]:
    """Generate minimal diff summary."""
    lines1 = text1.splitlines()
    lines2 = text2.splitlines()
    
    if lines1 == lines2:
        return {
            "identical": True,
            "changes": 0,
            "additions": 0,
            "deletions": 0
        }
    
    # Use difflib to get a basic comparison
    diff = list(difflib.unified_diff(lines1, lines2, n=0))
    
    additions = sum(1 for line in diff if line.startswith('+') and not line.startswith('+++'))
    deletions = sum(1 for line in diff if line.startswith('-') and not line.startswith('---'))
    
    return {
        "identical": False,
        "changes": additions + deletions,
        "additions": additions,
        "deletions": deletions,
        "total_lines_1": len(lines1),
        "total_lines_2": len(lines2)
    }


def scan_directory(directory: Path, recursive: bool = True) -> List[Path]:
    """Scan directory for files."""
    files = []
    if recursive:
        for root, dirs, filenames in os.walk(directory):
            for filename in filenames:
                files.append(Path(root) / filename)
    else:
        for item in directory.iterdir():
            if item.is_file():
                files.append(item)
    return sorted(files)


def compare_directories(dir1: Path, dir2: Path, recursive: bool = True) -> Dict[str, Any]:
    """Compare two directories."""
    files1 = {f.relative_to(dir1): f for f in scan_directory(dir1, recursive)}
    files2 = {f.relative_to(dir2): f for f in scan_directory(dir2, recursive)}
    
    all_files = set(files1.keys()) | set(files2.keys())
    only_in_1 = set(files1.keys()) - set(files2.keys())
    only_in_2 = set(files2.keys()) - set(files1.keys())
    common_files = set(files1.keys()) & set(files2.keys())
    
    different_files = []
    identical_files = []
    
    for rel_path in common_files:
        file1 = files1[rel_path]
        file2 = files2[rel_path]
        
        if files_are_identical(file1, file2):
            identical_files.append(str(rel_path))
        else:
            different_files.append(str(rel_path))
    
    return {
        "total_files": len(all_files),
        "only_in_first": sorted([str(f) for f in only_in_1]),
        "only_in_second": sorted([str(f) for f in only_in_2]),
        "different": sorted(different_files),
        "identical": sorted(identical_files),
        "summary": {
            "only_in_first": len(only_in_1),
            "only_in_second": len(only_in_2),  
            "different": len(different_files),
            "identical": len(identical_files)
        }
    }


@click.group()
@click.version_option(version="0.1.0", prog_name="diff-cli")
def cli():
    """diff-cli: File and text differ with multiple output formats."""
    pass


@cli.command()
@click.argument('file1', type=click.Path(exists=True, path_type=Path))
@click.argument('file2', type=click.Path(exists=True, path_type=Path))
@click.option('--format', '-f', type=click.Choice(['unified', 'side-by-side', 'context', 'minimal']),
              default='unified', help='Diff output format')
@click.option('--context', '-n', default=3, help='Number of context lines')
@click.option('--ignore-whitespace', '-w', is_flag=True, help='Ignore whitespace differences')
@click.option('--ignore-case', '-i', is_flag=True, help='Ignore case differences')  
@click.option('--ignore-blank-lines', '-B', is_flag=True, help='Ignore blank lines')
@click.option('--no-color', is_flag=True, help='Disable colored output')
@click.option('--json', 'output_json', is_flag=True, help='Output in JSON format')
def files(file1: Path, file2: Path, format: str, context: int, 
         ignore_whitespace: bool, ignore_case: bool, ignore_blank_lines: bool,
         no_color: bool, output_json: bool):
    """Compare two files."""
    try:
        with open(file1, 'r', encoding='utf-8') as f1, open(file2, 'r', encoding='utf-8') as f2:
            text1 = normalize_text(f1.read(), ignore_whitespace, ignore_case, ignore_blank_lines)
            text2 = normalize_text(f2.read(), ignore_whitespace, ignore_case, ignore_blank_lines)
    except UnicodeDecodeError:
        if output_json:
            click.echo(json.dumps({"error": "Binary files cannot be compared in text mode", "exit_code": 2}))
        else:
            click.echo("Error: Binary files cannot be compared in text mode", err=True)
        sys.exit(2)
    
    # Check if files are identical
    identical = text1 == text2
    
    if output_json:
        result = {
            "files": [str(file1), str(file2)],
            "identical": identical,
            "format": format
        }
        
        if format == 'minimal':
            result.update(minimal_diff(text1, text2))
        else:
            if format == 'unified':
                diff_lines = unified_diff(text1, text2, str(file1), str(file2), context)
            elif format == 'side-by-side':
                diff_lines = side_by_side_diff(text1, text2)
            elif format == 'context':
                diff_lines = context_diff(text1, text2, str(file1), str(file2), context)
            
            result["diff"] = diff_lines
        
        click.echo(json.dumps(result, indent=2))
    else:
        if identical:
            click.echo("Files are identical")
        else:
            if format == 'minimal':
                summary = minimal_diff(text1, text2)
                click.echo(f"Files differ: {summary['changes']} changes ({summary['additions']} additions, {summary['deletions']} deletions)")
            else:
                if format == 'unified':
                    diff_lines = unified_diff(text1, text2, str(file1), str(file2), context)
                elif format == 'side-by-side':
                    diff_lines = side_by_side_diff(text1, text2)
                elif format == 'context':
                    diff_lines = context_diff(text1, text2, str(file1), str(file2), context)
                
                color_enabled = not no_color
                for line in diff_lines:
                    click.echo(colorize_diff_line(line.rstrip(), color_enabled))
    
    sys.exit(0 if identical else 1)


@cli.command()
@click.argument('text1')
@click.argument('text2')
@click.option('--format', '-f', type=click.Choice(['unified', 'side-by-side', 'context', 'minimal']),
              default='unified', help='Diff output format')
@click.option('--context', '-n', default=3, help='Number of context lines')
@click.option('--ignore-whitespace', '-w', is_flag=True, help='Ignore whitespace differences')
@click.option('--ignore-case', '-i', is_flag=True, help='Ignore case differences')
@click.option('--ignore-blank-lines', '-B', is_flag=True, help='Ignore blank lines')
@click.option('--no-color', is_flag=True, help='Disable colored output')
@click.option('--json', 'output_json', is_flag=True, help='Output in JSON format')
def text(text1: str, text2: str, format: str, context: int,
         ignore_whitespace: bool, ignore_case: bool, ignore_blank_lines: bool,
         no_color: bool, output_json: bool):
    """Compare two text strings."""
    normalized_text1 = normalize_text(text1, ignore_whitespace, ignore_case, ignore_blank_lines)
    normalized_text2 = normalize_text(text2, ignore_whitespace, ignore_case, ignore_blank_lines)
    
    identical = normalized_text1 == normalized_text2
    
    if output_json:
        result = {
            "texts": [text1, text2],
            "identical": identical,
            "format": format
        }
        
        if format == 'minimal':
            result.update(minimal_diff(normalized_text1, normalized_text2))
        else:
            if format == 'unified':
                diff_lines = unified_diff(normalized_text1, normalized_text2, "text1", "text2", context)
            elif format == 'side-by-side':
                diff_lines = side_by_side_diff(normalized_text1, normalized_text2)
            elif format == 'context':
                diff_lines = context_diff(normalized_text1, normalized_text2, "text1", "text2", context)
            
            result["diff"] = diff_lines
        
        click.echo(json.dumps(result, indent=2))
    else:
        if identical:
            click.echo("Texts are identical")
        else:
            if format == 'minimal':
                summary = minimal_diff(normalized_text1, normalized_text2)
                click.echo(f"Texts differ: {summary['changes']} changes ({summary['additions']} additions, {summary['deletions']} deletions)")
            else:
                if format == 'unified':
                    diff_lines = unified_diff(normalized_text1, normalized_text2, "text1", "text2", context)
                elif format == 'side-by-side':
                    diff_lines = side_by_side_diff(normalized_text1, normalized_text2)
                elif format == 'context':
                    diff_lines = context_diff(normalized_text1, normalized_text2, "text1", "text2", context)
                
                color_enabled = not no_color
                for line in diff_lines:
                    click.echo(colorize_diff_line(line.rstrip(), color_enabled))
    
    sys.exit(0 if identical else 1)


@cli.command()
@click.argument('dir1', type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.argument('dir2', type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option('--recursive', '-r', is_flag=True, default=True, help='Compare directories recursively')
@click.option('--json', 'output_json', is_flag=True, help='Output in JSON format')
def dirs(dir1: Path, dir2: Path, recursive: bool, output_json: bool):
    """Compare two directories."""
    result = compare_directories(dir1, dir2, recursive)
    
    if output_json:
        click.echo(json.dumps(result, indent=2))
    else:
        summary = result["summary"]
        click.echo(f"Directory comparison: {dir1} vs {dir2}")
        click.echo(f"Total files: {result['total_files']}")
        click.echo(f"Only in first: {summary['only_in_first']}")
        click.echo(f"Only in second: {summary['only_in_second']}")
        click.echo(f"Different: {summary['different']}")
        click.echo(f"Identical: {summary['identical']}")
        
        if result['only_in_first']:
            click.echo(f"\nFiles only in {dir1}:")
            for f in result['only_in_first']:
                click.echo(f"  - {f}")
        
        if result['only_in_second']:
            click.echo(f"\nFiles only in {dir2}:")
            for f in result['only_in_second']:
                click.echo(f"  + {f}")
        
        if result['different']:
            click.echo(f"\nDifferent files:")
            for f in result['different']:
                click.echo(f"  ! {f}")
    
    # Exit with 1 if there are any differences
    has_differences = (summary['only_in_first'] > 0 or 
                      summary['only_in_second'] > 0 or 
                      summary['different'] > 0)
    sys.exit(1 if has_differences else 0)


@cli.command()
@click.argument('file1', type=click.Path(exists=True, path_type=Path))
@click.argument('file2', type=click.Path(exists=True, path_type=Path))
@click.option('--interval', '-i', default=1.0, help='Check interval in seconds')
@click.option('--format', '-f', type=click.Choice(['unified', 'side-by-side', 'context', 'minimal']),
              default='unified', help='Diff output format')
@click.option('--no-color', is_flag=True, help='Disable colored output')
def watch(file1: Path, file2: Path, interval: float, format: str, no_color: bool):
    """Watch two files for changes and show diff when they change."""
    click.echo(f"Watching {file1} and {file2} for changes (Ctrl+C to stop)...")
    
    last_mtime1 = file1.stat().st_mtime if file1.exists() else 0
    last_mtime2 = file2.stat().st_mtime if file2.exists() else 0
    
    try:
        while True:
            time.sleep(interval)
            
            current_mtime1 = file1.stat().st_mtime if file1.exists() else 0
            current_mtime2 = file2.stat().st_mtime if file2.exists() else 0
            
            if current_mtime1 != last_mtime1 or current_mtime2 != last_mtime2:
                click.echo(f"\n--- Change detected at {time.strftime('%Y-%m-%d %H:%M:%S')} ---")
                
                try:
                    with open(file1, 'r', encoding='utf-8') as f1, open(file2, 'r', encoding='utf-8') as f2:
                        text1 = f1.read()
                        text2 = f2.read()
                    
                    if text1 == text2:
                        click.echo("Files are now identical")
                    else:
                        if format == 'minimal':
                            summary = minimal_diff(text1, text2)
                            click.echo(f"Files differ: {summary['changes']} changes")
                        else:
                            if format == 'unified':
                                diff_lines = unified_diff(text1, text2, str(file1), str(file2))
                            elif format == 'side-by-side':
                                diff_lines = side_by_side_diff(text1, text2)
                            elif format == 'context':
                                diff_lines = context_diff(text1, text2, str(file1), str(file2))
                            
                            color_enabled = not no_color
                            for line in diff_lines:
                                click.echo(colorize_diff_line(line.rstrip(), color_enabled))
                
                except Exception as e:
                    click.echo(f"Error reading files: {e}", err=True)
                
                last_mtime1 = current_mtime1
                last_mtime2 = current_mtime2
                
    except KeyboardInterrupt:
        click.echo("\nStopped watching.")


if __name__ == '__main__':
    cli()