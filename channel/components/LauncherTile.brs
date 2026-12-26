sub init()
    m.tileGroup = m.top.findNode("tileGroup")
    m.focusShadow = m.top.findNode("focusShadow")
    m.tileIcon = m.top.findNode("tileIcon")
    m.focusRing = m.top.findNode("focusRing")
    m.tileTitle = m.top.findNode("tileTitle")
    m.lastUri = ""
end sub

sub onContentChanged()
    content = m.top.itemContent
    if content = invalid
        return
    end if

    m.tileTitle.text = content.title

    fallback = "pkg:/images/icon-app.png"
    if content.fallbackIcon <> invalid and content.fallbackIcon <> ""
        fallback = content.fallbackIcon
    end if

    targetUri = fallback
    if content.iconUri <> invalid and content.iconUri <> ""
        targetUri = content.iconUri
    end if

    if targetUri <> m.lastUri
        m.tileIcon.failedBitmapUri = fallback
        m.tileIcon.uri = targetUri
        m.lastUri = targetUri
    end if

    onFocusChanged()
end sub

sub onFocusChanged()
    focused = m.top.itemHasFocus
    if focused
        m.tileGroup.scale = [1.06, 1.06]
    else
        m.tileGroup.scale = [1.0, 1.0]
    end if
    m.focusShadow.visible = focused
    m.focusRing.visible = focused
    m.tileTitle.visible = focused
end sub
