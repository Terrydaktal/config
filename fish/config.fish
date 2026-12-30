# Environment Variables
if not set -q PASSGEN_PEPPER
    set -gx PASSGEN_PEPPER "REDACTED"
end

set -gx TRASH_EXCEPTIONS "paru makepkg yay trigger.sh"

set -gx HF_HOME /data/.cache/huggingface

set -gx JAVA_HOME /usr/lib/jvm/java-17-openjdk
set -l _unique_path
for _path_entry in $PATH
    if not contains -- "$_path_entry" $_unique_path
        set -a _unique_path "$_path_entry"
    end
end
set -l _ordered_path
if contains -- "$HOME/.local/bin" $_unique_path
    set -a _ordered_path "$HOME/.local/bin"
end
for _path_entry in $_unique_path
    if not contains -- "$_path_entry" $_ordered_path
        set -a _ordered_path "$_path_entry"
    end
end
set -gx PATH $_ordered_path

set -l _ls_colors_file "$HOME/.config/fish/ls_colours.dircolors"
set -l _ls_colors_mtime
if test -f "$_ls_colors_file"
    set _ls_colors_mtime (command stat -c %y -- "$_ls_colors_file" 2>/dev/null)
end
set -l _refresh_ls_colors 0
if not set -q LS_COLORS; or test -z "$LS_COLORS"
    set _refresh_ls_colors 1
else if test -n "$_ls_colors_mtime"; and set -q FSX_LS_COLORS_MTIME; and test "$FSX_LS_COLORS_MTIME" != "$_ls_colors_mtime"
    set _refresh_ls_colors 1
end
if test $_refresh_ls_colors -eq 1
    set -gx LS_COLORS (dircolors -b "$_ls_colors_file" | string match -r "^LS_COLORS='.*';\$" | string replace -r "^LS_COLORS='(.*)';\$" '$1')
end
if test -n "$_ls_colors_mtime"
    set -gx FSX_LS_COLORS_MTIME "$_ls_colors_mtime"
end
set -gx EZA_COLORS $LS_COLORS
    
if status is-interactive
    
    if not functions -q __zoxide_z
        zoxide init fish | source
    end
    
    # Interactive Session Environment Variables

    #Abbreviations
    abbr --add --position anywhere -- '*' '{.,}*'

    # Path
    contains -- "$HOME/.local/bin" $PATH; or fish_add_path "$HOME/.local/bin"
    contains -- "$HOME/.cargo/bin" $PATH; or fish_add_path "$HOME/.cargo/bin"
    if test -d "$JAVA_HOME/bin"
        contains -- "$JAVA_HOME/bin" $PATH; or fish_add_path "$JAVA_HOME/bin"
    end

    # Aliases
    alias mv '~/.local/bin/copy --move'
    alias cp '~/.local/bin/copy'
    alias tree '~/.local/bin/tree -FaG -L 3 -T 10 --hyperlink=auto --color=auto'
    alias mkdir 'mkdir -p'   
    alias ls 'twig -FU --almost-all'
    alias la 'ls -la'
    alias which 'command twig --which --color always --hyperlink=auto'
    alias pwd 'ls -lnX'
    alias dust 'ls -Sa --sort size --reverse'
    alias tile 'tile_windows 3' 
    alias lt 'tree'
    alias t 'lt'
    alias l 'la'
    source (path dirname (path resolve (status filename)))/agents.fish
    alias f 'unearth --index-if-watched -CH -F --color=always --hyperlink'
    alias ff 'unearth --index-if-watched "*" -CHl -F --color=always --hyperlink --sort date desc --reverse'

    # Functions
    function cd; if set -q argv[1]; __zoxide_z $argv; else; set -l t (friz --height 40% --reverse --refresh-source-once --header="Select path" --source unearth --index "*" -d -H --color=never .); test -n "$t"; and if test -d "$t"; __zoxide_z "$t"; else; __zoxide_z (dirname -- "$t"); end; end; end
    function cdi; __zoxide_zi $argv; end
    function mkcd; command mkdir -p -- $argv; and cd -- $argv[1]; end
    function nano
        if set -q argv[1]
            command nano $argv
            return
        end
        set -l file /tmp/fzf-history-$USER/universal-last-files-$fish_pid
        if test -s "$file"
            set -l t (friz --height 40% --reverse --header="Select file" < "$file")
        else
            set -l t (friz --height 40% --reverse --header="Select file")
        end
        test -n "$t"; and command nano "$t"
    end
    function expose; set -l target (realpath $argv[1]); set -l name (test (count $argv) -gt 1; and echo $argv[2]; or basename $argv[1]); ln -sf $target ~/.local/bin/$name; echo "Exposed $target as $name"; end; abbr -a expose expose
    function unexpose; set -l target "$HOME/.local/bin/"(basename $argv); if test -L $target; rm $target; echo "Unexposed $target"; else; echo "Error: $target is not a symlink in local bin"; end; end; abbr -a unexpose unexpose
    # BEGIN sudo alias resolution
    # Resolve literal aliases as argv, never as executable shell source.
    function __sudo_resolve
        set -l seen
        set -l prefix
        set -l literal 0
        set -l lookup 1
        while set -q argv[1]; and test -n "$argv[1]"
            test $literal -eq 1; and break
            switch "$argv[1]"
                case command
                    set -e argv[1]
                    set literal 1
                    continue
                case env
                    set -l env_command (command -s env)
                    if test -z "$env_command"
                        printf 'sudo: env executable not found\n' >&2
                        return 2
                    end
                    string match -q '/*' -- "$env_command"; or set env_command "$PWD/$env_command"
                    set -a prefix "$env_command"
                    set -e argv[1]
                    while set -q argv[1]; and string match -rq '^[A-Za-z_][A-Za-z0-9_]*=' -- "$argv[1]"
                        string match -q 'PATH=*' -- "$argv[1]"; and set lookup 0
                        set -a prefix "$argv[1]"
                        set -e argv[1]
                    end
                    if not set -q argv[1]; or string match -q -- '-*' "$argv[1]"
                        printf 'sudo: env requires literal assignments followed by a command; use an explicit executable for other env modes\n' >&2
                        return 2
                    end
                    set literal 1
                    continue
            end
            functions -q -- "$argv[1]"; or break
            if contains -- "$argv[1]" $seen
                printf 'sudo: alias cycle involving %s\n' "$argv[1]" >&2
                return 2
            end
            set -a seen "$argv[1]"
            set -l details (functions --details --verbose -- "$argv[1]")
            if not string match -q 'alias *' -- "$details[5]"
                # With sudo, nano is an external editor, not the user-session picker.
                if test "$argv[1]" = nano
                    break
                end
                printf 'sudo: %s is a shell function, not a command alias; use its external command explicitly\n' "$argv[1]" >&2
                return 2
            end
            # Saved Fish aliases can include whitespace-only lines before end.
            set -l definition (functions --no-details --color=never -- "$argv[1]" | string match -rv '^[[:space:]]*$')
            if test (count $definition) -ne 3; or not string match -q '* $argv' -- "$definition[2]"
                printf 'sudo: only single-command literal aliases can be elevated automatically\n' >&2
                return 2
            end
            set -l body (string replace -r ' \$argv$' '' -- (string trim -- "$definition[2]"))
            printf '%s\n' "$body" | read --local --tokenize-raw --list raw
            or return 2
            for token in $raw
                # Quoted literal operators are data; unquoted shell syntax is not.
                if string match -rq "^'([^'\\\\]|\\\\.)*'\$" -- "$token"; or string match -rq '^"([^"\\\\$()]|\\\\.)*"$' -- "$token"
                    continue
                end
                set -l plain (string replace -ra '\\\\.' '' -- "$token")
                if string match -rq "[\\s'\";|&<>\$()*?{}#]" -- "$plain"
                    printf 'sudo: unsupported shell syntax in alias %s; use a literal command alias\n' "$argv[1]" >&2
                    return 2
                end
            end
            printf '%s\n' "$body" | read --local --tokenize --list words
            or return 2
            set argv $words $argv[2..-1]
        end
        if not set -q argv[1]; or test -z "$argv[1]"
            printf 'sudo: missing external command\n' >&2
            return 2
        end
        if string match -q -- '-*' "$argv[1]"
            printf 'sudo: the resolved command cannot be an option; use an explicit executable path\n' >&2
            return 2
        end
        if test "$argv[1]" = rm
            set argv[1] "$HOME/.local/bin/trash"
        else if test (path basename -- "$argv[1]") = unearth
            set -l index 2
            while set -q argv[$index]
                test "$argv[$index]" = --; and break
                if test "$argv[$index]" = --index-if-watched
                    set argv[$index] --live
                end
                set index (math $index + 1)
            end
        end
        if string match -q '~/*' -- "$argv[1]"
            set argv[1] "$HOME/"(string sub -s 3 -- "$argv[1]")
        end
        if test $lookup -eq 1
            set -l executable (command -s -- "$argv[1]")
            if test -n "$executable"
                string match -q '/*' -- "$executable"; or set executable "$PWD/$executable"
                set argv[1] "$executable"
            end
        end
        string join0 -- $prefix $argv
    end

    # Erasing also removes a previously loaded fish_prompt event handler.
    functions -e sudo
    function sudo
        set -l original $argv
        if test (count $argv) -eq 1; and test "$argv[1]" = -h
            command sudo $original
            return
        end
        argparse --name=sudo --stop-nonopt A/askpass b/background B/bell C/close-from= D/chdir= E preserve-env=? e/edit g/group= H/set-home h/host= help i/login K/remove-timestamp k/reset-timestamp l/list N/no-update n/non-interactive P/preserve-groups p/prompt= R/chroot= r/role= S/stdin s/shell T/command-timeout= t/type= U/other-user= u/user= V/version v/validate auth-type= approval-type= -- $argv
        or return 2
        if not set -q argv[1]; or set -q _flag_e; or set -q _flag_i; or set -q _flag_s; or set -q _flag_l; or set -q _flag_v; or set -q _flag_V; or set -q _flag_help; or set -q _flag_K
            command sudo $original
            return
        end
        set -l prefix_count (math (count $original) - (count $argv))
        set -l prefix
        if test $prefix_count -gt 0
            set prefix $original[1..$prefix_count]
        end
        while set -q argv[1]; and string match -rq '^[A-Za-z_][A-Za-z0-9_]*=' -- "$argv[1]"
            set -a prefix "$argv[1]"
            set -e argv[1]
        end
        if not set -q argv[1]
            command sudo $original
            return
        end
        set -l resolved (__sudo_resolve $argv | string split0)
        set -q resolved[1]; or return 2
        command sudo $prefix $resolved
    end
    # END sudo alias resolution
    functions -e show_timestamp_after_command 2>/dev/null
    function show_timestamp_after_command --on-event fish_postexec
        set -l _cmd (string trim -- "$argv[1]")
        test -n "$_cmd"; or return
        set -l _duration_ns "$CMD_DURATION_NS"
        if not string match -rq '^[0-9]+$' -- "$_duration_ns"
            set _duration_ns 0
        end
        set -l _ms (math -s0 "$_duration_ns / 1000000")
        set -l _ns (math "$_duration_ns % 1000000")
        set_color grey
        printf "[%s] %d.%06d ms elapsed\n" (date "+%d/%m/%y %H:%M:%S") $_ms $_ns
        set_color normal
    end
    functions -e __restore_ibeam_cursor 2>/dev/null
    function __restore_ibeam_cursor --on-event fish_prompt; test -t 1; and builtin printf '\e[6 q'; end
    function clipboard; if not isatty stdin; fish_clipboard_copy; else if count $argv > /dev/null; fish_clipboard_copy < $argv[1]; else; echo "Usage: cat file | clipboard  OR  clipboard filename"; end; end
	    function smart_ctrl_up; set -l c (commandline); set -l c_trimmed (string trim -- "$c"); set -l current_token (commandline -t); set -l search_dir "$PWD"; set -l token_path "$current_token"; if string match -rq '^~($|/)' -- "$token_path"; set token_path (string replace -r '^~' "$HOME" -- "$token_path"); end; if test -n "$current_token"; if test -d "$token_path"; set search_dir "$token_path"; else; set -l parent (path dirname -- "$token_path" 2>/dev/null); if test -d "$parent"; set search_dir "$parent"; end; end; end; set -l r; if test -z "$c_trimmed"; set r (friz --height 40% --reverse --refresh-source-once --header="Select path" --source unearth --index "*" -H --color=never "$search_dir"); set r (string trim -- "$r"); set -l resolved (path resolve -- "$r" 2>/dev/null); if test -n "$resolved"; set r "$resolved"; end; if test -n "$r"; if test -d "$r"; __zoxide_cd -- "$r"; commandline -r -- ""; else if test -e "$r"; command xdg-open "$r" >/dev/null 2>&1 &; commandline -r -- ""; else; commandline -i (string escape -- "$r"); end; end; commandline -f repaint; return; end; switch "$c"; case 'cd*'; set r (friz --height 40% --reverse --refresh-source-once --header="Select path" --source unearth --index "*" -d -H --color=never "$search_dir"); case 'nano*' 'cat*'; set r (friz --height 40% --reverse --refresh-source-once --header="Select path" --source unearth --index "*" -f -H --color=never "$search_dir"); case '*'; set r (friz --height 40% --reverse --refresh-source-once --header="Select path" --source unearth --index "*" -H --color=never "$search_dir"); end; if test -n "$r"; if test -n "$current_token"; commandline -t -- (string escape -- "$r"); else; commandline -i (string escape -- "$r"); end; end; commandline -f repaint; end
	    function smart_prevd; prevd; commandline -f repaint; end
	    function smart_nextd; nextd; commandline -f repaint; end
	    functions -e __zoxide_auto_report 2>/dev/null
	    function __zoxide_auto_report --on-event fish_postexec
	        set -l tokens (commandline --input="$argv[1]" --tokens-expanded 2>/dev/null)
	        set -l paths
	        for a in $tokens
	            set -l p (path resolve -- "$a" 2>/dev/null)
	            if test -n "$p"
	                if test -d "$p"
	                    set -a paths "$p"
	                else if test -e "$p"
	                    set -a paths (path dirname -- "$p")
	                end
	            end
	        end
	        if test (count $paths) -gt 0
	            command zoxide add -- $paths
	        end
	    end
	    function smart_enter
	        set -l buffer (commandline --current-buffer | string collect --no-trim-newlines)
	        set -l search
	        set -l padding
	        # Preserve a literal trailing bracket in a plain zoxide search.
	        if string match -qr '\A(?<search>[ \t]*cdi?(?:[ \t]+[\p{L}\p{M}\p{N}._/-]+)+)\[(?<padding>[ \t]*)\n\z' -- "$buffer"
	            commandline --replace -- "$search"'\['"$padding"
	        end
	        commandline -f execute
	    end
	    function xfce_click_handler; set -l marker "__XFCE_CLICK__:"; set -l buf (commandline -b); set -l trimmed (string trim -- "$buf"); if not string match -q "*$marker*" -- "$trimmed"; commandline -f repaint; return; end; set -l clicked (string replace -r "^.*$marker" "" "$trimmed"); set clicked (string trim -- "$clicked"); set clicked (string replace -a '\x1f' '' "$clicked"); set clicked (string replace -r '[[:cntrl:]]+' '' "$clicked"); set clicked (string replace -r '^--[[:space:]]+' "" "$clicked"); set -l before_marker (string replace -r "$marker.*\$" "" "$trimmed"); set before_marker (string replace -r '^--[[:space:]]+' "" -- (string trim -- "$before_marker")); if test -d "$clicked"; and test -z "$before_marker"; __zoxide_cd -- "$clicked"; commandline -r -- ""; commandline -f repaint; return; end; set -l cleaned (string replace -a $marker "" "$trimmed"); set cleaned (string replace -a '\x1f' '' "$cleaned"); set cleaned (string replace -r '[[:cntrl:]]+' '' "$cleaned"); set cleaned (string replace -r '^--[[:space:]]+' "" "$cleaned"); commandline -r -- "$cleaned"; commandline -f repaint; end

    # Binds
	    bind --erase \r
	    bind -M insert \r smart_enter
	    bind -M default \r smart_enter
	    bind -M insert \x1f xfce_click_handler
	    bind -M default \x1f xfce_click_handler
	    bind \e\[1\;5A smart_ctrl_up
	    bind -M insert \e\[1\;3D smart_prevd
	    bind -M insert \e\[1\;3C smart_nextd
    bind -M default \e\[1\;3D smart_prevd
    bind -M default \e\[1\;3C smart_nextd
    bind -M insert alt-left smart_prevd
    bind -M insert alt-right smart_nextd
    bind -M default alt-left smart_prevd
    bind -M default alt-right smart_nextd
    bind -M insert alt-backspace backward-kill-word
    bind -M default alt-backspace backward-kill-word
    bind -M insert \e\177 backward-kill-word
    bind -M default \e\177 backward-kill-word

end

if status is-interactive; and command -q nvidia-settings; and set -q XDG_RUNTIME_DIR; and test -d "$XDG_RUNTIME_DIR"
    set -l nvidia_marker "$XDG_RUNTIME_DIR/fsx-nvidia-powermizer"
    if command mkdir "$nvidia_marker" >/dev/null 2>&1
        begin
            command nvidia-settings -a "[gpu:0]/GPUPowerMizerMode=1" >/dev/null 2>&1
            or command rmdir "$nvidia_marker" >/dev/null 2>&1
        end &
    end
end

# PCman scale fix
alias pcmanfm='env GDK_DPI_SCALE=1.5 pcmanfm'
