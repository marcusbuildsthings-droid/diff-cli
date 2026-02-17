# diff-cli - Agent Skill

File and text differ with multiple output formats. Compare files, text strings, and directories with various diff formats and ignore options.

## Quick Command Reference

| Command | Purpose | Key Options |
|---------|---------|-------------|
| `diff-cli files <file1> <file2>` | Compare two files | `--format`, `--ignore-*`, `--json` |
| `diff-cli text "<text1>" "<text2>"` | Compare text strings | `--format`, `--ignore-*`, `--json` |
| `diff-cli dirs <dir1> <dir2>` | Compare directories | `--recursive`, `--json` |
| `diff-cli watch <file1> <file2>` | Monitor files for changes | `--interval`, `--format` |

## Command Details

### File Comparison
```bash
# Basic comparison with different formats
diff-cli files old.txt new.txt                    # Unified diff (default)
diff-cli files old.txt new.txt --format side-by-side
diff-cli files old.txt new.txt --format context
diff-cli files old.txt new.txt --format minimal

# Ignore options
diff-cli files file1.txt file2.txt --ignore-whitespace
diff-cli files FILE1.txt file2.txt --ignore-case
diff-cli files log1.txt log2.txt --ignore-blank-lines

# JSON output
diff-cli files config.json config.json.bak --json
```

### Text String Comparison
```bash
# Direct text comparison
diff-cli text "hello world" "hello universe"
diff-cli text "line1\nline2" "line1\nmodified" --format unified
diff-cli text "TEXT" "text" --ignore-case --json
```

### Directory Comparison
```bash
# Compare directory contents
diff-cli dirs project/ backup/
diff-cli dirs src/ dist/ --json
diff-cli dirs folder1/ folder2/ --recursive
```

### Watch Mode
```bash
# Monitor files for changes
diff-cli watch config.ini config.ini.tmp
diff-cli watch log.txt rotated.log --interval 0.5 --format minimal
```

## Exit Codes

- **0**: Files/texts are identical
- **1**: Files/texts are different
- **2**: Error occurred (file not found, binary file, permission denied)

Always check exit codes when using in scripts:
```bash
if diff-cli files file1.txt file2.txt --format minimal; then
    echo "Files are identical"
else
    echo "Files differ (exit code: $?)"
fi
```

## JSON Output Schemas

### File/Text Comparison (`--json`)
```json
{
  "files": ["file1.txt", "file2.txt"],          // Input files
  "identical": false,                            // Boolean comparison result
  "format": "unified",                           // Format used
  "diff": [                                      // Diff lines (if not minimal)
    "--- file1.txt",
    "+++ file2.txt", 
    "@@ -1,1 +1,1 @@",
    "-old line",
    "+new line"
  ]
}
```

### Minimal Format (`--format minimal --json`)
```json
{
  "files": ["file1.txt", "file2.txt"],
  "identical": false,
  "format": "minimal",
  "changes": 2,                                  // Total changes
  "additions": 1,                                // Lines added
  "deletions": 1,                                // Lines removed
  "total_lines_1": 10,                          // Lines in file1
  "total_lines_2": 10                           // Lines in file2
}
```

### Directory Comparison (`--json`)
```json
{
  "total_files": 15,
  "only_in_first": ["old_file.txt"],            // Files only in dir1
  "only_in_second": ["new_file.txt"],           // Files only in dir2  
  "different": ["config.json", "readme.md"],    // Files that differ
  "identical": ["license.txt"],                 // Identical files
  "summary": {
    "only_in_first": 1,
    "only_in_second": 1,
    "different": 2,
    "identical": 1
  }
}
```

## Common Automation Patterns

### Check if files are identical
```bash
# Simple check
diff-cli files file1.txt file2.txt --format minimal >/dev/null
identical=$?

# With details
result=$(diff-cli files file1.txt file2.txt --format minimal --json)
identical=$(echo "$result" | jq -r '.identical')
```

### Get change statistics
```bash
# Count changes
stats=$(diff-cli files old.txt new.txt --format minimal --json)
changes=$(echo "$stats" | jq -r '.changes')
additions=$(echo "$stats" | jq -r '.additions')
deletions=$(echo "$stats" | jq -r '.deletions')

echo "Changes: $changes (+$additions -$deletions)"
```

### Directory sync validation
```bash
# Check if backup is complete
result=$(diff-cli dirs source/ backup/ --json)
different=$(echo "$result" | jq -r '.summary.different')
only_in_source=$(echo "$result" | jq -r '.summary.only_in_first')

if [ "$different" -eq 0 ] && [ "$only_in_source" -eq 0 ]; then
    echo "Backup is complete and up-to-date"
fi
```

### Monitor configuration changes
```bash
# Watch for config changes with logging
diff-cli watch config.ini config.ini.new --format minimal | while IFS= read -r line; do
    echo "$(date): $line" >> config_changes.log
done
```

## Error Handling

Common error conditions:
- **File not found**: Exit code 2, stderr message
- **Permission denied**: Exit code 2, stderr message  
- **Binary files**: Exit code 2, "Binary files cannot be compared" message
- **Directory not found**: Exit code 2, stderr message

Error output in JSON mode:
```json
{
  "error": "Binary files cannot be compared in text mode",
  "exit_code": 2
}
```

## Integration Examples

### With jq for processing
```bash
# Extract only the added lines
diff-cli files old.txt new.txt --json | jq -r '.diff[] | select(startswith("+") and (startswith("+++") | not))'

# Get summary statistics
diff-cli dirs project/ backup/ --json | jq '.summary'
```

### In shell scripts
```bash
#!/bin/bash
# Backup validation script

source_dir="$1"
backup_dir="$2"

result=$(diff-cli dirs "$source_dir" "$backup_dir" --json)
exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo "✓ Backup is identical to source"
elif [ $exit_code -eq 1 ]; then
    different=$(echo "$result" | jq -r '.summary.different')
    missing=$(echo "$result" | jq -r '.summary.only_in_first') 
    echo "⚠ Backup differs: $different files different, $missing files missing"
else
    echo "✗ Error occurred during comparison"
fi

exit $exit_code
```

### In Python (subprocess)
```python
import subprocess
import json

def compare_files(file1, file2, format='minimal'):
    """Compare two files and return results."""
    try:
        result = subprocess.run([
            'diff-cli', 'files', file1, file2, 
            '--format', format, '--json'
        ], capture_output=True, text=True, check=False)
        
        if result.returncode in [0, 1]:  # Success or diff found
            return json.loads(result.stdout)
        else:  # Error occurred
            return {"error": result.stderr, "exit_code": result.returncode}
    except subprocess.SubprocessError as e:
        return {"error": str(e), "exit_code": -1}

# Usage
diff_result = compare_files('file1.txt', 'file2.txt')
if diff_result.get('identical'):
    print("Files are identical")
else:
    print(f"Files differ: {diff_result.get('changes', 'unknown')} changes")
```

## Prerequisites

- Python 3.9+
- Files must be readable (check permissions)
- For directory comparison, directories must be accessible
- Text files only (binary files return error)

## Performance Notes

- Large files: Use `--format minimal` for fastest comparison
- Directory comparison: Recursive mode can be slow on large trees
- Watch mode: Higher intervals reduce CPU usage
- JSON output: Slightly slower due to formatting overhead

## Related Tools

- Standard `diff` command (POSIX)
- `git diff` for version control
- `rsync --dry-run` for directory synchronization
- `cmp` for binary file comparison