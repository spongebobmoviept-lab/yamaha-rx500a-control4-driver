--[[ Yamaha RX500A - Control4 receiver driver (DriverWorks)
  IP  = Yamaha YNCA over TCP 50000 (fully discrete: power/input/volume/mute/scene, push feedback, no polling)
  IR  = discrete Yamaha NEC codes (power ON/OFF discrete, inputs, volume, mute toggle)
  Only ONE YNCA socket to port 50000 at a time (receiver limit) - don't run the Yamaha app on the same unit.
]]

PROXY = 5001
NET   = 6001
PORT  = 50000
IR    = 1

-- IR code ids, defined in driver.xml <irsection>
IRCODE = {
  POWER_ON=101, POWER_OFF=102, VOL_UP=103, VOL_DOWN=104, MUTE=105,
  HDMI1=111, HDMI2=112, HDMI3=113, HDMI4=114, HDMI5=115, HDMI6=116, HDMI7=117,
  AV1=121, AV2=122,
  UP=141, DOWN=142, LEFT=143, RIGHT=144, ENTER=145, RETURN=146, MENU=147, OPTION=148, HOME=149,
  STOP=151, PAUSE=152, PLAY=153, SKIP_FWD=154, SKIP_REV=155,
}

-- YNCA input token -> IR code id (main zone IR only)
INPUT_IR = { HDMI1=IRCODE.HDMI1, HDMI2=IRCODE.HDMI2, HDMI3=IRCODE.HDMI3, HDMI4=IRCODE.HDMI4,
             HDMI5=IRCODE.HDMI5, HDMI6=IRCODE.HDMI6, HDMI7=IRCODE.HDMI7, AV1=IRCODE.AV1, AV2=IRCODE.AV2 }
-- connection id (mod 1000) -> YNCA input token
BIND_INPUT = {[1]="HDMI1",[2]="HDMI2",[3]="HDMI3",[4]="HDMI4",[5]="HDMI5",[6]="HDMI6",[7]="HDMI7",
              [11]="AV1",[12]="AV2"}
-- YNCA input token -> representative input connection id (for feedback)
INPUT_BIND = {HDMI1=1001,HDMI2=1002,HDMI3=1003,HDMI4=1004,HDMI5=1005,HDMI6=1006,HDMI7=1007,AV1=3011,AV2=3012}
-- surround-mode id (driver.xml <surround_modes>) -> YNCA SOUNDPRG value
SURROUND = {[1]="Straight",[2]="Standard",[3]="Surround Decoder",[4]="2ch Stereo",
            [5]="7ch Stereo",[6]="Sci-Fi",[7]="Drama",[8]="Sports",[9]="Action Game"}

local zones = { MAIN={out="4000",room="7000"}, ZONE2={out="4001",room="7001"} }

VOL_MIN = -80.0
local cfg   = { method="IP", wakeIR=false, volMax=0.0, debug=0 }
local online = false
local rxbuf  = ""
local state  = { MAIN={lvl=0}, ZONE2={lvl=0} }

local function dbg(s) if cfg.debug>0 then print("[RX500A] "..tostring(s)) end end

-- ---------- helpers ----------
local function zoneForOutput(o)
  local n = tonumber(o)
  if n and (n % 1000) == 1 then return "ZONE2" end  -- 4001 / 7001
  return "MAIN"
end

local function inputForBinding(id)
  local n = tonumber(id); if not n then return nil end
  return BIND_INPUT[n % 1000]
end

local function levelToDb(lvl)
  lvl = math.max(0, math.min(100, tonumber(lvl) or 0))
  local db = VOL_MIN + (lvl/100.0)*(cfg.volMax - VOL_MIN)
  return math.floor(db*2 + 0.5)/2            -- snap to 0.5 dB step
end

local function dbToLevel(db)
  db = tonumber(db); if not db then return nil end
  local span = cfg.volMax - VOL_MIN
  if span <= 0 then return nil end
  local lvl = math.floor(((db - VOL_MIN)/span)*100 + 0.5)
  return math.max(0, math.min(100, lvl))
end

local function setVar(name, value) pcall(function() C4:SetVariable(name, value) end) end

-- ---------- transport ----------
local function ynca(subunit, func, value)
  if cfg.method ~= "IP" then return end
  if not online then dbg("offline, dropped @"..subunit..":"..func.."="..tostring(value)); return end
  C4:SendToNetwork(NET, PORT, "@"..subunit..":"..func.."="..value.."\r\n")
  dbg("TX @"..subunit..":"..func.."="..tostring(value))
end

local function ir(codeId)
  if codeId then C4:SendIR(IR, codeId); dbg("IR "..tostring(codeId)) end
end

local function notify(name, params) C4:SendToProxy(PROXY, name, params or {}, "NOTIFY") end

-- ---------- commands ----------
local function setPower(zone, on)
  if cfg.method == "IP" then
    ynca(zone, "PWR", on and "On" or "Standby")
    if on and cfg.wakeIR and zone == "MAIN" then ir(IRCODE.POWER_ON) end   -- wake a cold unit
  elseif zone == "MAIN" then
    ir(on and IRCODE.POWER_ON or IRCODE.POWER_OFF)
  else
    dbg("IR mode: Zone2 power needs IP")
  end
end

local function setInput(zone, ynIn)
  if not ynIn then return end
  if cfg.method == "IP" then ynca(zone, "INP", ynIn)
  elseif zone == "MAIN" then ir(INPUT_IR[ynIn])
  else dbg("IR mode: Zone2 input needs IP") end
end

local function setMute(zone, on)
  if cfg.method == "IP" then ynca(zone, "MUTE", on and "On" or "Off")
  else ir(IRCODE.MUTE) end                   -- IR mute is toggle-only
end

local function setVolumeLevel(zone, lvl)
  lvl = tonumber(lvl); if not lvl then return end
  if cfg.method == "IP" then
    ynca(zone, "VOL", string.format("%.1f", levelToDb(lvl)))
  else                                        -- IR: step toward target from last known
    local cur = state[zone].lvl or 0
    local steps = math.min(40, math.floor(math.abs(lvl-cur)/2 + 0.5))
    local code = (lvl > cur) and IRCODE.VOL_UP or IRCODE.VOL_DOWN
    for _=1,steps do ir(code) end
  end
  state[zone].lvl = lvl
  notify("VOLUME_LEVEL_CHANGED", {LEVEL=tostring(lvl), OUTPUT=zones[zone].out})
end

local function volStep(zone, up)
  if cfg.method == "IP" then ynca(zone, "VOL", up and "Up" or "Down")
  else ir(up and IRCODE.VOL_UP or IRCODE.VOL_DOWN) end
end

local function setSurround(zone, id)
  local v = SURROUND[tonumber(id)]
  if v then ynca(zone, "SOUNDPRG", v) end     -- IP only; Yamaha surround has no clean discrete IR
end

-- ---------- proxy -> driver ----------
local NAV = { UP=IRCODE.UP, DOWN=IRCODE.DOWN, LEFT=IRCODE.LEFT, RIGHT=IRCODE.RIGHT, ENTER=IRCODE.ENTER,
              CANCEL=IRCODE.RETURN, EXIT=IRCODE.RETURN, RECALL=IRCODE.RETURN, MENU=IRCODE.MENU,
              HOME=IRCODE.HOME, SETTINGS=IRCODE.OPTION, INFO=IRCODE.OPTION,
              PLAY=IRCODE.PLAY, PAUSE=IRCODE.PAUSE, STOP=IRCODE.STOP,
              SKIP_FWD=IRCODE.SKIP_FWD, SKIP_REV=IRCODE.SKIP_REV }

function ReceivedFromProxy(idBinding, strCommand, tParams)
  tParams = tParams or {}
  local zone = zoneForOutput(tParams.OUTPUT)
  local c = strCommand
  if     c == "ON"  then setPower(zone, true)
  elseif c == "OFF" then setPower(zone, false)
  elseif c == "SET_INPUT" then setInput(zone, inputForBinding(tParams.INPUT))
  elseif c == "SET_VOLUME_LEVEL" then setVolumeLevel(zone, tParams.LEVEL)
  elseif c == "PULSE_VOL_UP"   then volStep(zone, true)
  elseif c == "PULSE_VOL_DOWN" then volStep(zone, false)
  elseif c == "START_VOL_UP"   then if cfg.method=="IR" then C4:SendIRStart(IR,IRCODE.VOL_UP) else volStep(zone,true) end
  elseif c == "STOP_VOL_UP"    then if cfg.method=="IR" then C4:SendIRStop(IR,IRCODE.VOL_UP) end
  elseif c == "START_VOL_DOWN" then if cfg.method=="IR" then C4:SendIRStart(IR,IRCODE.VOL_DOWN) else volStep(zone,false) end
  elseif c == "STOP_VOL_DOWN"  then if cfg.method=="IR" then C4:SendIRStop(IR,IRCODE.VOL_DOWN) end
  elseif c == "MUTE_ON"  then setMute(zone, true)
  elseif c == "MUTE_OFF" then setMute(zone, false)
  elseif c == "MUTE_TOGGLE" then
    if cfg.method=="IP" then setMute(zone, not state[zone].muted) else ir(IRCODE.MUTE) end
  elseif c == "SET_SURROUND_MODE" then setSurround(zone, tParams.SURROUND_MODE)
  elseif c == "DISCONNECT_OUTPUT" then -- room-off handled via OFF; no-op
  elseif c == "CONNECT_OUTPUT" then    -- no-op
  elseif c == "IS_AV_OUTPUT_TO_INPUT_VALID" then return "True"
  elseif c == "GET_AUDIO_INPUTS" then  -- ignore
  elseif c == "BINDING_CHANGE_ACTION" then -- ignore
  elseif NAV[c] then ir(NAV[c])
  else dbg("unhandled proxy cmd: "..tostring(c)) end
end

-- ---------- receiver -> driver (YNCA feedback) ----------
function handleLine(line)
  local su, fn, val = line:match("^@([%w%-]+):([%w%-]+)=(.*)$")
  if not su then dbg("RX? "..line); return end
  dbg("RX "..line)
  if su == "SYS" and fn == "MODELNAME" then pcall(function() C4:UpdateProperty("Model", val) end); return end
  local zone = (su == "ZONE2") and "ZONE2" or (su == "MAIN") and "MAIN" or nil
  if not zone then return end
  if fn == "PWR" then
    local on = (val == "On"); state[zone].pwr = on
    if zone == "MAIN" then notify(on and "ON" or "OFF"); setVar("POWER", on and "1" or "0") end
  elseif fn == "VOL" then
    local lvl = dbToLevel(val)
    if lvl then state[zone].lvl = lvl; notify("VOLUME_LEVEL_CHANGED", {LEVEL=tostring(lvl), OUTPUT=zones[zone].out}) end
  elseif fn == "MUTE" then
    local m = (val ~= "Off"); state[zone].muted = m
    notify("MUTE_CHANGED", {MUTE = m and "true" or "false", OUTPUT=zones[zone].out})
  elseif fn == "INP" then
    local b = INPUT_BIND[val]
    if b then notify("INPUT_OUTPUT_CHANGED", {INPUT=tostring(b), OUTPUT=zones[zone].out}) end
    if zone == "MAIN" then setVar("CURRENT_INPUT", val) end
  elseif fn == "SOUNDPRG" then
    for id, name in pairs(SURROUND) do
      if name == val then notify("SURROUND_MODE_CHANGED", {SURROUND_MODE=tostring(id), OUTPUT=zones[zone].out}) end
    end
  end
end

function ReceivedFromNetwork(idBinding, nPort, strData)
  if idBinding ~= NET then return end
  rxbuf = rxbuf .. strData
  while true do
    local line, rest = rxbuf:match("^(.-)\r?\n(.*)$")
    if not line then break end
    rxbuf = rest
    if #line > 0 then handleLine(line) end
  end
end

function OnConnectionStatusChanged(idBinding, nPort, strStatus)
  if idBinding ~= NET then return end
  online = (strStatus == "ONLINE")
  dbg("network "..strStatus)
  if online and cfg.method == "IP" then         -- one-shot state sync, NO polling loop
    C4:SendToNetwork(NET, PORT, "@SYS:MODELNAME=?\r\n")
    C4:SendToNetwork(NET, PORT, "@MAIN:BASIC=?\r\n")
    C4:SendToNetwork(NET, PORT, "@ZONE2:BASIC=?\r\n")
  end
end

-- ---------- lifecycle ----------
function OnPropertyChanged(strProperty)
  local v = Properties[strProperty]
  if     strProperty == "Control Method"  then cfg.method = (v == "IR") and "IR" or "IP"
  elseif strProperty == "Power On via IR" then cfg.wakeIR = (v == "On")
  elseif strProperty == "Max Volume"      then cfg.volMax = tonumber((tostring(v)):match("%-?%d+%.?%d*")) or 0.0
  elseif strProperty == "Debug Mode"      then cfg.debug  = (v == "On") and 1 or 0 end
end

function OnDriverLateInit()
  pcall(function() C4:AddVariable("POWER", "0", "BOOL") end)
  pcall(function() C4:AddVariable("CURRENT_INPUT", "", "STRING") end)
  for _, p in ipairs({"Control Method","Power On via IR","Max Volume","Debug Mode"}) do OnPropertyChanged(p) end
  dbg("Yamaha RX500A driver ready ("..cfg.method..")")
end

function ExecuteCommand(strCommand, tParams)
  if     strCommand == "Power On"   then setPower("MAIN", true)
  elseif strCommand == "Power Off"  then setPower("MAIN", false)
  elseif strCommand == "Toggle Mute" then
    if cfg.method == "IP" then setMute("MAIN", not state.MAIN.muted) else ir(IRCODE.MUTE) end
  elseif strCommand == "Query Status" then
    if online then C4:SendToNetwork(NET, PORT, "@MAIN:BASIC=?\r\n") end
  end
end
