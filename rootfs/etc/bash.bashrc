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

if [[ -z "${__BBOZOS_BANNER_SHOWN:-}" ]]; then
    export __BBOZOS_BANNER_SHOWN=1
    command -v bbozosfetch >/dev/null 2>&1 && bbozosfetch
fi

__BBOZOS_CLOCK_PID=""

__bbozos_stop_clock() {
    if [[ -n "$__BBOZOS_CLOCK_PID" ]]; then
        kill "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        wait "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        __BBOZOS_CLOCK_PID=""
    fi
}

__bbozos_start_clock() {
    __bbozos_stop_clock
    (
        trap 'exit 0' TERM INT HUP
        while sleep 1; do
            # Save cursor, move up 1 row to ┌─[HH:MM:SS TZ], overwrite timestamp in-place, restore cursor
            printf '\033[s\033[1A\r\033[3C\033[1;33m%s\033[0m\033[u' "$(date '+%H:%M:%S %Z')"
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

trap '__bbozos_stop_clock' DEBUG EXIT
PROMPT_COMMAND=__bbozos_prompt
