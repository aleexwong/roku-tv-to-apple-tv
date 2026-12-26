sub init()
    m.top.functionName = "executeTask"
end sub

sub executeTask()
    action = m.top.action
    targetId = m.top.targetId
    baseUrl = m.top.baseUrl
    fallbackBaseUrl = m.top.fallbackBaseUrl
    useRelay = m.top.useRelay

    if baseUrl = ""
        m.top.result = {
            ok: false
            action: action
            targetId: targetId
            code: 0
            message: "No ECP base URL configured"
            usedUrl: ""
        }
        return
    end if

    path = BuildEndpointPath(action, targetId, useRelay)
    if path = ""
        m.top.result = {
            ok: false
            action: action
            targetId: targetId
            code: 0
            message: "Unsupported ECP action: " + action
            usedUrl: baseUrl
        }
        return
    end if

    method = "GET"
    if action = "launch" or action = "keypress"
        method = "POST"
    end if

    usedBase = baseUrl
    resp = PerformHttpRequest(method, usedBase + path)

    ' In Direct mode, fall back once to loopback (or secondary base) on transport failure
    if not useRelay and resp.code <= 0 and fallbackBaseUrl <> "" and fallbackBaseUrl <> baseUrl
        usedBase = fallbackBaseUrl
        resp = PerformHttpRequest(method, usedBase + path)
    end if

    ok = (resp.code >= 200 and resp.code < 300)
    out = {
        ok: ok
        action: action
        targetId: targetId
        code: resp.code
        usedUrl: usedBase
        iconPrefix: BuildIconPrefix(usedBase, useRelay)
        message: DescribeHttpOutcome(resp.code, action, useRelay, usedBase)
    }

    if ok and action = "apps"
        parsed = ParseAppsXml(resp.body)
        out.apps = parsed
        out.message = "Loaded " + parsed.count().toStr() + " channels & inputs"
    else if ok and action = "ping"
        out.body = resp.body
        if useRelay
            out.message = "Relay OK (" + usedBase + ")"
        else
            out.message = "Direct ECP OK (" + usedBase + ")"
        end if
    end if

    m.top.result = out
end sub

function BuildEndpointPath(action as String, targetId as String, useRelay as Boolean) as String
    if useRelay
        if action = "apps"
            return "/ecp/apps"
        else if action = "launch"
            return "/ecp/launch/" + targetId
        else if action = "keypress"
            return "/ecp/keypress/" + targetId
        else if action = "ping"
            return "/api/health"
        end if
    else
        if action = "apps"
            return "/query/apps"
        else if action = "launch"
            return "/launch/" + targetId
        else if action = "keypress"
            return "/keypress/" + targetId
        else if action = "ping"
            return "/query/device-info"
        end if
    end if
    return ""
end function

function BuildIconPrefix(baseUrl as String, useRelay as Boolean) as String
    if useRelay
        return baseUrl + "/ecp/icon/"
    end if
    return baseUrl + "/query/icon/"
end function

function PerformHttpRequest(method as String, url as String) as Object
    port = CreateObject("roMessagePort")
    req = CreateObject("roUrlTransfer")
    req.SetMessagePort(port)
    req.SetUrl(url)
    req.AddHeader("Accept", "*/*")

    started = false
    if method = "POST"
        started = req.AsyncPostFromString("")
    else
        started = req.AsyncGetToString()
    end if

    if not started
        return { code: 0, body: "" }
    end if

    msg = wait(1500, port)
    if msg = invalid
        req.AsyncCancel()
        return { code: -1, body: "" }
    end if

    if type(msg) = "roUrlEvent"
        return {
            code: msg.GetResponseCode()
            body: msg.GetString()
        }
    end if

    return { code: 0, body: "" }
end function

function ParseAppsXml(xmlString as String) as Object
    items = []
    if xmlString = invalid or xmlString = ""
        return items
    end if

    xml = CreateObject("roXMLElement")
    if not xml.Parse(xmlString)
        return items
    end if

    children = xml.GetChildElements()
    if children = invalid
        return items
    end if

    for each child in children
        attrs = child.GetAttributes()
        appId = ""
        appType = ""
        version = ""
        if attrs <> invalid
            if attrs.id <> invalid
                appId = attrs.id
            end if
            if attrs.type <> invalid
                appType = attrs.type
            end if
            if attrs.version <> invalid
                version = attrs.version
            end if
        end if
        name = child.GetText()
        if name = invalid
            name = ""
        end if
        if appId <> ""
            items.push({
                id: appId
                appType: appType
                version: version
                name: name
            })
        end if
    end for

    return items
end function

function DescribeHttpOutcome(code as Integer, action as String, useRelay as Boolean, usedUrl as String) as String
    if code >= 200 and code < 300
        if action = "launch"
            return "Launch command sent"
        else if action = "keypress"
            return "Keypress sent"
        else
            return "Connected (" + code.toStr() + ")"
        end if
    end if

    if code = 403
        if useRelay
            return "HTTP 403 from TV via relay: set Network access = Permissive and restart TV"
        end if
        return "HTTP 403 (OS 15.3): set Network access = Permissive + restart TV, or use Companion Relay"
    end if

    if code = 404
        return "HTTP 404: channel or input not installed"
    end if

    if code <= 0
        if useRelay
            return "Cannot reach relay at " + usedUrl + " (timeout/refused)"
        end if
        return "Direct ECP blocked/unreachable at " + usedUrl + " — try Permissive or Relay mode"
    end if

    return "ECP error HTTP " + code.toStr()
end function
