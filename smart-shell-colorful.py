#!/usr/bin/env python3
import os
import re
import subprocess
import readline
from pathlib import Path

# === Color codes ===
class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_WHITE = "\033[97m"
    BRIGHT_RED = '\033[91m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_CYAN = '\033[96m'
    BRIGHT_BLUE = '\033[94m'

def colored_print(text, color=Colors.RESET, end='\n'):
    print(f"{color}{text}{Colors.RESET}", end=end)

# === Settings ===
OLLAMA_CMD = "ollama"
DEFAULT_MODEL = "llama3.2"
COMMAND_HISTORY_FILE = str(Path.home() / ".smart_agent_history")

# === History ===
def load_history():
    try:
        readline.read_history_file(COMMAND_HISTORY_FILE)
    except FileNotFoundError:
        pass

def save_history():
    try:
        readline.write_history_file(COMMAND_HISTORY_FILE)
    except Exception as e:
        colored_print(f"⚠️ Could not save history: {e}", Colors.YELLOW)

# === Autocomplete ===
COMMANDS = [
    "help", "exit", "clear", "ollama", "run", "read", "edit", "save",
    "git", "docker", "build", "compose", "push", "pull", "status", "logs",
    "ls", "cd", "cat", "edit"
]

def completer(text, state):
    options = [cmd for cmd in COMMANDS if cmd.startswith(text)]
    try:
        dirname = os.path.dirname(text) or "."
        prefix = os.path.basename(text)
        options.extend([
            os.path.join(dirname, f)
            for f in os.listdir(dirname)
            if f.startswith(prefix)
        ])
    except FileNotFoundError:
        pass
    try:
        return options[state]
    except IndexError:
        return None

readline.parse_and_bind("tab: complete")
readline.set_completer(completer)

# === Core functions ===
def run_shell_command(command):
    colored_print(f"🚀 Executing: {command}", Colors.BRIGHT_BLUE)
    try:
        result = subprocess.run(command, shell=True)
        if result.returncode == 0:
            colored_print("✅ Command executed successfully", Colors.GREEN)
        else:
            colored_print(f"⚠️ Command exited with code {result.returncode}", Colors.YELLOW)
    except Exception as e:
        colored_print(f"❌ Command failed: {e}", Colors.RED)

def edit_file_with_ollama(filename, prompt):
    """Edit a file using Ollama AI with a specific prompt"""
    if not os.path.exists(filename):
        colored_print(f"❌ File '{filename}' not found.", Colors.RED)
        return

    try:
        # Read current file content
        with open(filename, 'r', encoding='utf-8') as file:
            current_content = file.read()
    except Exception as e:
        colored_print(f"❌ Error reading file '{filename}': {e}", Colors.RED)
        return

    colored_print(f"📝 Editing file: {filename}", Colors.BRIGHT_CYAN)
    colored_print(f"🤖 Using prompt: {prompt}", Colors.BRIGHT_MAGENTA)
    
    # Create the full prompt for Ollama
    full_prompt = f"""Please edit the following file based on this instruction: {prompt}

Current file content:
```
{current_content}
```

Please provide the complete updated file content. Only return the code, no explanations or markdown formatting."""

    colored_print("⏳ Processing with Ollama...", Colors.YELLOW)
    result = subprocess.run([OLLAMA_CMD, "run", DEFAULT_MODEL, full_prompt], capture_output=True, text=True)

    if result.returncode != 0:
        colored_print(f"⚠️ Ollama error: {result.stderr or 'Unknown error'}", Colors.RED)
        return

    new_content = result.stdout.strip()
    
    # Show the changes
    colored_print(f"\n✅ Ollama suggests the following changes for {filename}:", Colors.BRIGHT_GREEN)
    colored_print("─" * 60, Colors.DIM)
    print(new_content)
    colored_print("─" * 60, Colors.DIM)
    
    # Ask for confirmation
    colored_print("\n💾 Apply these changes to the file? (y/N): ", Colors.BRIGHT_YELLOW, end="")
    confirm = input().lower().strip()
    
    if confirm == "y":
        try:
            # Create backup
            backup_filename = f"{filename}.backup"
            with open(backup_filename, 'w', encoding='utf-8') as backup_file:
                backup_file.write(current_content)
            colored_print(f"📋 Backup created: {backup_filename}", Colors.CYAN)
            
            # Write new content
            with open(filename, 'w', encoding='utf-8') as file:
                file.write(new_content)
            colored_print(f"✅ Successfully updated {filename}", Colors.GREEN)
        except Exception as e:
            colored_print(f"❌ Error writing to file: {e}", Colors.RED)
    else:
        colored_print("🚫 Changes discarded.", Colors.YELLOW)

def ask_ollama(prompt):
    colored_print(f"🤖 Asking Ollama: {prompt}", Colors.BRIGHT_MAGENTA)
    result = subprocess.run([OLLAMA_CMD, "run", DEFAULT_MODEL, prompt], capture_output=True, text=True)

    if result.returncode != 0:
        colored_print(f"⚠️ Ollama error: {result.stderr or 'Unknown error'}", Colors.RED)
        return None

    response = result.stdout.strip()
    colored_print("\n🎯 Ollama Response:", Colors.BRIGHT_GREEN)
    colored_print("─" * 60, Colors.DIM)
    print(response)
    colored_print("─" * 60, Colors.DIM)

    # Extract commands
    commands = extract_commands(response)
    if commands:
        colored_print("\n⚙️ Detected possible commands:", Colors.BRIGHT_YELLOW)
        for i, cmd in enumerate(commands, start=1):
            colored_print(f"  {i}. {cmd}", Colors.CYAN)
        colored_print("\nRun these commands? (y/N): ", Colors.BRIGHT_YELLOW, end="")
        confirm = input().lower().strip()
        if confirm == "y":
            for cmd in commands:
                run_shell_command(cmd)
        else:
            colored_print("🚫 Skipping command execution.", Colors.YELLOW)
    else:
        colored_print("💬 No executable commands detected.", Colors.BRIGHT_CYAN)

def extract_commands(response_text):
    """
    Detect commands from Ollama output that look like shell commands.
    Handles both plain commands and commands in markdown code blocks.
    """
    commands = []
    lines = response_text.splitlines()
    in_code_block = False
    code_block_type = None
    
    # Common shell commands to detect
    shell_commands = [
        'ls', 'cd', 'mkdir', 'touch', 'rm', 'cp', 'mv', 'cat', 'echo', 'pwd',
        'chmod', 'chown', 'find', 'grep', 'sed', 'awk', 'sort', 'uniq', 'head', 'tail',
        'git', 'npm', 'npx', 'pip', 'python', 'python3', 'node', 'docker', 'curl', 'wget',
        'nano', 'vim', 'vi', 'emacs', 'less', 'more', 'which', 'whereis', 'file'
    ]
    
    for line in lines:
        stripped_line = line.strip()
        
        # Check for code block start/end
        if stripped_line.startswith('```'):
            if not in_code_block:
                in_code_block = True
                code_block_type = stripped_line[3:].strip().lower()
            else:
                in_code_block = False
                code_block_type = None
            continue
        
        # Skip empty lines
        if not stripped_line:
            continue
            
        # Skip non-shell code blocks
        if in_code_block and code_block_type and code_block_type not in ['bash', 'sh', 'shell', '']:
            continue
            
        # Pattern matching for commands - more comprehensive
        command_patterns = [
            # Commands with $ prefix (like $ mkdir folder)
            r'^\s*\$\s*(.+)',
            # Commands without prefix but starting with known commands
            r'^\s*([a-zA-Z][a-zA-Z0-9_-]*(?:\s+.+)?)',
        ]
        
        for pattern in command_patterns:
            match = re.match(pattern, stripped_line)
            if match:
                potential_cmd = match.group(1).strip()
                
                # Skip obviously non-command lines
                if not potential_cmd or len(potential_cmd.split()) == 0:
                    continue
                    
                # Check if it starts with a known shell command
                first_word = potential_cmd.split()[0] if potential_cmd.split() else ''
                
                # More flexible matching - also accept paths and flags
                if (first_word.lower() in shell_commands or 
                    # Handle commands with paths like ./script.sh
                    first_word.startswith('./') or first_word.startswith('/') or
                    # Handle commands with flags like ls -la
                    any(potential_cmd.lower().startswith(cmd + ' ') for cmd in shell_commands)):
                    
                    if potential_cmd not in commands:
                        commands.append(potential_cmd)
                    break
    
    return commands

# === Helpers ===
def show_help():
    colored_print("\n🤖 Smart-Agent Shell Help", Colors.BRIGHT_CYAN)
    colored_print("=" * 50, Colors.BRIGHT_CYAN)
    colored_print("ollama <prompt>                → Ask Ollama AI", Colors.BRIGHT_MAGENTA)
    colored_print("ollama edit <file> 'prompt'    → Edit file with Ollama", Colors.BRIGHT_MAGENTA)
    colored_print("run <cmd>                      → Execute a shell command", Colors.BRIGHT_GREEN)
    colored_print("help                           → Show this help", Colors.BRIGHT_CYAN)
    colored_print("exit / quit                    → Exit shell", Colors.BRIGHT_RED)
    colored_print("\n💡 Examples:", Colors.BRIGHT_WHITE)
    colored_print("  ollama edit app.py 'add error handling'", Colors.CYAN)
    colored_print("  ollama edit README.md 'make it more professional'", Colors.CYAN)

# === Main loop ===
def main():
    load_history()
    colored_print("=" * 60, Colors.BRIGHT_CYAN)
    colored_print("🧠 Smart-Agent AI Shell", Colors.BRIGHT_MAGENTA + Colors.BOLD)
    colored_print("Type 'help' for commands", Colors.BRIGHT_WHITE)
    colored_print("=" * 60, Colors.BRIGHT_CYAN)
    print()

    try:
        while True:
            cwd = os.getcwd()
            colored_print(f"📁 {os.path.basename(cwd)} ❯ ", Colors.BRIGHT_GREEN, end="")
            cmd_input = input().strip()
            if not cmd_input:
                continue
            parts = cmd_input.split()
            cmd = parts[0]
            args = parts[1:]

            if cmd in ("exit", "quit"):
                colored_print("👋 Goodbye!", Colors.BRIGHT_MAGENTA)
                break
            elif cmd == "help":
                show_help()
            elif cmd == "clear":
                os.system("clear" if os.name == "posix" else "cls")
            elif cmd == "ollama":
                if args:
                    # Check if this is an edit command: ollama edit <filename> 'prompt'
                    if len(args) >= 3 and args[0] == "edit":
                        filename = args[1]
                        # Join the rest as the prompt (remove quotes if present)
                        prompt = " ".join(args[2:]).strip("'\"")
                        edit_file_with_ollama(filename, prompt)
                    else:
                        ask_ollama(" ".join(args))
                else:
                    colored_print("Usage: ollama <prompt> OR ollama edit <filename> 'prompt'", Colors.YELLOW)
            elif cmd == "run":
                if args:
                    run_shell_command(" ".join(args))
                else:
                    colored_print("Usage: run <command>", Colors.YELLOW)
            else:
                run_shell_command(cmd_input)
    except KeyboardInterrupt:
        colored_print("\n🛑 Interrupted. Exiting...", Colors.RED)
    finally:
        save_history()

if __name__ == "__main__":
    main()
