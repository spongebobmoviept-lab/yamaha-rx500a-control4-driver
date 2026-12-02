# Yamaha RX500A - Control4 driver

Dual-control receiver driver for the current Yamaha RX500A (MusicCast generation).
- IP (recommended): Yamaha YNCA over TCP port 50000 - fully discrete power / input /
  volume / mute / scene with live push feedback and NO polling.
- IR: discrete Yamaha NEC codes (discrete Power On AND Power Off, inputs, volume, mute).

Pick the method with the Control Method property (default IP).

## Install
1. Copy receiver_Yamaha_RX500A.c4z to Documents\Control4\Drivers on the Composer PC.
2. Composer Pro: System Design > Search > My Drivers > double-click to add. Place in the room.
3. Set Control Method.

### IP mode
- Connections > Network: set the receiver IP (reserve in DHCP). Port 50000.
- On the receiver enable Network Standby so it answers and can power on over IP.
- Only ONE YNCA connection to port 50000 at a time - do not leave the Yamaha app connected.

### IR mode
- Bind an IR emitter to the IR Output and aim it at the receiver.
- Zone2 over IR is not included (use IP for Zone2); everything else works over IR.
- Optional: in IP mode set Power On via IR = On to also fire the discrete IR power-on
  (wakes a unit with Network Standby off). Needs an emitter attached.

## Bindings
- Inputs: HDMI 1-7 (video+audio), AV1 / AV2 (analog audio).
- Output: HDMI Out -> the TV HDMI input.
- Room: "Room Selection - Main" (7000) -> room Audio End-Point + Audio Volume. "...Zone2" (7001) for Zone 2.

## Volume
Control4 100% maps to the Max Volume property (default 0 dB reference; floor -80 dB).

## Notes
- IR = standard Yamaha AV-receiver NEC set (device 7A/7E/7F01): power verified against real
  captures, the rest generated. If an input code is ignored, re-learn it and replace the
  matching <pattern> in driver.xml.
- IP command strings are the YNCA protocol (same one Home Assistant yamaha_ynca uses).
