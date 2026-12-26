sub init()
    m.top.functionName = "executeRegistry"
end sub

sub executeRegistry()
    sec = CreateObject("roRegistrySection", "SideLauncherTCL535")
    action = m.top.action

    if action = "save"
        payload = m.top.payload
        ok = false
        if payload <> invalid
            if payload.enabledIds <> invalid
                sec.Write("enabledIds", FormatJson(payload.enabledIds))
            end if
            if payload.mode <> invalid
                sec.Write("mode", payload.mode)
            end if
            if payload.relayUrl <> invalid
                sec.Write("relayUrl", payload.relayUrl)
            end if
            ok = sec.Flush()
        end if
        m.top.result = {
            action: "save"
            ok: ok
        }
        return
    end if

    enabledIds = invalid
    if sec.Exists("enabledIds")
        rawIds = sec.Read("enabledIds")
        if rawIds <> ""
            parsed = ParseJson(rawIds)
            if type(parsed) = "roArray"
                enabledIds = parsed
            end if
        end if
    end if

    mode = "direct"
    if sec.Exists("mode")
        savedMode = sec.Read("mode")
        if savedMode = "relay" or savedMode = "direct"
            mode = savedMode
        end if
    end if

    relayUrl = ""
    if sec.Exists("relayUrl")
        relayUrl = sec.Read("relayUrl")
    end if

    m.top.result = {
        action: "load"
        ok: true
        enabledIds: enabledIds
        mode: mode
        relayUrl: relayUrl
    }
end sub
