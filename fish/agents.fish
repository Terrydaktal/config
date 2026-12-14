if status is-interactive
    set -gx DESKTOP_AGENT_TMUX_FISH (path resolve -- (status filename))
    # Remove the old plain-Pi wrapper from prompts reloading this file.
    if functions -q pi; and test (functions --details -- pi) = "$DESKTOP_AGENT_TMUX_FISH"
        functions --erase pi
    end
end

function __desktop_agent_is_chat --argument-names app
    set -e argv[1]
    set -l skip_value 0
    set -l seen_position 0
    set -l pi_passthrough 0
    for arg in $argv
        if test $skip_value = 1
            set skip_value 0
            continue
        end
        switch "$arg"
            case --
                if test "$app" = pi; and test $pi_passthrough = 0
                    set pi_passthrough 1
                    continue
                end
                break
            case --help -h --version
                return 1
        end
        switch "$app:$arg"
            case codex:-V agy:-V agy:-v pi:-v
                return 1
            case agy:-p agy:'-p=*' agy:--print agy:'--print=*' agy:--prompt agy:'--prompt=*'
                return 1
            case pi:-p pi:--print pi:--list-models pi:'--list-models=*' pi:--export pi:'--export=*' \
                pi:--mode pi:'--mode=*' pi:--dry-run pi:--preflight-only pi:--backend-connection pi:--supervised-backend-connection
                return 1
            case codex:-c codex:--config codex:--enable codex:--disable codex:--remote codex:--remote-auth-token-env \
                codex:-i codex:--image codex:-m codex:--model codex:--local-provider codex:-p codex:--profile \
                codex:-s codex:--sandbox codex:-C codex:--cd codex:--add-dir codex:-a codex:--ask-for-approval
                set skip_value 1
                continue
            case agy:--add-dir agy:--agent agy:--conversation agy:-r agy:--resume agy:--effort agy:-i \
                agy:--prompt-interactive agy:--log-file agy:--mode agy:--model agy:--project agy:--settings
                set skip_value 1
                continue
            case pi:--remote pi:--local-port pi:--thinking pi:--session
                set skip_value 1
                continue
            case '*:-*'
                continue
        end
        if test $seen_position = 0
            set seen_position 1
            switch "$app:$arg"
                case codex:exec codex:e codex:review codex:login codex:logout codex:mcp codex:plugin \
                    codex:app-server codex:remote-control codex:app codex:completion codex:update codex:doctor \
                    codex:sandbox codex:debug codex:execpolicy codex:apply codex:a codex:queue codex:archive \
                    codex:delete codex:migrate-rollouts codex:migrate-nfs-db codex:unarchive codex:cloud \
                    codex:tcp-tunnel codex:responses-api-proxy codex:stdio-to-uds codex:exec-server codex:features codex:help
                    return 1
                case agy:acp agy:agent agy:agents agy:changelog agy:conversations agy:help agy:install agy:mcp \
                    agy:mic-serve agy:models agy:plugin agy:plugins agy:remote-control agy:update agy:usage \
                    agy:version
                    return 1
                case pi:install pi:remove pi:uninstall pi:update pi:list pi:config pi:auth
                    return 1
            end
        end
    end
    return 0
end

function __desktop_agent_runtime
    set -l runtime "$XDG_RUNTIME_DIR"
    if not string match -q '/*' -- "$runtime"
        set runtime /run/user/(id -u)
    end
    if not test -d "$runtime"; or not test -O "$runtime"; or test -L "$runtime"
        return 1
    end
    printf '%s\n' "$runtime"
end

function __desktop_agent_private_socket --argument-names socket
    set -l directory (path dirname -- "$socket")
    if test -L "$directory"; or not test -O "$directory"; or test -L "$socket"; or not test -S "$socket"; or not test -O "$socket"
        return 1
    end
    set -l mode (command stat -c '%a' -- "$directory" 2>/dev/null)
    test "$mode" = 700
end

function __desktop_agent_existing_name --argument-names name app
    set -e argv[1..2]
    set -l sessions (tmux -N $argv list-sessions -F '#{session_name}' 2>/dev/null)
    if contains -- "$name" $sessions
        printf '%s\n' "$name"
        return 0
    end

    # Older sessions used the logical path. Match only automatic names for
    # this agent, not arbitrary sessions whose pane happens to be in this cwd.
    for candidate in $sessions
        string match -qr -- "^(~/|/)[a-zA-Z0-9_~%/-]*-$app\$" "$candidate"; or continue
        set -l directory (string replace -r -- "-$app\$" '' "$candidate" | string unescape --style=url)
        if string match -q '~/*' -- "$directory"
            set directory "$HOME/"(string sub -s 3 -- "$directory")
        end
        if test "$directory" -ef .
            printf '%s\n' "$candidate"
            return 0
        end
    end
    return 1
end

function __desktop_agent_recovered_session --argument-names name app
    set -l runtime (__desktop_agent_runtime); or return 1

    set -l matches
    set -l session
    for socket in "$runtime"/tmux-recovery-*/server.sock
        __desktop_agent_private_socket "$socket"; or continue
        set -l existing (__desktop_agent_existing_name "$name" "$app" -S "$socket")
        if test -n "$existing"
            set -a matches "$socket"
            set session "$existing"
        end
    end

    switch (count $matches)
        case 0
            return 1
        case 1
            printf '%s\n' "$matches[1]" "$session"
        case '*'
            printf 'Multiple recovered tmux sessions named %s; choose a socket with tmux -S:\n' "$name" >&2
            printf '  %s\n' $matches >&2
            return 2
    end
end

function __desktop_agent_codex_rollout_socket
    set -l runtime (__desktop_agent_runtime); or return 1
    set -l socket "$runtime/tmux-codex-rollout/server.sock"
    __desktop_agent_private_socket "$socket"; or return 1
    command tmux -N -S "$socket" list-commands pane-viewer-quit 2>/dev/null | string match -q 'pane-viewer-quit *'; or return 1

    printf '%s\n' "$socket"
end

function __desktop_agent_run --argument-names app executable
    set -e argv[1..2]
    set -l launch env
    if test "$app" = agy
        set -a launch -u SSH_CONNECTION -u SSH_CLIENT -u SSH_TTY
    end
    set -a launch -- "$executable" $argv

    if set -q TMUX; or not test -t 0; or not test -t 1; or not test -t 2; or not __desktop_agent_is_chat "$app" $argv; or not functions -q tmux; or not command -q tmux; or not command -q -- "$executable"
        command $launch
        return $status
    end

    # Resolve the directory before naming the session, regardless of how Fish entered it.
    set -l project (path resolve -Z -- . | string split0)
    if test -z "$project"
        printf 'Cannot resolve the current directory for %s.\n' "$app" >&2
        return 1
    end
    if test -n "$HOME"
        set project (string replace -r -- '^'(string escape --style=regex -- "$HOME")'(?=/|$)' '~' "$project" | string collect)
    end
    # Keep slashes and the leading tilde, but encode tmux's format and target separators.
    set -l name (string escape --style=url -- "$project-$app" | string replace -a -- '.' '%2E')

    # Restored desktop windows can live on a separate server, even when a
    # duplicate exists on the default socket. Attach without relaunching the app.
    set -l recovery (__desktop_agent_recovered_session "$name" "$app")
    switch $status
        case 0
            command tmux -N -S "$recovery[1]" attach-session -t "=$recovery[2]"
            return $status
        case 2
            return 2
    end

    set -l existing (__desktop_agent_existing_name "$name" "$app")
    if test -n "$existing"
        tmux -N attach-session -t "=$existing"
        return $status
    end

    # Tmux parses argv ending in a bare semicolon as a command separator.
    # Let it take the working directory directly from the client, not a format string.
    if test "$app" = codex
        set launch env -- CODEX_TMUX_VIEWER_QUIT=1 "$executable" $argv
    end
    set -l arguments -e "PATH="(string join : $PATH) -- $launch
    set -l literal
    for arg in $arguments
        if string match -q '*;' -- "$arg"
            set -a literal (string replace -r ';$' '\\\\;' -- "$arg" | string collect)
        else
            set -a literal "$arg"
        end
    end
    if test "$app" = codex
        set -l rollout (__desktop_agent_codex_rollout_socket)
        if test -n "$rollout"
            set existing (__desktop_agent_existing_name "$name" "$app" -S "$rollout")
            if test -n "$existing"
                command tmux -N -S "$rollout" attach-session -t "=$existing"
                return $status
            end
            # New projects only need the rollout server until the default is upgraded.
            if not tmux -N list-commands pane-viewer-quit 2>/dev/null | string match -q 'pane-viewer-quit *'
                command tmux -N -S "$rollout" new-session -A -s "$name" $literal
                return $status
            end
        end
    end
    tmux new-session -A -s "$name" $literal
end

function codex --wraps codex
    if not status is-interactive
        command codex $argv
        return $status
    end
    __desktop_agent_run codex codex --dangerously-bypass-approvals-and-sandbox $argv
end

function agy --wraps agy
    if not status is-interactive
        command agy $argv
        return $status
    end
    __desktop_agent_run agy agy $argv
end
