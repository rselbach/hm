# homie - Dotfiles Manager

## .hm Language Spec

### Module System
```
# modules/variables.hm
user = "roberto"
hostname = "roberto-box"
theme = "gruvbox"
optional_plugins = ["zsh-autosuggestions"]

# modules/zsh.hm
import variables
import platform

# Always namespaced access
prompt = "{{variables.user}}@{{variables.hostname}}% "
plugins = variables.optional_plugins
```

### Conditionals
```
import platform

if platform.name == "darwin" {
    shell_path = "/opt/homebrew/bin/zsh"
    config_dir = "~/Library/Application Support"
} else if platform.name == "linux" {
    shell_path = "/usr/bin/zsh"
    config_dir = "~/.config"
} else {
    shell_path = "/bin/sh"
    config_dir = "~/.config"
}
```

### Host-Specific Configs
```
# Base config
editor = "nvim"
plugins = ["base-plugin"]

# Host overrides
@host "roberto-box" {
    plugins = plugins ++ ["roberto-specific"]
}

@host "workstation" {
    plugins = plugins ++ ["work-tools"]
    editor = "code"
}
```

### Built-in Modules
- `platform`: `name` (darwin/linux), `arch` (x86_64/aarch64), `os` (macos/ubuntu/etc)
- `env`: environment variables as `env.HOME`, `env.USER`, etc.
- `host`: current hostname via `host.name`

### File Output
```
# Specify output behavior
output "~/.zshrc" {
    generate = true  # or symlink
    executable = false
}

# Or inline
~/.zshrc = generate
~/bin/myscript = { generate, executable = true }
```

### Data Types
- Strings: `"hello"`, `'world'`
- Numbers: `42`, `3.14`
- Booleans: `true`, `false`
- Lists: `[1, 2, 3]`, `["a", "b"]`
- Null: `null`

### Operators
- String concat: `"hello " ++ "world"`
- List concat: `[1, 2] ++ [3, 4]`
- Comparison: `==`, `!=`, `<`, `>`, `<=`, `>=`
- Logical: `&&`, `||`, `!`