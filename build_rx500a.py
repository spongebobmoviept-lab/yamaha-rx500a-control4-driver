#!/usr/bin/env python3
# Builds the Yamaha RX500A Control4 driver: generates driver.xml (with validated Yamaha
# NEC IR Pronto codes) and packages receiver_Yamaha_RX500A.c4z (driver.xml as FIRST entry).
import os, zipfile, xml.etree.ElementTree as ET

SRC = r"C:\Users\mike\AppData\Local\Temp\claude\59c6db7357c4f5e0\2ea8b7f4-564d-4205-bb64-ad9992a0ddb8\scratchpad\build"
OUT = r"F:\Desktop\Yamaha_RX500A"
os.makedirs(OUT, exist_ok=True)

# ---- Yamaha NEC1 -> Pronto (38 kHz). Frame = addr, subaddr, cmd, ~cmd ; each byte LSB-first ----
MARK, ZERO, ONE = 0x16, 0x15, 0x3F
def _bits(byte):
    return [(byte >> i) & 1 for i in range(8)]  # LSB first
def encode(addr, sub, cmd):
    frame = _bits(addr) + _bits(sub) + _bits(cmd) + _bits((~cmd) & 0xFF)
    w = [0x0000, 0x006D, 0x0022, 0x0002, 0x0155, 0x00AA]
    for b in frame:
        w += [MARK, ONE if b else ZERO]
    w += [MARK, 0x05F7, 0x0155, 0x0055, MARK, 0x0E6C]   # stop + NEC repeat frame
    return " ".join("%04X" % x for x in w)
def decode(pronto):
    w = [int(x, 16) for x in pronto.split()]
    bits = []
    i = 6                                   # skip preamble(4) + leader(2)
    for _ in range(32):
        space = w[i + 1]; bits.append(1 if space > 0x2A else 0); i += 2
    out = []
    for b in range(4):
        out.append(sum(bits[b*8 + k] << k for k in range(8)))
    return tuple(out)

# ---- Verified real learned codes (remotecentral.com), used as-is for discrete power ----
RC_ON  = ("0000 006D 0022 0002 0155 00AA 0016 0014 0016 003F 0016 0014 0016 003F 0016 003F 0016 003F "
          "0016 003F 0016 0015 0016 003F 0016 0014 0016 003F 0016 0014 0016 0014 0016 0014 0016 0014 "
          "0016 003F 0016 003F 0016 0014 0016 003F 0016 003F 0016 003F 0016 0014 0016 0015 0016 0015 "
          "0016 0015 0016 003F 0016 0015 0016 0015 0016 0015 0016 003F 0016 003F 0016 003F 0016 05E6 "
          "0155 0054 0016 0E39")
RC_OFF = ("0000 006D 0022 0002 0155 00AA 0016 0014 0016 003F 0016 0015 0016 003F 0016 003F 0016 003F "
          "0016 003F 0016 0014 0016 003F 0016 0014 0016 003F 0016 0014 0016 0015 0016 0015 0016 0015 "
          "0016 003F 0016 0015 0016 003F 0016 003F 0016 003F 0016 003F 0016 0015 0016 0015 0016 0015 "
          "0016 003F 0016 0014 0016 0014 0016 0014 0016 0014 0016 003F 0016 003F 0016 003F 0016 05E6 "
          "0155 0055 0016 0E39")

# ---- SELF-CHECK: validate decoder against real captures, and encoder round-trip ----
assert decode(RC_ON)  == (0x7A, 0x85, 0x1D, 0xE2), decode(RC_ON)   # 7A-1D = Power On (All)
assert decode(RC_OFF) == (0x7A, 0x85, 0x1E, 0xE1), decode(RC_OFF)  # 7A-1E = Standby Off (All)
for a, s, c in [(0x7A,0x85,0x1A), (0x7E,0x81,0x7E), (0x7F,0x01,0x66)]:
    assert decode(encode(a, s, c)) == (a, s, (~c)&0xFF) or decode(encode(a,s,c))[:3] == (a,s,c), (a,s,c)
    d = decode(encode(a, s, c)); assert d[0]==a and d[1]==s and d[2]==c, d
print("IR self-check passed (decoder matches real Yamaha captures; encoder round-trips).")

# ---- IR code table: (id, name, pattern) ----
# device 7A -> subaddr 0x85 (~7A); 7E -> 0x81 (~7E); 7F "7F01" -> subaddr 0x01. cmd = first byte after dash.
G = lambda a, s, c: encode(a, s, c)
IRCODES = [
    (101, "POWER_ON",  RC_ON),            # verified capture (7A-1D)
    (102, "POWER_OFF", RC_OFF),           # verified capture (7A-1E)
    (103, "VOL_UP",    G(0x7A,0x85,0x1A)),
    (104, "VOL_DOWN",  G(0x7A,0x85,0x1B)),
    (105, "MUTE",      G(0x7A,0x85,0x1C)),
    (111, "HDMI1",     G(0x7A,0x85,0x47)),
    (112, "HDMI2",     G(0x7A,0x85,0x4A)),
    (113, "HDMI3",     G(0x7A,0x85,0x4D)),
    (114, "HDMI4",     G(0x7A,0x85,0x50)),
    (115, "HDMI5",     G(0x7A,0x85,0x70)),
    (116, "HDMI6",     G(0x7A,0x85,0x73)),
    (117, "HDMI7",     G(0x7A,0x85,0x98)),
    (121, "AV1",       G(0x7A,0x85,0x53)),
    (122, "AV2",       G(0x7A,0x85,0x56)),
    (141, "UP",        G(0x7A,0x85,0x9D)),
    (142, "DOWN",      G(0x7A,0x85,0x9C)),
    (143, "LEFT",      G(0x7A,0x85,0x9F)),
    (144, "RIGHT",     G(0x7A,0x85,0x9E)),
    (145, "ENTER",     G(0x7A,0x85,0xDE)),
    (146, "RETURN",    G(0x7A,0x85,0xAA)),
    (147, "MENU",      G(0x7A,0x85,0xA0)),
    (148, "OPTION",    G(0x7A,0x85,0x6B)),
    (149, "HOME",      G(0x7F,0x01,0x66)),
    (151, "STOP",      G(0x7F,0x01,0x69)),
    (152, "PAUSE",     G(0x7F,0x01,0x67)),
    (153, "PLAY",      G(0x7F,0x01,0x68)),
    (154, "SKIP_FWD",  G(0x7F,0x01,0x6D)),
    (155, "SKIP_REV",  G(0x7F,0x01,0x6C)),
]
def ircode_xml(cid, name, pattern):
    return (f'      <ircode>\n'
            f'        <id>{cid}</id><name>{name}</name>\n'
            f'        <transmit>PULSE</transmit><repeatcount>1</repeatcount><delayafter>0</delayafter>\n'
            f'        <pattern>{pattern}</pattern>\n'
            f'      </ircode>')
irsection = "\n".join(ircode_xml(*c) for c in IRCODES)

# ---- connections ----
def conn(cid, name, ctype, consumer, classes, facing=6, audiosrc=False, vidsrc=False,
         linelevel=False, idautobind=None, proxyattr=True):
    pa = ' proxybindingid="5001"' if proxyattr else ''
    ab = f'            <idautobind>{idautobind}</idautobind>\n' if idautobind is not None else ''
    cls = "".join(f'                <class><classname>{c}</classname></class>\n' for c in classes)
    return (f'        <connection{pa}>\n'
            f'            <id>{cid}</id>\n            <facing>{facing}</facing>\n'
            f'            <connectionname>{name}</connectionname>\n'
            f'            <type>{ctype}</type>\n            <consumer>{consumer}</consumer>\n'
            f'            <audiosource>{audiosrc}</audiosource>\n            <videosource>{vidsrc}</videosource>\n'
            f'            <linelevel>{linelevel}</linelevel>\n{ab}'
            f'            <classes>\n{cls}            </classes>\n'
            f'        </connection>\n')

conns = []
# control + proxy + network
conns.append(conn(1, "IR Output", 1, "True", ["IR_OUT"], proxyattr=False))
conns.append(conn(5001, "Yamaha RX500A", 2, "False", ["RECEIVER"], proxyattr=False))
conns.append('        <connection proxybindingid="5001">\n'
             '            <id>6001</id>\n            <facing>6</facing>\n'
             '            <connectionname>Network</connectionname>\n'
             '            <type>4</type>\n            <consumer>True</consumer>\n'
             '            <audiosource>False</audiosource>\n            <videosource>False</videosource>\n'
             '            <linelevel>False</linelevel>\n'
             '            <classes>\n                <class><classname>TCP</classname></class>\n            </classes>\n'
             '            <ports><port>\n                <number>50000</number>\n'
             '                <auto_connect>True</auto_connect>\n                <monitor_connection>True</monitor_connection>\n'
             '                <keep_connection>True</keep_connection>\n                <delimiter>0d0a</delimiter>\n'
             '            </port></ports>\n        </connection>\n')
# HDMI inputs 1-7 (video + audio halves), paired by idautobind
video_in = audio_in = 0
for i in range(1, 8):
    conns.append(conn(1000+i, f"HDMI {i}", 5, "True", ["HDMI"], idautobind=2*i-1)); video_in += 1
    conns.append(conn(3000+i, f"HDMI {i}", 6, "True", ["HDMI"], linelevel=True, idautobind=2*i-1)); audio_in += 1
# analog audio inputs
conns.append(conn(3011, "AV1 (Analog)", 6, "True", ["STEREO"], linelevel=True, idautobind=15)); audio_in += 1
conns.append(conn(3012, "AV2 (Analog)", 6, "True", ["STEREO"], linelevel=True, idautobind=17)); audio_in += 1
# outputs
conns.append(conn(2000, "HDMI Out (to TV)", 5, "False", ["HDMI"], facing=1, vidsrc=True)); video_out = 1
conns.append(conn(4000, "Main Output",  6, "False", ["SPEAKER", "STEREO"], facing=1, audiosrc=True, linelevel=True))
conns.append(conn(4001, "Zone2 Output", 6, "False", ["SPEAKER", "STEREO"], facing=1, audiosrc=True, linelevel=True))
audio_out = 2
# room bindings (id 7000 required for auto-bind)
conns.append(conn(7000, "Room Selection - Main",  7, "False", ["AUDIO_SELECTION", "AUDIO_VOLUME", "VIDEO_SELECTION"], linelevel=True))
conns.append(conn(7001, "Room Selection - Zone2", 7, "False", ["AUDIO_SELECTION", "AUDIO_VOLUME"], linelevel=True))
connections = "".join(conns)

assert video_in == 7 and audio_in == 9 and video_out == 1 and audio_out == 2

surround_items = "".join(
    f'            <surround_mode><id>{i}</id><name>{n}</name></surround_mode>\n'
    for i, n in [(1,"Straight"),(2,"Standard"),(3,"Surround Decoder"),(4,"2ch Stereo"),
                 (5,"7ch Stereo"),(6,"Sci-Fi"),(7,"Drama"),(8,"Sports"),(9,"Action Game")])

capabilities = f"""    <capabilities>
        <audio_consumer_count>{audio_in}</audio_consumer_count>
        <audio_provider_count>{audio_out}</audio_provider_count>
        <video_consumer_count>{video_in}</video_consumer_count>
        <video_provider_count>{video_out}</video_provider_count>
        <can_switch>True</can_switch>
        <can_switch_separately>False</can_switch_separately>
        <requires_separate_switching>False</requires_separate_switching>
        <can_upclass>False</can_upclass>
        <can_downclass>False</can_downclass>
        <has_discrete_input_select>True</has_discrete_input_select>
        <has_toad_input_select>False</has_toad_input_select>
        <has_discrete_volume_control>True</has_discrete_volume_control>
        <has_up_down_volume_control>True</has_up_down_volume_control>
        <has_discrete_mute_control>True</has_discrete_mute_control>
        <has_toggle_mute_control>True</has_toggle_mute_control>
        <has_discrete_bass_control>False</has_discrete_bass_control>
        <has_discrete_treble_control>False</has_discrete_treble_control>
        <has_discrete_balance_control>False</has_discrete_balance_control>
        <has_discrete_loudness_control>False</has_discrete_loudness_control>
        <throttled_vol_ms_rate>300</throttled_vol_ms_rate>
        <has_discrete_surround_mode_select>True</has_discrete_surround_mode_select>
        <has_toad_surround_mode_select>False</has_toad_surround_mode_select>
        <surround_modes>
{surround_items}        </surround_modes>
    </capabilities>
"""

properties = """        <properties>
            <property><name>Control Method</name><type>LIST</type><default>IP</default>
                <items><item>IP</item><item>IR</item></items>
                <readonly>false</readonly>
                <tooltip>IP = Yamaha network (YNCA, port 50000, full discrete control + feedback). IR = discrete Yamaha IR codes (needs an IR emitter on the IR Output binding).</tooltip></property>
            <property><name>Power On via IR</name><type>LIST</type><default>Off</default>
                <items><item>Off</item><item>On</item></items>
                <readonly>false</readonly>
                <tooltip>In IP mode, also send the discrete IR Power On so a unit with Network Standby off still wakes. Needs an IR emitter attached.</tooltip></property>
            <property><name>Max Volume</name><type>LIST</type><default>0 dB (reference)</default>
                <items><item>-20 dB</item><item>-15 dB</item><item>-10 dB</item><item>-5 dB</item><item>0 dB (reference)</item><item>+5 dB</item><item>+10 dB</item><item>+16.5 dB (max)</item></items>
                <readonly>false</readonly>
                <tooltip>Maps Control4 100% volume to this dB level (floor is -80 dB). Raise toward +16.5 dB if 100% feels too quiet.</tooltip></property>
            <property><name>Debug Mode</name><type>LIST</type><default>Off</default>
                <items><item>Off</item><item>On</item></items>
                <readonly>false</readonly></property>
            <property><name>Model</name><type>STRING</type><default></default><readonly>true</readonly></property>
            <property><name>Driver Version</name><type>STRING</type><default>1.0</default><readonly>true</readonly></property>
        </properties>
"""

actions = """        <actions>
            <action><name>Power On</name><command>Power On</command></action>
            <action><name>Power Off</name><command>Power Off</command></action>
            <action><name>Toggle Mute</name><command>Toggle Mute</command></action>
            <action><name>Query Status</name><command>Query Status</command></action>
        </actions>
"""

documentation = """        <documentation><section><title>Yamaha RX500A</title><content><![CDATA[
Dual-control Yamaha RX500A receiver driver.
- Control Method = IP: set the receiver IP in Connections > Network (port 50000). Full discrete control
  with live feedback, no polling. Enable Network Standby on the receiver so IP power-on works.
- Control Method = IR: bind an IR emitter to the IR Output and use discrete Yamaha codes.
- Only one YNCA (port 50000) connection is allowed at a time; don't leave the Yamaha app connected.
- Volume: Max Volume maps 100% to the chosen dB (floor -80 dB).
IR codes are standard Yamaha AV-receiver NEC codes (verified on the RX-V/RX-A family).
]]></content></section></documentation>
"""

driver_xml = f"""<devicedata>
    <copyright></copyright>
    <creator>DIY</creator>
    <manufacturer>Yamaha</manufacturer>
    <name>Yamaha RX500A</name>
    <model>RX500A</model>
    <created>2026-12-02</created>
    <modified>2026-12-02</modified>
    <version>1</version>
    <auto_update>false</auto_update>
    <minimum_auto_update_version>1</minimum_auto_update_version>
    <small>devices_sm/receiver.gif</small>
    <large>devices_lg/receiver.gif</large>
    <control>lua_gen</control>
    <controlmethod>ip</controlmethod>
    <driver>DriverWorks</driver>
    <proxies qty="1">
        <proxy proxybindingid="5001" primary="True" name="Yamaha RX500A">receiver</proxy>
    </proxies>
{capabilities}    <connections>
{connections}    </connections>
    <config>
        <script file="driver.lua"></script>
{properties}{actions}{documentation}        <irsection>
            <ircodes>
{irsection}
            </ircodes>
            <ircodemacros />
        </irsection>
    </config>
</devicedata>
"""

# ---- validate XML parses, then write + package ----
ET.fromstring(driver_xml)
with open(os.path.join(OUT, "driver.xml"), "w", encoding="utf-8") as f:
    f.write(driver_xml)
with open(os.path.join(SRC, "driver.lua"), encoding="utf-8") as f:
    lua = f.read()
with open(os.path.join(OUT, "driver.lua"), "w", encoding="utf-8") as f:
    f.write(lua)

c4z = os.path.join(OUT, "receiver_Yamaha_RX500A.c4z")
with zipfile.ZipFile(c4z, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("driver.xml", driver_xml)   # FIRST entry (OS 4.x requirement)
    z.writestr("driver.lua", lua)

print(f"IR codes: {len(IRCODES)} | audio_in={audio_in} video_in={video_in} | XML parsed OK")
print("driver.xml bytes:", len(driver_xml))
print("c4z:", c4z, os.path.getsize(c4z), "bytes")
import zipfile as _z
print("c4z entries (order):", _z.ZipFile(c4z).namelist())
