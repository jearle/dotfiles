DIR=${0:a:h}

. $DIR/git-prompt.sh

BGREEN='%F{green}%B'
GREEN='%F{green}'
BRED='%F{red}%B'
RED='%F{red}'
BBLUE='%F{blue}%B'
BLUE='%F{blue}'
YELLOW='%F{yellow}%B'
BMAGENTA='%F{magenta}%B'
MAGENTA='%F{magenta}'
BCYAN='%F{cyan}%B'
LBLUE='%F{cyan}'
GRAY='%F{white}'
DIM=$'%{\e[2m%}'
NORMAL=$'%f%b%{\e[0m%}'

GIT_PS1_SHOWDIRTYSTATE=1
GIT_PS1_SHOWSTASHSTATE=1
GIT_PS1_SHOWUNTRACKEDFILES=1
GIT_PS1_SHOWUPSTREAM="auto"
GIT_PS1_STATESEPARATOR=' '
GIT_PS1_DESCRIBE_STYLE="branch"
GIT_PS1_SHOWCOLORHINTS=1

_ps1_header() {
  local git_info
  git_info="$(__git_ps1)"
  if [[ -n "$git_info" ]]; then
    print -rn -- " ${DIM}┌${NORMAL}${BBLUE}${git_info}${NORMAL}"$'\n'" ${DIM}├${NORMAL} ${BMAGENTA}◆${NORMAL} ${BCYAN}%m${NORMAL}"
  else
    print -rn -- " ${DIM}┌${NORMAL} ${BMAGENTA}◆${NORMAL} ${BCYAN}%m${NORMAL}"
  fi
}

TIME='%* | %D{%Y-%m-%d}'
MY_PATH='%~'

setopt PROMPT_SUBST
PS1=$(cat <<EOF

\$(_ps1_header)
 ${DIM}├${NORMAL} ${YELLOW}${TIME}${NORMAL}
 ${DIM}├${NORMAL} ${BGREEN}${MY_PATH}${NORMAL}
 ${DIM}└${NORMAL} ${RED}> ${NORMAL}
EOF
)

