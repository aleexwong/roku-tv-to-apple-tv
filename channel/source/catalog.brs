function GetKnownMediaMeta() as Object
    return {
        "12": {
            kicker: "STREAMING"
            subtitle: "Movies, series and 4K Dolby Vision originals"
            cta: "Open"
            metaPill: "4K Dolby Vision"
            heroTint: "0xE5091468"
            iconUri: "pkg:/images/icon-12.png"
        }
        "837": {
            kicker: "VIDEO"
            subtitle: "Trending videos, live streams and subscriptions"
            cta: "Open"
            metaPill: "4K HDR"
            heroTint: "0xFF003358"
            iconUri: "pkg:/images/icon-837.png"
        }
        "13": {
            kicker: "STREAMING"
            subtitle: "Prime Originals, cinema rentals and live sports"
            cta: "Open"
            metaPill: "Prime Originals"
            heroTint: "0x00A8E168"
            iconUri: "pkg:/images/icon-13.png"
        }
        "551012": {
            kicker: "APPLE TV"
            subtitle: "Apple Originals, MLS Season Pass and library"
            cta: "Open"
            metaPill: "4K Dolby Atmos"
            heroTint: "0x94A3B866"
            iconUri: "pkg:/images/icon-551012.png"
        }
        "278425": {
            kicker: "STREAMING"
            subtitle: "HBO, Crave Originals and blockbuster films"
            cta: "Open"
            metaPill: "HBO • Crave"
            heroTint: "0x00A6E868"
            iconUri: "pkg:/images/icon-278425.png"
        }
        "229863": {
            kicker: "STREAMING"
            subtitle: "Paramount movies, Showtime and live TV"
            cta: "Open"
            metaPill: "Showtime • Live"
            heroTint: "0x2563EB6C"
            iconUri: "pkg:/images/icon-229863.png"
        }
        "22297": {
            kicker: "MUSIC"
            subtitle: "Music, playlists and podcasts in your room"
            cta: "Open"
            metaPill: "Music & Podcasts"
            heroTint: "0x1ED7605C"
            iconUri: "pkg:/images/icon-22297.png"
        }
        "151908": {
            kicker: "FREE STREAMING"
            subtitle: "Roku Originals, live news and free movies"
            cta: "Open"
            metaPill: "Free TV"
            heroTint: "0x7C3AED6C"
            iconUri: "pkg:/images/icon-151908.png"
        }
        "609268": {
            kicker: "SOUND"
            subtitle: "TCL audio settings and sound modes"
            cta: "Open"
            metaPill: "Sound Modes"
            heroTint: "0x38BDF860"
            iconUri: "pkg:/images/icon-609268.png"
        }
        "773622": {
            kicker: "AMBIENT"
            subtitle: "High-resolution art and photography displays"
            cta: "Open"
            metaPill: "Ambient Art"
            heroTint: "0xF9731662"
            iconUri: "pkg:/images/icon-773622.png"
        }
    }
end function

function GetTcl535DefaultInputs() as Object
    return [
        {
            id: "tvinput.hdmi1"
            title: "HDMI 1"
            kicker: "4K HDMI INPUT"
            subtitle: "Ultra HD 60Hz input with Auto Low Latency"
            cta: "Switch"
            metaPill: "HDMI 2.0b • ALLM"
            heroTint: "0x38BDF860"
            iconUri: "pkg:/images/icon-hdmi1.png"
            fallbackIcon: "pkg:/images/icon-hdmi1.png"
            actionType: "launch"
            actionValue: "tvinput.hdmi1"
            canToggle: true
        }
        {
            id: "tvinput.hdmi2"
            title: "HDMI 2"
            kicker: "4K HDMI INPUT"
            subtitle: "Ultra HD 60Hz input with Auto Low Latency"
            cta: "Switch"
            metaPill: "HDMI 2.0b • ALLM"
            heroTint: "0x60A5FA60"
            iconUri: "pkg:/images/icon-hdmi2.png"
            fallbackIcon: "pkg:/images/icon-hdmi2.png"
            actionType: "launch"
            actionValue: "tvinput.hdmi2"
            canToggle: true
        }
        {
            id: "tvinput.hdmi4"
            title: "HDMI 4 • eARC"
            kicker: "AUDIO • eARC"
            subtitle: "Dolby Atmos enhanced Audio Return Channel"
            cta: "Switch"
            metaPill: "Dolby Atmos eARC"
            heroTint: "0x2DD4BF64"
            iconUri: "pkg:/images/icon-earc.png"
            fallbackIcon: "pkg:/images/icon-earc.png"
            actionType: "launch"
            actionValue: "tvinput.hdmi4"
            canToggle: true
        }
        {
            id: "tvinput.dtv"
            title: "Live TV"
            kicker: "BROADCAST"
            subtitle: "Over-the-air ATSC antenna tuner"
            cta: "Switch"
            metaPill: "ATSC Antenna"
            heroTint: "0xF59E0B60"
            iconUri: "pkg:/images/icon-tv.png"
            fallbackIcon: "pkg:/images/icon-tv.png"
            actionType: "launch"
            actionValue: "tvinput.dtv"
            canToggle: true
        }
    ]
end function

function GetFallbackRokuApps() as Object
    known = GetKnownMediaMeta()
    list = [
        { id: "12", title: "Netflix" }
        { id: "837", title: "YouTube" }
        { id: "13", title: "Prime Video" }
        { id: "551012", title: "Apple TV" }
        { id: "278425", title: "Crave" }
        { id: "229863", title: "Paramount Plus" }
        { id: "22297", title: "Spotify Music" }
        { id: "151908", title: "The Roku Channel" }
        { id: "609268", title: "TCL Audio" }
        { id: "773622", title: "Backdrops" }
    ]
    out = []
    for each entry in list
        meta = known[entry.id]
        out.push({
            id: entry.id
            title: entry.title
            kicker: meta.kicker
            subtitle: meta.subtitle
            cta: meta.cta
            metaPill: meta.metaPill
            heroTint: meta.heroTint
            iconUri: meta.iconUri
            fallbackIcon: meta.iconUri
            actionType: "launch"
            actionValue: entry.id
            canToggle: true
        })
    end for
    return out
end function

function GetSettingsTileItem() as Object
    return {
        id: "sys.settings"
        title: "Settings"
        kicker: "SYSTEM"
        subtitle: "Apps, inputs, remote and network settings"
        cta: "Settings"
        metaPill: "System"
        heroTint: "0x94A3B866"
        iconUri: "pkg:/images/icon-settings.png"
        fallbackIcon: "pkg:/images/icon-settings.png"
        actionType: "open_cc"
        actionValue: "root"
        canToggle: false
    }
end function

function GetQuickControls() as Object
    return [
        { title: "Volume Up", value: "+", actionType: "keypress", actionValue: "VolumeUp" }
        { title: "Volume Down", value: "-", actionType: "keypress", actionValue: "VolumeDown" }
        { title: "Mute", value: "Toggle", actionType: "keypress", actionValue: "VolumeMute" }
        { title: "Roku Home", value: "Exit", actionType: "keypress", actionValue: "Home" }
        { title: "Power Off", value: "Standby", actionType: "keypress", actionValue: "PowerOff" }
    ]
end function

function GetDefaultEnabledIds() as Object
    return [
        "tvinput.hdmi1"
        "837"
        "12"
    ]
end function

function MergeDiscoveredApps(xmlApps as Object, ecpIconPrefix as String) as Object
    known = GetKnownMediaMeta()
    defaults = GetTcl535DefaultInputs()
    inputs = []
    inputMap = {}
    for each defItem in defaults
        copyItem = {
            id: defItem.id
            title: defItem.title
            kicker: defItem.kicker
            subtitle: defItem.subtitle
            cta: defItem.cta
            metaPill: defItem.metaPill
            heroTint: defItem.heroTint
            iconUri: defItem.iconUri
            fallbackIcon: defItem.fallbackIcon
            actionType: defItem.actionType
            actionValue: defItem.actionValue
            canToggle: defItem.canToggle
        }
        inputs.push(copyItem)
        inputMap[copyItem.id] = copyItem
    end for

    apps = []
    if xmlApps <> invalid
        for each entry in xmlApps
            appId = entry.id
            if appId = invalid or appId = "" or LCase(appId) = "dev"
                ' Skip sideloaded launcher itself
            else if Left(LCase(appId), 8) = "tvinput."
                displayName = entry.name
                if inputMap.DoesExist(appId)
                    target = inputMap[appId]
                    if displayName <> invalid and displayName.Trim() <> ""
                        target.title = displayName.Trim()
                    end if
                else
                    iconUri = "pkg:/images/icon-hdmi3.png"
                    if LCase(appId) <> "tvinput.hdmi3" and ecpIconPrefix <> ""
                        iconUri = ecpIconPrefix + appId
                    end if
                    label = displayName
                    if label = invalid or label.Trim() = ""
                        label = appId
                    end if
                    newInput = {
                        id: appId
                        title: label
                        kicker: "TV INPUT"
                        subtitle: "Hardware input • " + appId
                        cta: "Switch"
                        metaPill: "Hardware Input"
                        heroTint: "0x38BDF860"
                        iconUri: iconUri
                        fallbackIcon: "pkg:/images/icon-hdmi3.png"
                        actionType: "launch"
                        actionValue: appId
                        canToggle: true
                    }
                    inputs.push(newInput)
                    inputMap[appId] = newInput
                end if
            else
                appName = entry.name
                if appName = invalid or appName.Trim() = ""
                    appName = "Channel " + appId
                end if
                if known.DoesExist(appId)
                    meta = known[appId]
                    apps.push({
                        id: appId
                        title: appName.Trim()
                        kicker: meta.kicker
                        subtitle: meta.subtitle
                        cta: meta.cta
                        metaPill: meta.metaPill
                        heroTint: meta.heroTint
                        iconUri: meta.iconUri
                        fallbackIcon: meta.iconUri
                        actionType: "launch"
                        actionValue: appId
                        canToggle: true
                    })
                else
                    iconUri = "pkg:/images/icon-app.png"
                    if ecpIconPrefix <> ""
                        iconUri = ecpIconPrefix + appId
                    end if
                    apps.push({
                        id: appId
                        title: appName.Trim()
                        kicker: "CHANNEL"
                        subtitle: "Installed Roku channel"
                        cta: "Open"
                        metaPill: "Installed App"
                        heroTint: "0x818CF862"
                        iconUri: iconUri
                        fallbackIcon: "pkg:/images/icon-app.png"
                        actionType: "launch"
                        actionValue: appId
                        canToggle: true
                    })
                end if
            end if
        end for
    end if

    return {
        inputs: inputs
        apps: apps
    }
end function

function NormalizeRelayUrl(raw as String) as String
    if raw = invalid
        return ""
    end if
    s = raw.Trim()
    if s = ""
        return ""
    end if
    while Right(s, 1) = "/"
        s = Left(s, Len(s) - 1)
    end while
    if LCase(Left(s, 7)) <> "http://" and LCase(Left(s, 8)) <> "https://"
        s = "http://" + s
    end if
    schemeEnd = Instr(1, s, "://") + 3
    hostPart = Mid(s, schemeEnd)
    slashPos = Instr(1, hostPart, "/")
    if slashPos > 0
        hostPart = Left(hostPart, slashPos - 1)
        s = Left(s, schemeEnd - 1) + hostPart
    end if
    if Instr(1, hostPart, ":") = 0
        s = s + ":8760"
    end if
    return s
end function

function BuildHomeTileNode(item as Object) as Object
    node = CreateObject("roSGNode", "ContentNode")
    node.id = item.id
    node.title = item.title
    pill = "HD / 4K"
    if item.metaPill <> invalid and item.metaPill <> ""
        pill = item.metaPill
    end if
    node.addFields({
        kicker: item.kicker
        subtitle: item.subtitle
        cta: item.cta
        metaPill: pill
        heroTint: item.heroTint
        iconUri: item.iconUri
        fallbackIcon: item.fallbackIcon
        actionType: item.actionType
        actionValue: item.actionValue
        itemId: item.id
        canToggle: item.canToggle
    })
    return node
end function

function BuildCCRowNode(rowId as String, title as String, valueText as String, actionType as String, actionValue as String, isOn as Boolean) as Object
    node = CreateObject("roSGNode", "ContentNode")
    node.id = rowId
    node.title = title
    node.addFields({
        valueText: valueText
        actionType: actionType
        actionValue: actionValue
        isOn: isOn
    })
    return node
end function
