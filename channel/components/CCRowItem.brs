sub init()
    m.rowBg = m.top.findNode("rowBg")
    m.focusBg = m.top.findNode("focusBg")
    m.rowTitle = m.top.findNode("rowTitle")
    m.rowValue = m.top.findNode("rowValue")
    m.observedNode = invalid
end sub

sub onContentChanged()
    content = m.top.itemContent
    if content = invalid
        return
    end if

    if m.observedNode <> invalid
        m.observedNode.unobserveField("valueText")
        m.observedNode.unobserveField("isOn")
    end if
    m.observedNode = content
    m.observedNode.observeField("valueText", "onValueChanged")
    m.observedNode.observeField("isOn", "onValueChanged")

    m.rowTitle.text = content.title
    onValueChanged()
    onFocusChanged()
end sub

sub onValueChanged()
    content = m.top.itemContent
    if content = invalid
        return
    end if
    if content.valueText <> invalid
        m.rowValue.text = content.valueText
    else
        m.rowValue.text = ""
    end if
    updateColors()
end sub

sub onFocusChanged()
    updateColors()
end sub

sub updateColors()
    content = m.top.itemContent
    focused = m.top.itemHasFocus
    m.rowBg.visible = not focused
    m.focusBg.visible = focused

    if focused
        m.rowTitle.color = "0x0B0C10FF"
        m.rowValue.color = "0x334155FF"
    else
        m.rowTitle.color = "0xF8FAFCFF"
        if content <> invalid and content.isOn <> invalid and content.isOn = true
            m.rowValue.color = "0x30D158FF"
        else
            m.rowValue.color = "0x94A3B8FF"
        end if
    end if
end sub
