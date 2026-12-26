sub Main(args as Dynamic)
    screen = CreateObject("roSGScreen")
    m.port = CreateObject("roMessagePort")
    screen.setMessagePort(m.port)

    globalNode = screen.getGlobalNode()
    info = CollectDeviceInfo(args)
    globalNode.addFields({ deviceInfo: info })

    scene = screen.CreateScene("MainScene")
    screen.Show()
    scene.signalBeacon("AppLaunchComplete")

    while true
        msg = wait(0, m.port)
        msgType = type(msg)
        if msgType = "roSGScreenEvent"
            if msg.isScreenClosed()
                return
            end if
        end if
    end while
end sub

function CollectDeviceInfo(launchArgs as Dynamic) as Object
    di = CreateObject("roDeviceInfo")
    model = di.GetModel()
    modelDetails = di.GetModelDetails()
    osObj = di.GetOSVersion()
    disp = di.GetDisplaySize()
    ipAddrs = di.GetIPAddrs()

    localIp = "127.0.0.1"
    if type(ipAddrs) = "roAssociativeArray"
        for each iface in ipAddrs
            candidate = ipAddrs[iface]
            if candidate <> invalid and candidate <> "" and candidate <> "127.0.0.1"
                localIp = candidate
                exit for
            end if
        end for
    end if

    osString = "Roku OS"
    if osObj <> invalid
        major = ""
        minor = ""
        rev = ""
        if osObj.major <> invalid
            major = osObj.major.toStr()
        end if
        if osObj.minor <> invalid
            minor = osObj.minor.toStr()
        end if
        if osObj.revision <> invalid
            rev = osObj.revision.toStr()
        end if
        if major <> ""
            osString = "Roku OS " + major + "." + minor
            if rev <> ""
                osString = osString + "." + rev
            end if
        end if
    end if

    width = 1920
    height = 1080
    if disp <> invalid
        if disp.w <> invalid
            width = disp.w
        end if
        if disp.h <> invalid
            height = disp.h
        end if
    end if

    vendorModel = model
    if modelDetails <> invalid and modelDetails.VendorName <> invalid and modelDetails.ModelNumber <> invalid
        vendorModel = modelDetails.VendorName + " " + modelDetails.ModelNumber
    end if

    return {
        model: model
        vendorModel: vendorModel
        osVersion: osString
        displayWidth: width
        displayHeight: height
        localIp: localIp
        launchArgs: launchArgs
    }
end function
