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
__BBOZOS_FETCH_TIME_ROW=0

__bbozos_get_time_fmt() {
    local CLOCK_FORMAT="12h"
    local SHOW_SECONDS="true"
    [ -r /etc/bbozos/clock.conf ] && . /etc/bbozos/clock.conf
    if [[ "$CLOCK_FORMAT" == "24h" ]]; then
        [[ "$SHOW_SECONDS" == "true" ]] && echo '%H:%M:%S %Z' || echo '%H:%M %Z'
    else
        [[ "$SHOW_SECONDS" == "true" ]] && echo '%I:%M:%S %p %Z' || echo '%I:%M %p %Z'
    fi
}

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
        __BBOZOS_FETCH_TIME_ROW=11
    fi
}

if [[ -z "${__BBOZOS_BANNER_SHOWN:-}" ]]; then
    export __BBOZOS_BANNER_SHOWN=1
    if command -v bbozosfetch >/dev/null 2>&1; then
        bbozosfetch
        __BBOZOS_FETCH_TIME_ROW=14
    fi
fi

__bbozos_start_clock() {
    __bbozos_stop_clock
    local time_row="$__BBOZOS_FETCH_TIME_ROW"
    (
        trap 'exit 0' TERM INT HUP
        while sleep 1; do
            CLOCK_FORMAT="12h"
            SHOW_SECONDS="true"
            DATE_FORMAT="%a %b %d, %Y"
            [ -r /etc/bbozos/clock.conf ] && . /etc/bbozos/clock.conf
            if [[ "$CLOCK_FORMAT" == "24h" ]]; then
                tfmt=$([[ "$SHOW_SECONDS" == "true" ]] && echo '%H:%M:%S %Z' || echo '%H:%M %Z')
            else
                tfmt=$([[ "$SHOW_SECONDS" == "true" ]] && echo '%I:%M:%S %p %Z' || echo '%I:%M %p %Z')
            fi
            now_short="$(date "+${tfmt}")"
            now_full="$(date "+${tfmt} (${DATE_FORMAT})")"
            if [[ "$time_row" -gt 0 ]]; then
                printf '\033[s\033[%d;48H\033[0m%s\033[K\033[u\033[s\033[1A\r\033[3C\033[1;33m%s\033[0m\033[u' "$time_row" "$now_full" "$now_short"
            else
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

    local tfmt
    tfmt="$(__bbozos_get_time_fmt)"
    local now_time
    now_time="$(date "+${tfmt}")"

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

trap '__bbozos_stop_clock; [[ "$BASH_COMMAND" != "clear" ]] && __BBOZOS_FETCH_TIME_ROW=0' DEBUG
trap '__bbozos_stop_clock' EXIT
PROMPT_COMMAND=__bbozos_prompt
