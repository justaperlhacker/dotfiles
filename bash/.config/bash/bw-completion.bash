#!/usr/bin/env bash
# bash completion for the Bitwarden CLI (bw)
#
# Converted from `bw completion --shell zsh` (bw 2026.11.1). Upstream only ships
# a zsh generator, so refresh this file when the CLI command tree changes.

_bw_node_opts() {
    case $1 in
        completion) REPLY="--shell" ;;
        config) REPLY="--web-vault --api --identity --icons --notifications --events --key-connector" ;;
        confirm) REPLY="--organizationid" ;;
        create) REPLY="--file --itemid --organizationid" ;;
        delete) REPLY="--itemid --organizationid -p --permanent" ;;
        device-approval/approve) REPLY="--organizationid" ;;
        device-approval/approve-all) REPLY="--organizationid" ;;
        device-approval/deny) REPLY="--organizationid" ;;
        device-approval/deny-all) REPLY="--organizationid" ;;
        device-approval/list) REPLY="--organizationid" ;;
        edit) REPLY="--organizationid" ;;
        export) REPLY="--output --format --password --organizationid" ;;
        generate) REPLY="-u --uppercase -l --lowercase -n --number -s --special -p --passphrase --length --words --minNumber --minSpecial --separator -c --capitalize --includeNumber --ambiguous" ;;
        get) REPLY="--itemid --output --organizationid" ;;
        import) REPLY="--formats --organizationid --keyfile --passwordenv --passwordfile" ;;
        list) REPLY="--search --url --folderid --collectionid --sharedfolderid --organizationid --trash --archived" ;;
        login) REPLY="--method --code --sso --apikey --passwordenv --passwordfile --check" ;;
        receive) REPLY="--password --passwordenv --passwordfile --obj --output" ;;
        report) REPLY="--no-check-exposed" ;;
        send) REPLY="-f --file -d --deleteInDays --password --emails -a --maxAccessCount --hidden -n --name --notes --fullObject" ;;
        send/create) REPLY="--file --text --hidden" ;;
        send/edit) REPLY="--itemid" ;;
        send/get) REPLY="--output --text" ;;
        send/receive) REPLY="--password --passwordenv --passwordfile --obj --output" ;;
        serve) REPLY="--hostname --port --disable-origin-protection" ;;
        sm/access-token/create) REPLY="--organizationid --machineaccountid --name --expires" ;;
        sm/access-token/list) REPLY="--organizationid --machineaccountid" ;;
        sm/access-token/revoke) REPLY="--organizationid --machineaccountid" ;;
        sm/access/get) REPLY="--organizationid" ;;
        sm/access/grant) REPLY="--organizationid --permission" ;;
        sm/access/revoke) REPLY="--organizationid" ;;
        sm/access/set) REPLY="--organizationid" ;;
        sm/counts) REPLY="--organizationid --projectid --machineaccountid" ;;
        sm/events) REPLY="--organizationid --machineaccountid --start --end" ;;
        sm/export) REPLY="--organizationid --output --passwordenv --passwordfile" ;;
        sm/grantees/list) REPLY="--organizationid" ;;
        sm/import) REPLY="--organizationid" ;;
        sm/machine-account/create) REPLY="--organizationid" ;;
        sm/machine-account/delete) REPLY="--organizationid" ;;
        sm/machine-account/edit) REPLY="--organizationid" ;;
        sm/machine-account/get) REPLY="--organizationid" ;;
        sm/machine-account/list) REPLY="--organizationid" ;;
        sm/project/create) REPLY="--organizationid" ;;
        sm/project/delete) REPLY="--organizationid" ;;
        sm/project/edit) REPLY="--organizationid" ;;
        sm/project/get) REPLY="--organizationid" ;;
        sm/project/list) REPLY="--organizationid" ;;
        sm/secret/create) REPLY="--organizationid" ;;
        sm/secret/delete) REPLY="--organizationid" ;;
        sm/secret/edit) REPLY="--organizationid" ;;
        sm/secret/get) REPLY="--organizationid" ;;
        sm/secret/list) REPLY="--organizationid --projectid" ;;
        sm/secret/restore-version) REPLY="--organizationid" ;;
        sm/secret/versions) REPLY="--organizationid" ;;
        sm/trash/empty) REPLY="--organizationid --all" ;;
        sm/trash/list) REPLY="--organizationid" ;;
        sm/trash/restore) REPLY="--organizationid --all" ;;
        sync) REPLY="-f --force --last" ;;
        unlock) REPLY="--check --passwordenv --passwordfile" ;;
        *) REPLY="" ;;
    esac
}

_bw_node_commands() {
    case $1 in
        device-approval) REPLY="list approve approve-all deny deny-all help" ;;
        root) REPLY="sdk-version login logout lock unlock sync generate encode config update completion status list get create edit delete restore move confirm import export share archive send receive report device-approval sm serve help" ;;
        send) REPLY="list template get receive create edit remove-password delete help" ;;
        sm) REPLY="project secret machine-account access-token trash access grantees counts events export import template help" ;;
        sm/access) REPLY="get set grant revoke" ;;
        sm/access-token) REPLY="list create revoke" ;;
        sm/grantees) REPLY="list" ;;
        sm/machine-account) REPLY="list get create edit delete" ;;
        sm/project) REPLY="list get create edit delete" ;;
        sm/secret) REPLY="list get create edit delete versions restore-version" ;;
        sm/trash) REPLY="list restore empty" ;;
        *) REPLY="" ;;
    esac
}

_bw_takes_arg() {
    local node=$1 opt=$2

    [[ $opt == *=* ]] && return 1

    if [[ $node == send ]]; then
        case $opt in
            -d|-a|-n) return 0 ;;
        esac
    fi

    case $opt in
        --session|--method|--code|--passwordenv|--passwordfile|--length|--words|--minNumber|--minSpecial|--separator|--web-vault|--api|--identity|--icons|--notifications|--events|--key-connector|--shell|--search|--url|--folderid|--sharedfolderid|--collectionid|--organizationid|--itemid|--output|--file|--keyfile|--format|--password|--emails|--deleteInDays|--maxAccessCount|--name|--notes|--projectid|--machineaccountid|--expires|--permission|--start|--end|--text) return 0 ;;
    esac
    return 1
}

_bw_positional() {
    case "$1:$2" in
        list:0) REPLY="items folders collections org-collections org-members organizations" ;;
        get:0) REPLY="item username password uri totp notes exposed attachment folder collection org-collection organization template fingerprint send" ;;
        create:0) REPLY="item attachment folder org-collection" ;;
        edit:0) REPLY="item item-collections folder org-collection" ;;
        delete:0) REPLY="item attachment folder org-collection" ;;
        restore:0) REPLY="item" ;;
        confirm:0) REPLY="org-member" ;;
        report:0) REPLY="password-health" ;;
        archive:0) REPLY="item" ;;
        config:0) REPLY="server" ;;
        send/template:0) REPLY="send.text text send.file file" ;;
        import:0) REPLY="1password1pif 1password1pux 1passwordmaccsv 1passwordwincsv arccsv ascendocsv avastcsv avastjson aviracsv bitwardencsv bitwardenjson blackberrycsv blurcsv bravecsv buttercupcsv chromecsv clipperzhtml codebookcsv dashlanecsv dashlanejson delineacsv delineaxml edgecsv encryptrcsv enpasscsv enpassjson firefoxcsv fsecurefsk gnomejson kasperskytxt keepass2xml keepasskdbx keepassxcsv keeper keepercsv keeperjson lastpasscsv logmeoncecsv meldiumcsv msecurecsv mykicsv netwrixpasswordsecure nordpasscsv onepassword operacsv padlockcsv passboltcsv passkeepcsv passkyjson passmanjson passpackcsv passwordagentcsv passwordbossjson passworddepot17xml passworddragonxml passwordwallettxt passwordxpcsv protonpass psonojson pwsafexml remembearcsv roboformcsv safaricsv safeincloudxml saferpasscsv securesafecsv splashidcsv stickypasswordxml truekeycsv upmcsv vivaldicsv yoticsv zohovaultcsv" ;;
        *) REPLY="" ;;
    esac
}

_bw() {
    local cur prev words cword
    _init_completion -n =: || return

    local node=root i w
    local -a pos=()

    for ((i = 1; i < cword; i++)); do
        w=${words[i]}

        if [[ $w == -* ]]; then
            if _bw_takes_arg "$node" "$w"; then
                ((i++))
            fi
            continue
        fi

        case "$node/$w" in
            root/sdk-version) node="sdk-version" ;;
            root/login) node="login" ;;
            root/logout) node="logout" ;;
            root/lock) node="lock" ;;
            root/unlock) node="unlock" ;;
            root/sync) node="sync" ;;
            root/generate) node="generate" ;;
            root/encode) node="encode" ;;
            root/config) node="config" ;;
            root/update) node="update" ;;
            root/completion) node="completion" ;;
            root/status) node="status" ;;
            root/list) node="list" ;;
            root/get) node="get" ;;
            root/create) node="create" ;;
            root/edit) node="edit" ;;
            root/delete) node="delete" ;;
            root/restore) node="restore" ;;
            root/move) node="move" ;;
            root/confirm) node="confirm" ;;
            root/import) node="import" ;;
            root/export) node="export" ;;
            root/share) node="share" ;;
            root/archive) node="archive" ;;
            root/send) node="send" ;;
            root/receive) node="receive" ;;
            root/report) node="report" ;;
            root/device-approval) node="device-approval" ;;
            root/sm) node="sm" ;;
            root/serve) node="serve" ;;
            root/help) node="root" ;;
            send/list) node="send/list" ;;
            send/template) node="send/template" ;;
            send/get) node="send/get" ;;
            send/receive) node="send/receive" ;;
            send/create) node="send/create" ;;
            send/edit) node="send/edit" ;;
            send/remove-password) node="send/remove-password" ;;
            send/delete) node="send/delete" ;;
            send/help) node="send" ;;
            device-approval/list) node="device-approval/list" ;;
            device-approval/approve) node="device-approval/approve" ;;
            device-approval/approve-all) node="device-approval/approve-all" ;;
            device-approval/deny) node="device-approval/deny" ;;
            device-approval/deny-all) node="device-approval/deny-all" ;;
            device-approval/help) node="device-approval" ;;
            sm/project) node="sm/project" ;;
            sm/secret) node="sm/secret" ;;
            sm/machine-account) node="sm/machine-account" ;;
            sm/access-token) node="sm/access-token" ;;
            sm/trash) node="sm/trash" ;;
            sm/access) node="sm/access" ;;
            sm/grantees) node="sm/grantees" ;;
            sm/counts) node="sm/counts" ;;
            sm/events) node="sm/events" ;;
            sm/export) node="sm/export" ;;
            sm/import) node="sm/import" ;;
            sm/template) node="sm/template" ;;
            sm/help) node="sm" ;;
            sm/project/list) node="sm/project/list" ;;
            sm/project/get) node="sm/project/get" ;;
            sm/project/create) node="sm/project/create" ;;
            sm/project/edit) node="sm/project/edit" ;;
            sm/project/delete) node="sm/project/delete" ;;
            sm/secret/list) node="sm/secret/list" ;;
            sm/secret/get) node="sm/secret/get" ;;
            sm/secret/create) node="sm/secret/create" ;;
            sm/secret/edit) node="sm/secret/edit" ;;
            sm/secret/delete) node="sm/secret/delete" ;;
            sm/secret/versions) node="sm/secret/versions" ;;
            sm/secret/restore-version) node="sm/secret/restore-version" ;;
            sm/machine-account/list) node="sm/machine-account/list" ;;
            sm/machine-account/get) node="sm/machine-account/get" ;;
            sm/machine-account/create) node="sm/machine-account/create" ;;
            sm/machine-account/edit) node="sm/machine-account/edit" ;;
            sm/machine-account/delete) node="sm/machine-account/delete" ;;
            sm/access-token/list) node="sm/access-token/list" ;;
            sm/access-token/create) node="sm/access-token/create" ;;
            sm/access-token/revoke) node="sm/access-token/revoke" ;;
            sm/trash/list) node="sm/trash/list" ;;
            sm/trash/restore) node="sm/trash/restore" ;;
            sm/trash/empty) node="sm/trash/empty" ;;
            sm/access/get) node="sm/access/get" ;;
            sm/access/set) node="sm/access/set" ;;
            sm/access/grant) node="sm/access/grant" ;;
            sm/access/revoke) node="sm/access/revoke" ;;
            sm/grantees/list) node="sm/grantees/list" ;;
                *) pos+=("$w") ;;
        esac
    done

    if [[ $cur != -* ]] && _bw_takes_arg "$node" "$prev"; then
        case $prev in
            --shell)
                COMPREPLY=($(compgen -W "zsh" -- "$cur"))
                ;;
            --format)
                COMPREPLY=($(compgen -W "csv json encrypted_json zip" -- "$cur"))
                ;;
            --permission)
                COMPREPLY=($(compgen -W "read read-write" -- "$cur"))
                ;;
            --file|--output|--keyfile|--passwordfile)
                _filedir
                ;;
        esac
        return
    fi

    if [[ $cur == -* ]]; then
        _bw_node_opts "$node"
        COMPREPLY=($(compgen -W "$_bw_global_opts $REPLY" -- "$cur"))
        return
    fi

    _bw_node_commands "$node"
    if [[ -n $REPLY && ${#pos[@]} -eq 0 ]]; then
        COMPREPLY=($(compgen -W "$REPLY" -- "$cur"))
        return
    fi

    _bw_positional "$node" "${#pos[@]}"
    if [[ -n $REPLY ]]; then
        COMPREPLY=($(compgen -W "$REPLY" -- "$cur"))
    elif [[ $node == import && ${#pos[@]} -eq 1 ]]; then
        _filedir
    fi
}

_bw_global_opts="--pretty --raw --response --cleanexit --quiet --nointeraction --session -v --version -h --help"

complete -F _bw bw
