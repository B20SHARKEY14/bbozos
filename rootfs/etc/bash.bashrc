[[ $- != *i* ]] && return

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
export EDITOR=nano
export PAGER=less

alias ls='ls --color=auto'
alias ll='ls -lah --color=auto'
alias la='ls -A --color=auto'
alias grep='grep --color=auto'
alias bozopkg='pacman'

shopt -s checkwinsize
shopt -s histappend
HISTSIZE=5000
HISTFILESIZE=10000

__bbozos_prompt() {
    local last_rc=$?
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
}

PROMPT_COMMAND=__bbozos_prompt
