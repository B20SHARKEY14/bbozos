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
__BBOZOS_IN_PROMPT=0

__bbozos_stop_clock() {
    if [[ -n "$__BBOZOS_CLOCK_PID" ]]; then
        kill "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        wait "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
        __BBOZOS_CLOCK_PID=""
    fi
}

clear() {
    __bbozos_stop_clock
    tput clear 2>/dev/null || printf '\033[H\033[2J'
    if command -v bbozosfetch >/dev/null 2>&1; then
        bbozosfetch
        __BBOZOS_FETCH_TIME_ROW=11
    fi
}

if [[ -z "${__BBOZOS_BANNER_SHOWN:-}" ]]; then
    export __BBOZOS_BANNER_SHOWN=1
    if command -v bbozosfetch >/dev/null 2>&1; then
        bbozosfetch
        # On tty1 login, agetty prints 3 header lines (rows 1..3), placing Time/Date: on row 14
        __BBOZOS_FETCH_TIME_ROW=14
    fi
fi

__bbozos_start_clock() {
    __bbozos_stop_clock
    local time_row="$__BBOZOS_FETCH_TIME_ROW"
    (
        trap 'exit 0' TERM INT HUP
        SC="$(tput sc 2>/dev/null || printf '\033[s')"
        RC="$(tput rc 2>/dev/null || printf '\033[u')"
        UP1="$(tput cuu1 2>/dev/null || printf '\033[1A')"
        EL="$(tput el 2>/dev/null || printf '\033[K')"
        CUP_FETCH=""
        if [[ "$time_row" -gt 0 ]]; then
            CUP_FETCH="$(tput cup $((time_row - 1)) 47 2>/dev/null || printf '\033[%d;48H' "$time_row")"
        fi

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

            if [[ -n "$CUP_FETCH" ]]; then
                printf '%s%s\033[0m%s%s%s' "$SC" "$CUP_FETCH" "$now_full" "$EL" "$RC"
            fi
            printf '%s%s\r\033[3C\033[1;33m%s\033[0m%s' "$SC" "$UP1" "$now_short" "$RC"
        done
    ) &
    __BBOZOS_CLOCK_PID=$!
    disown "$__BBOZOS_CLOCK_PID" 2>/dev/null || true
}

__bbozos_on_debug() {
    [[ "$__BBOZOS_IN_PROMPT" -eq 1 ]] && return
    __bbozos_stop_clock
    case "$BASH_COMMAND" in
        clear|bbozosfetch|fetch|__bbozos_*|PROMPT_COMMAND*) ;;
        *) __BBOZOS_FETCH_TIME_ROW=0 ;;
    esac
}

__bbozos_prompt() {
    local last_rc=$?
    __BBOZOS_IN_PROMPT=1
    __bbozos_stop_clock

    local CLOCK_FORMAT="12h"
    local SHOW_SECONDS="true"
    [ -r /etc/bbozos/clock.conf ] && . /etc/bbozos/clock.conf
    local tfmt
    if [[ "$CLOCK_FORMAT" == "24h" ]]; then
        tfmt=$([[ "$SHOW_SECONDS" == "true" ]] && echo '%H:%M:%S %Z' || echo '%H:%M %Z')
    else
        tfmt=$([[ "$SHOW_SECONDS" == "true" ]] && echo '%I:%M:%S %p %Z' || echo '%I:%M %p %Z')
    fi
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
    __BBOZOS_IN_PROMPT=0
    __bbozos_start_clock
}

trap '__bbozos_on_debug' DEBUG
trap '__bbozos_stop_clock' EXIT
PROMPT_COMMAND=__bbozos_prompt
