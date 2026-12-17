[[ $- != *i* ]] && return

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export EDITOR=nano
export PAGER=less

alias ls='ls --color=auto'
alias ll='ls -lah --color=auto'
alias la='ls -A --color=auto'
alias grep='grep --color=auto'
alias bozopkg='pacman'
alias fetch='bbozosfetch'

shopt -s checkwinsize
shopt -s histappend
HISTSIZE=5000
HISTFILESIZE=10000

__BBOZOS_CLOCK_PID=""
__BBOZOS_FETCH_AT_TOP=0

__bbozos_stop_clock() {
    if [[ -n "$__BBOZOS_CLOCK_PID" ]]; then
        kill "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        wait "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        __BBOZOS_CLOCK_PID=""
    fi
}

clear() {
    __bbozos_stop_clock
    command clear
    if command -v bbozosfetch >/dev/null 2>&1; then
        bbozosfetch
        __BBOZOS_FETCH_AT_TOP=1
    fi
}

if [[ -z "${__BBOZOS_BANNER_SHOWN:-}" ]]; then
    export __BBOZOS_BANNER_SHOWN=1
    if command -v bbozosfetch >/dev/null 2>&1; then
        bbozosfetch
        __BBOZOS_FETCH_AT_TOP=1
    fi
fi

__bbozos_start_clock() {
    __bbozos_stop_clock
    local fetch_top="$__BBOZOS_FETCH_AT_TOP"
    (
        trap 'exit 0' TERM INT HUP
        while sleep 1; do
            now_short="$(date '+%H:%M:%S %Z')"
            now_full="$(date '+%H:%M:%S %Z (%a %b %d)')"
            if [[ "$fetch_top" -eq 1 ]]; then
                # Update bbozosfetch Time: at row 11, col 47 AND prompt [HH:MM:SS TZ], then restore cursor
                printf '\033[s\033[11;47H\033[0m%s\033[K\033[u\033[s\033[1A\r\033[3C\033[1;33m%s\033[0m\033[u' "$now_full" "$now_short"
            else
                # Update prompt [HH:MM:SS TZ] in-place, then restore cursor
                printf '\033[s\033[1A\r\033[3C\033[1;33m%s\033[0m\033[u' "$now_short"
            fi
        done
    ) &
    __BBOZOS_CLOCK_PID=$!
    disown "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
}

__bbozos_prompt() {
    local last_rc=$?
    __bbozos_stop_clock

    local now_time
    now_time="$(date '+%H:%M:%S %Z')"

    local reset='\[\e[0m\]'
    local dim='\[\e[38;5;244m\]'
    local cyan='\[\e[1;36m\]'
    local blue='\[\e[1;34m\]'
    local green='\[\e[1;32m\]'
    local red='\[\e[1;31m\]'
    local yellow='\[\e[1;33m\]'

    local user_col="$green"
    local sigil='$'
    if [[ $EUID -eq 0 ]]; then
        user_col="$red"
        sigil='#'
    fi

    local status_badge=""
    if [[ $last_rc -ne 0 ]]; then
        status_badge=" ${red}[✗ ${last_rc}]${reset}"
    fi

    PS1="\n${dim}┌─[${reset}${yellow}${now_time}${dim}]─[${reset}${user_col}\u${dim}@${cyan}\h${dim}]─[${reset}${blue}\w${dim}]${reset}${status_badge}\n${dim}└─${user_col}${sigil}${reset} "
    __bbozos_start_clock
}

trap '__bbozos_stop_clock; __BBOZOS_FETCH_AT_TOP=0' DEBUG
trap '__bbozos_stop_clock' EXIT
PROMPT_COMMAND=__bbozos_prompt
