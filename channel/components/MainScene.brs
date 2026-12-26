sub init()
    m.ambientGlow = m.top.findNode("ambientGlow")
    m.clockLabel = m.top.findNode("clockLabel")
    m.heroKicker = m.top.findNode("heroKicker")
    m.heroTitle = m.top.findNode("heroTitle")
    m.heroSubtitle = m.top.findNode("heroSubtitle")
    m.ctaPillLabel = m.top.findNode("ctaPillLabel")
    m.homeGrid = m.top.findNode("homeGrid")
    m.toastGroup = m.top.findNode("toastGroup")
    m.toastLabel = m.top.findNode("toastLabel")
    m.ccScrim = m.top.findNode("ccScrim")
    m.ccDrawer = m.top.findNode("ccDrawer")
    m.ccTitle = m.top.findNode("ccTitle")
    m.ccList = m.top.findNode("ccList")
    m.clockTimer = m.top.findNode("clockTimer")
    m.toastTimer = m.top.findNode("toastTimer")

    m.deviceInfo = {
        model: "A118X"
        vendorModel: "TCL 5-Series S535"
        osVersion: "Roku OS 15.3"
        displayWidth: 1920
        displayHeight: 1080
        localIp: "127.0.0.1"
    }
    if m.global <> invalid and m.global.deviceInfo <> invalid
        m.deviceInfo = m.global.deviceInfo
    end if

    m.inputs = GetTcl535DefaultInputs()
    m.apps = GetFallbackRokuApps()
    m.controls = GetQuickControls()
    m.enabledIds = GetDefaultEnabledIds()
    m.mode = "direct"
    m.relayUrl = ""
    m.connState = "warn"
    m.statusMessage = "Connecting..."
    m.relayDialog = invalid
    m.ccOpen = false
    m.ccView = "root"
    m.lastHomeFingerprint = ""

    m.homeGrid.observeField("itemFocused", "onHomeItemFocused")
    m.homeGrid.observeField("itemSelected", "onHomeItemSelected")
    m.ccList.observeField("itemSelected", "onCCItemSelected")
    m.clockTimer.observeField("fire", "updateClock")
    m.toastTimer.observeField("fire", "onToastTimer")

    updateClock()
    rebuildHomeGrid(true)
    m.homeGrid.setFocus(true)
    m.clockTimer.control = "start"

    loadRegistry()
end sub

sub setConnectionStatus(state as String, text as String)
    m.connState = state
    m.statusMessage = text
    if m.ccOpen and m.ccView = "settings"
        updateConnectionRow()
    end if
end sub

function getConnectionValueLabel() as String
    if m.connState = "ok"
        return "Connected"
    else if m.connState = "error"
        return "Offline"
    end if
    return "Check"
end function

sub updateConnectionRow()
    content = m.ccList.content
    if content = invalid
        return
    end if
    for i = 0 to content.getChildCount() - 1
        item = content.getChild(i)
        if item <> invalid and item.id = "s.ping"
            item.valueText = getConnectionValueLabel()
            item.isOn = (m.connState = "ok")
            exit for
        end if
    end for
end sub

sub updateClock()
    dt = CreateObject("roDateTime")
    dt.ToLocalTime()
    hour = dt.GetHours()
    minute = dt.GetMinutes()
    suffix = "AM"
    if hour >= 12
        suffix = "PM"
    end if
    hour12 = hour mod 12
    if hour12 = 0
        hour12 = 12
    end if
    minStr = minute.toStr()
    if minute < 10
        minStr = "0" + minStr
    end if
    m.clockLabel.text = hour12.toStr() + ":" + minStr + " " + suffix
end sub

sub showToast(message as String)
    m.toastLabel.text = message
    m.toastGroup.visible = true
    m.toastTimer.control = "stop"
    m.toastTimer.control = "start"
end sub

sub onToastTimer()
    m.toastGroup.visible = false
end sub

function isItemEnabled(itemId as String) as Boolean
    for each eid in m.enabledIds
        if eid = itemId
            return true
        end if
    end for
    return false
end function

function findItemById(itemId as String) as Object
    for each inp in m.inputs
        if inp.id = itemId
            return inp
        end if
    end for
    for each app in m.apps
        if app.id = itemId
            return app
        end if
    end for
    return invalid
end function

function computeHomeFingerprint() as String
    parts = []
    for each eid in m.enabledIds
        found = findItemById(eid)
        if found <> invalid
            parts.push(found.id + "|" + found.title + "|" + found.iconUri)
        end if
    end for
    return parts.Join(";;")
end function

sub rebuildHomeGrid(forceRebuild as Boolean)
    fp = computeHomeFingerprint()
    if not forceRebuild and fp = m.lastHomeFingerprint
        return
    end if
    m.lastHomeFingerprint = fp

    root = CreateObject("roSGNode", "ContentNode")
    for each eid in m.enabledIds
        found = findItemById(eid)
        if found <> invalid
            root.appendChild(BuildHomeTileNode(found))
        end if
    end for
    root.appendChild(BuildHomeTileNode(GetSettingsTileItem()))

    prevFocus = m.homeGrid.itemFocused
    m.homeGrid.content = root

    count = root.getChildCount()
    if prevFocus < 0 or prevFocus >= count
        prevFocus = 0
    end if
    m.homeGrid.jumpToItem = prevFocus
    updateTopShelf(prevFocus)
end sub

sub updateTopShelf(idx as Integer)
    content = m.homeGrid.content
    if content = invalid or idx < 0 or idx >= content.getChildCount()
        return
    end if
    node = content.getChild(idx)
    if node = invalid
        return
    end if

    m.heroKicker.text = node.kicker
    m.heroTitle.text = node.title
    m.heroSubtitle.text = node.subtitle
    m.ctaPillLabel.text = node.cta
    if node.heroTint <> invalid and node.heroTint <> ""
        m.ambientGlow.blendColor = node.heroTint
    end if
end sub

sub onHomeItemFocused()
    updateTopShelf(m.homeGrid.itemFocused)
end sub

sub onHomeItemSelected()
    idx = m.homeGrid.itemSelected
    content = m.homeGrid.content
    if content = invalid or idx < 0 or idx >= content.getChildCount()
        return
    end if
    node = content.getChild(idx)
    if node = invalid
        return
    end if

    if node.actionType = "open_cc"
        openControlCenter("root")
    else if node.actionType = "launch"
        showToast("Opening " + node.title + "...")
        runEcpAction("launch", node.actionValue)
    end if
end sub

' ==============================================================================
' Slide-Over Apple TV Settings Drawer
' ==============================================================================
sub openControlCenter(viewName as String)
    m.ccOpen = true
    m.ccScrim.visible = true
    m.ccDrawer.visible = true
    renderControlCenter(viewName)
    m.ccList.setFocus(true)
end sub

sub closeControlCenter()
    m.ccOpen = false
    m.ccScrim.visible = false
    m.ccDrawer.visible = false
    m.homeGrid.setFocus(true)
end sub

sub renderControlCenter(viewName as String)
    m.ccView = viewName
    root = CreateObject("roSGNode", "ContentNode")

    if viewName = "root"
        m.ccTitle.text = "Settings"
        root.appendChild(BuildCCRowNode("cc.manage", "Home Screen Apps", m.enabledIds.count().toStr() + "  ›", "nav", "manage", true))
        root.appendChild(BuildCCRowNode("cc.inputs", "Inputs", m.inputs.count().toStr() + "  ›", "nav", "inputs", false))
        root.appendChild(BuildCCRowNode("cc.remote", "Remote", "›", "nav", "remote", false))
        root.appendChild(BuildCCRowNode("cc.settings", "Network & Sync", "›", "nav", "settings", false))
    else if viewName = "manage"
        m.ccTitle.text = "Home Apps"
        for each inp in m.inputs
            shown = isItemEnabled(inp.id)
            lbl = "OFF"
            if shown
                lbl = "ON"
            end if
            root.appendChild(BuildCCRowNode("m." + inp.id, inp.title, lbl, "toggle_show", inp.id, shown))
        end for
        for each app in m.apps
            shown = isItemEnabled(app.id)
            lbl = "OFF"
            if shown
                lbl = "ON"
            end if
            root.appendChild(BuildCCRowNode("m." + app.id, app.title, lbl, "toggle_show", app.id, shown))
        end for
        root.appendChild(BuildCCRowNode("m.reset", "Reset Minimal", "Apply", "setting", "reset_minimal", false))
        root.appendChild(BuildCCRowNode("m.hideall", "Hide All", "Clear", "setting", "hide_all", false))
    else if viewName = "inputs"
        m.ccTitle.text = "Inputs"
        for each inp in m.inputs
            root.appendChild(BuildCCRowNode("i." + inp.id, inp.title, "Switch", "launch", inp.id, false))
        end for
    else if viewName = "remote"
        m.ccTitle.text = "Remote"
        for each ctrl in m.controls
            root.appendChild(BuildCCRowNode("r." + ctrl.actionValue, ctrl.title, ctrl.value, "keypress", ctrl.actionValue, false))
        end for
    else if viewName = "settings"
        m.ccTitle.text = "Network"
        modeLabel = "Direct"
        if m.mode = "relay"
            modeLabel = "Relay"
        end if
        relayLabel = "Not set"
        if m.relayUrl <> ""
            relayLabel = "Configured"
        end if
        root.appendChild(BuildCCRowNode("s.refresh", "Refresh Apps", "Sync", "setting", "refresh", false))
        root.appendChild(BuildCCRowNode("s.mode", "Mode", modeLabel, "setting", "toggle_mode", (m.mode = "relay")))
        root.appendChild(BuildCCRowNode("s.relay", "Relay Address", relayLabel, "setting", "edit_relay", false))
        root.appendChild(BuildCCRowNode("s.ping", "Test Connection", getConnectionValueLabel(), "setting", "ping", (m.connState = "ok")))
        root.appendChild(BuildCCRowNode("s.guard", "Software Updates", "Info", "setting", "update_guard", false))
        root.appendChild(BuildCCRowNode("s.info", "About TV", m.deviceInfo.model, "setting", "device_info", false))
    end if

    m.ccList.content = root
    m.ccList.jumpToItem = 0
end sub

sub onCCItemSelected()
    idx = m.ccList.itemSelected
    content = m.ccList.content
    if content = invalid or idx < 0 or idx >= content.getChildCount()
        return
    end if
    node = content.getChild(idx)
    if node = invalid
        return
    end if

    aType = node.actionType
    aVal = node.actionValue

    if aType = "nav"
        renderControlCenter(aVal)
    else if aType = "toggle_show"
        toggleEnabledItem(node)
    else if aType = "launch"
        closeControlCenter()
        showToast("Switching to " + node.title + "...")
        runEcpAction("launch", aVal)
    else if aType = "keypress"
        runEcpAction("keypress", aVal)
    else if aType = "setting"
        handleSettingAction(aVal)
    end if
end sub

sub toggleEnabledItem(rowNode as Object)
    targetId = rowNode.actionValue
    title = rowNode.title
    newIds = []
    wasOn = false
    for each eid in m.enabledIds
        if eid = targetId
            wasOn = true
        else
            newIds.push(eid)
        end if
    end for

    nowOn = not wasOn
    if nowOn
        newIds.push(targetId)
        rowNode.isOn = true
        rowNode.valueText = "ON"
        showToast("Added " + title + " to Home")
    else
        rowNode.isOn = false
        rowNode.valueText = "OFF"
        showToast("Hidden " + title)
    end if

    m.enabledIds = newIds
    saveRegistry()
    rebuildHomeGrid(true)
end sub

sub handleSettingAction(settingKey as String)
    if settingKey = "refresh"
        refreshChannels()
    else if settingKey = "ping"
        showToast("Testing ECP connection...")
        runEcpAction("ping", "")
    else if settingKey = "toggle_mode"
        if m.mode = "direct"
            if m.relayUrl = ""
                showToast("Set a Companion Relay address first")
                openRelayDialog()
                return
            end if
            m.mode = "relay"
            showToast("Switched to Relay mode")
        else
            m.mode = "direct"
            showToast("Switched to Direct ECP mode")
        end if
        saveRegistry()
        renderControlCenter("settings")
        refreshChannels()
    else if settingKey = "edit_relay"
        openRelayDialog()
    else if settingKey = "reset_minimal"
        m.enabledIds = GetDefaultEnabledIds()
        saveRegistry()
        rebuildHomeGrid(true)
        if m.ccOpen and m.ccView = "manage"
            renderControlCenter("manage")
        end if
        showToast("Home reset to HDMI 1, YouTube & Netflix")
    else if settingKey = "hide_all"
        m.enabledIds = []
        saveRegistry()
        rebuildHomeGrid(true)
        if m.ccOpen and m.ccView = "manage"
            renderControlCenter("manage")
        end if
        showToast("Hid all apps — pick what to show in Home Screen Apps")
    else if settingKey = "update_guard"
        showToast("Block *.sw.roku.com + redirect DNS :53 on router (no Roku toggle exists)")
    else if settingKey = "device_info"
        showToast(m.deviceInfo.vendorModel + " • " + m.deviceInfo.osVersion + " • " + m.deviceInfo.localIp)
    end if
end sub

' ==============================================================================
' ECP & Registry Tasks
' ==============================================================================
function getActiveBaseUrl() as String
    if m.mode = "relay" and m.relayUrl <> ""
        return m.relayUrl
    end if
    return "http://" + m.deviceInfo.localIp + ":8060"
end function

function getFallbackBaseUrl() as String
    if m.mode = "relay"
        return ""
    end if
    if m.deviceInfo.localIp <> "127.0.0.1"
        return "http://127.0.0.1:8060"
    end if
    return ""
end function

sub loadRegistry()
    m.registryTask = CreateObject("roSGNode", "RegistryTask")
    m.registryTask.action = "load"
    m.registryTask.observeField("result", "onRegistryLoaded")
    m.registryTask.control = "RUN"
end sub

sub onRegistryLoaded()
    res = m.registryTask.result
    if res <> invalid and res.ok
        if res.enabledIds <> invalid
            m.enabledIds = res.enabledIds
        end if
        if res.relayUrl <> invalid
            m.relayUrl = res.relayUrl
        end if
        if res.mode = "relay" and m.relayUrl <> ""
            m.mode = "relay"
        else
            m.mode = "direct"
        end if
    end if

    launchArgs = m.deviceInfo.launchArgs
    if launchArgs <> invalid and type(launchArgs) = "roAssociativeArray"
        argRelay = ""
        if launchArgs.relayHost <> invalid and type(launchArgs.relayHost) = "roString"
            argRelay = launchArgs.relayHost
        else if launchArgs.relayHost <> invalid
            argRelay = launchArgs.relayHost.toStr()
        else if launchArgs.relayUrl <> invalid and type(launchArgs.relayUrl) = "roString"
            argRelay = launchArgs.relayUrl
        else if launchArgs.relayUrl <> invalid
            argRelay = launchArgs.relayUrl.toStr()
        end if
        normalized = NormalizeRelayUrl(argRelay)
        if normalized <> ""
            m.relayUrl = normalized
            m.mode = "relay"
            saveRegistry()
        end if
    end if

    rebuildHomeGrid(false)
    refreshChannels()
end sub

sub saveRegistry()
    m.saveTask = CreateObject("roSGNode", "RegistryTask")
    m.saveTask.action = "save"
    m.saveTask.payload = {
        enabledIds: m.enabledIds
        mode: m.mode
        relayUrl: m.relayUrl
    }
    m.saveTask.control = "RUN"
end sub

sub refreshChannels()
    setConnectionStatus("warn", "Syncing...")
    m.syncTask = CreateObject("roSGNode", "EcpTask")
    m.syncTask.action = "apps"
    m.syncTask.baseUrl = getActiveBaseUrl()
    m.syncTask.fallbackBaseUrl = getFallbackBaseUrl()
    m.syncTask.useRelay = (m.mode = "relay")
    m.syncTask.observeField("result", "onSyncResult")
    m.syncTask.control = "RUN"
end sub

sub onSyncResult()
    res = m.syncTask.result
    if res = invalid
        return
    end if

    print "[SideLauncher] ECP sync code="; res.code; " msg="; res.message

    if res.ok and res.apps <> invalid
        merged = MergeDiscoveredApps(res.apps, res.iconPrefix)
        m.inputs = merged.inputs
        if merged.apps.count() > 0
            m.apps = merged.apps
        end if
        label = "Connected • " + m.apps.count().toStr() + " apps"
        if m.mode = "relay"
            label = "Relay OK • " + m.apps.count().toStr() + " apps"
        end if
        setConnectionStatus("ok", label)
        rebuildHomeGrid(false)
        if m.ccOpen and m.ccView = "root"
            renderControlCenter("root")
        end if
    else
        setConnectionStatus("error", res.message)
        showToast(res.message)
    end if
end sub

sub runEcpAction(action as String, targetId as String)
    m.actionTask = CreateObject("roSGNode", "EcpTask")
    m.actionTask.action = action
    m.actionTask.targetId = targetId
    m.actionTask.baseUrl = getActiveBaseUrl()
    m.actionTask.fallbackBaseUrl = getFallbackBaseUrl()
    m.actionTask.useRelay = (m.mode = "relay")
    m.actionTask.observeField("result", "onActionResult")
    m.actionTask.control = "RUN"
end sub

sub onActionResult()
    res = m.actionTask.result
    if res = invalid
        return
    end if

    if res.ok
        if res.action = "ping"
            setConnectionStatus("ok", res.message)
            showToast(res.message)
        else if res.action = "keypress"
            showToast("Sent " + res.targetId)
        end if
    else
        setConnectionStatus("error", res.message)
        showToast(res.message)
    end if
end sub

sub openRelayDialog()
    dialog = CreateObject("roSGNode", "StandardKeyboardDialog")
    dialog.title = "Companion Relay Host (e.g. 192.168.1.50:8760)"
    dialog.buttons = ["Save", "Cancel"]
    if m.relayUrl <> ""
        dialog.text = m.relayUrl
    else
        dialog.text = "http://192.168.1.100:8760"
    end if
    dialog.observeField("buttonSelected", "onRelayDialogButton")
    dialog.observeField("wasClosed", "onRelayDialogClosed")
    m.relayDialog = dialog
    m.top.dialog = dialog
end sub

sub onRelayDialogButton()
    if m.relayDialog = invalid
        return
    end if
    btnIdx = m.relayDialog.buttonSelected
    if btnIdx = 0
        normalized = NormalizeRelayUrl(m.relayDialog.text)
        if normalized = ""
            m.relayUrl = ""
            m.mode = "direct"
            showToast("Cleared relay address")
        else
            m.relayUrl = normalized
            m.mode = "relay"
            showToast("Relay set to " + normalized)
        end if
        saveRegistry()
        closeRelayDialog()
        if m.ccOpen
            renderControlCenter("settings")
        end if
        refreshChannels()
    else
        closeRelayDialog()
    end if
end sub

sub onRelayDialogClosed()
    if m.relayDialog = invalid
        return
    end if
    m.relayDialog = invalid
    if m.ccOpen
        m.ccList.setFocus(true)
    else
        m.homeGrid.setFocus(true)
    end if
end sub

sub closeRelayDialog()
    dialog = m.relayDialog
    m.relayDialog = invalid
    if dialog <> invalid
        dialog.close = true
    end if
    m.top.dialog = invalid
    if m.ccOpen
        m.ccList.setFocus(true)
    else
        m.homeGrid.setFocus(true)
    end if
end sub

function onKeyEvent(key as String, press as Boolean) as Boolean
    if not press
        return false
    end if

    if m.relayDialog <> invalid
        return false
    end if

    if m.ccOpen
        if key = "options"
            closeControlCenter()
            return true
        else if key = "left" and m.ccView = "root"
            closeControlCenter()
            return true
        else if key = "back"
            if m.ccView <> "root"
                renderControlCenter("root")
                return true
            else
                closeControlCenter()
                return true
            end if
        end if
        return false
    end if

    if key = "options"
        openControlCenter("root")
        return true
    else if key = "play" or key = "replay"
        showToast("Syncing channels...")
        refreshChannels()
        return true
    end if

    return false
end function
