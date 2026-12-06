#!/bin/sh
set -eu

usage() {
    cat <<'EOF'
Usage: sh install.sh [--codex] [--claude] [--dir DIR] [--venv]

Install or fast-forward unrender and tmux-agent-team. With no target flags,
enable both Codex and Claude Code. --both is equivalent to --codex --claude.
--dir DIR  Store the two checkouts here. Codex defaults to ~/.agents/skills.
           Claude-only defaults to $XDG_DATA_HOME/unrender/skills
           or ~/.local/share/unrender/skills.
--codex    Use the checkouts directly as Codex skills.
--claude   Link the checkouts into ${CLAUDE_CONFIG_DIR:-~/.claude}/skills.
--venv     Install requirements.txt in unrender/.venv with Python 3.12.
Set BLENDER or PYTHON to an executable path for prerequisite checks.
EOF
}

die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
missing() { printf 'Missing %s. %s\n' "$1" "$2" >&2; }

skills_dir=''
codex=0
claude=0
venv=0
while [ "$#" -gt 0 ]; do
    case $1 in
        --codex) codex=1 ;;
        --claude) claude=1 ;;
        --both) codex=1; claude=1 ;;
        --dir)
            [ "$#" -ge 2 ] && [ -n "$2" ] || die '--dir requires a directory'
            case $2 in --*) die '--dir requires a directory' ;; esac
            skills_dir=$2
            shift ;;
        --venv) venv=1 ;;
        --help|-h) usage; exit 0 ;;
        *) die "Unknown option $1 (see --help)" ;;
    esac
    shift
done
if [ "$codex" -eq 0 ] && [ "$claude" -eq 0 ]; then
    codex=1
    claude=1
fi
if [ -z "$skills_dir" ]; then
    if [ "$codex" -eq 1 ]; then
        skills_dir=$HOME/.agents/skills
    else
        skills_dir=${XDG_DATA_HOME:-$HOME/.local/share}/unrender/skills
    fi
fi

check_tool() {
    command -v "$1" >/dev/null 2>&1 || missing "$1" "$2"
}
check_tool git 'Install Git from git-scm.com/downloads.'
check_tool tmux 'Install tmux with your system package manager.'
for tool in ffmpeg ffprobe; do
    check_tool "$tool" 'Install the FFmpeg package.'
done
# The coordinator starts Codex stage sessions in either host.
check_tool codex 'Install the Codex CLI (npm install -g @openai/codex).'
if [ "$claude" -eq 1 ]; then
    check_tool claude 'Install the Claude Code CLI from code.claude.com.'
fi

is_python312() {
    "$1" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' >/dev/null 2>&1
}
python_bin=''
for candidate in "${PYTHON:-}" python3.12 python3; do
    if [ -n "$candidate" ] && is_python312 "$candidate"; then
        python_bin=$candidate
        break
    fi
done
if [ -z "$python_bin" ]; then
    missing 'Python 3.12' 'Install Python 3.12 from python.org or set PYTHON to its executable.'
fi

blender_bin=${BLENDER:-blender}
if [ -z "${BLENDER:-}" ] && ! command -v blender >/dev/null 2>&1 && [ -x /Applications/Blender.app/Contents/MacOS/Blender ]; then
    blender_bin=/Applications/Blender.app/Contents/MacOS/Blender
fi
blender_version=$("$blender_bin" --version 2>/dev/null | awk 'NR == 1 && $1 == "Blender" {print $2}')
case $blender_version in
    5.1|5.1.*) ;;
    *) missing 'Blender 5.1' 'Install Blender 5.1 from blender.org or set BLENDER to its executable.' ;;
esac

command -v git >/dev/null 2>&1 || die 'Git is required to download the skills'
if [ "$venv" -eq 1 ] && [ -z "$python_bin" ]; then
    die '--venv requires Python 3.12'
fi

# Make symlink targets absolute even when --dir is relative.
case $skills_dir in /*) ;; *) skills_dir=$PWD/$skills_dir ;; esac
mkdir -p "$skills_dir"
skills_dir=$(cd -P "$skills_dir" && pwd -P)
for name in unrender tmux-agent-team; do
    checkout=$skills_dir/$name
    url=https://github.com/chingswy/$name.git
    if [ -e "$checkout" ] || [ -L "$checkout" ]; then
        [ -e "$checkout/.git" ] || die "$checkout already exists and is not a Git checkout"
        origin=$(git -C "$checkout" config --get remote.origin.url) || die "$checkout has no origin"
        case $(printf '%s' "${origin%.git}" | tr '[:upper:]' '[:lower:]') in
            "https://github.com/chingswy/$name"|"git@github.com:chingswy/$name"|"ssh://git@github.com/chingswy/$name") ;;
            *) die "$checkout has a different origin" ;;
        esac
        git -C "$checkout" pull --ff-only
    else
        git clone "$url" "$checkout"
    fi
done

if [ "$claude" -eq 1 ]; then
    claude_dir=${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills
    mkdir -p "$claude_dir"
    for name in unrender tmux-agent-team; do
        target=$skills_dir/$name
        link=$claude_dir/$name
        if [ -e "$link" ] || [ -L "$link" ]; then
            [ -d "$link" ] && [ "$(cd -P "$link" && pwd -P)" = "$(cd -P "$target" && pwd -P)" ] ||
                die "$link already exists and points elsewhere"
        else
            ln -s "$target" "$link"
        fi
    done
fi

if [ "$venv" -eq 1 ]; then
    env_dir=$skills_dir/unrender/.venv
    if [ -e "$env_dir" ]; then
        [ -f "$env_dir/pyvenv.cfg" ] && is_python312 "$env_dir/bin/python" ||
            die "$env_dir already exists and is not a Python 3.12 virtual environment"
    else
        "$python_bin" -m venv "$env_dir"
    fi
    "$env_dir/bin/python" -m pip install -r "$skills_dir/unrender/requirements.txt"
    printf 'Python environment: %s/bin/python\n' "$env_dir"
fi
printf 'Installed unrender and tmux-agent-team in %s\n' "$skills_dir"
