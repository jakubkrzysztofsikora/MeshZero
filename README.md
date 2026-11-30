# MeshZero

![Social Preview of App](assets/social-preview.png)

A Meshtastic client for the M5Stack CardputerZero with the Cap LoRa-1262.

The Cardputer Zero needed a fully featured meshtastic client, but the only
available app was their built in LoRa app, which is a basic implementation.
The goal with this project was to implement everything that the meshtastid
daemon supports, and bring the Cardputer up with full Meshtastic support.

My long term goal is to expand the app's abilities into Meshcore and potentially
other mesh networking technologies.

## A little taste...

![Chats](screenshots/1-chats.png) ![Nodes](screenshots/3-nodes.png) ![Map](screenshots/5-map.png)

## What it does

- Channel chat and DMs with delivery status and unread counts.
- Tapbacks, replies and emoji: react to any message, answer one in
  particular, pick emoji from a grid while writing.
- Message details (signal, hops, encryption, delivery) and sending a failed
  message again.
- Sounds for new messages, alert bells, and muting per chat.
- Optional background mode that keeps the radio running after you close the app.
- Node listing with details, actions, and all supported functions. Search by
  name or ID, and filter by online, direct, favorites and more.
- Sensor readings (environment, power, air quality) on a node's page.
- A map of the nodes around you: a simple radar, or pins on a street or
  topographic map. Map tiles are downloaded as you look at them and kept, so
  places you have seen before work without a network.
- The radar can turn with the device, using its compass, so that what is ahead
  of you is at the top.
- Metric or imperial units. With imperial, distances and altitudes are in feet
  and miles and the topographic map has its heights in feet inside the United
  States.
- A radio page with link state, counters, GPS fix and a live packet log.
- Settings for most of what the phone apps cover: region, modem preset,
  channels and keys (add by URL or by scanning a QR code with the camera,
  share by QR), custom modem settings, node name and role, position,
  power, network, security, MQTT, telemetry and a few other modules.
- A protected local API for MeshMonitor and the `meshtastic` CLI through SSH
  forwarding, plus PIN-protected Bluetooth for the phone apps (early access).
- Supports the new and old model Cap Lora 1262 modules.
- Community Configs allow meshtastic groups/regions around the world to submit their
  preferred radio and channel configurations for easy setup.

## You need

- CardputerZero on the official 64-bit Debian 13 image.
- Cap LoRa-1262 with an appropriate antenna for your region.


> [!IMPORTANT]
> Power the device off before you attach or remove the cap. It is not
hotswappable and can cause damage. Avoid using without an antenna attached.


## Install

### Store Install

The [Cardputer.cc listing](https://cardputer.cc/#/apps/MSH0) is upstream MeshZero. Install the hardened package below to use the protections documented here.

### APT

```sh
sudo apt install ./meshzero_<version>_arm64.deb
```

### DPKG
Install the dependencies first:

```sh
sudo apt install adduser python3 python3-yaml systemd libgpiod3 libi2c0 libinput10 liborcania2.3 libsdl2-2.0-0 libssl3t64 libsystemd0 libulfius2.7t64 libusb-1.0-0 libuv1t64 libx11-6 libxkbcommon0 libyaml-cpp0.8
```

then install:
``` sh
sudo dpkg -i ./meshzero_<version>_arm64.deb
```

## Community Configurations

Some local meshes do not use one of the official modem presets, and have
agreed upon radio and channel configurations for their area. With community
configurations, I want to enable communities around the world to submit
their preferred settings so that you can set them on your Cardputer with just
a click.

I will start by adding the most common configurations, but hope the community
will reach out to add their settings as this app becomes more popular (hopefully).

## Keys

| Key | What it does |
| --- | --- |
| Arrows (F, X, Z, C) | Move and scroll. No Fn needed, except while typing text |
| Enter | Open, edit, send |
| Up, in a chat | Pick a message. Up and Down move between messages, Enter offers what to do with it: react, reply, details, send again |
| Tab, in a chat | Emoji to put into the message being written |
| Ctrl+G, in a chat | Send the message with an alert bell |
| M, on a chat in Chats | Mute or unmute it |
| S, V and /, in Nodes | Sort, filter, and search by name or ID |
| Esc | Back. On a changed settings page it asks whether to save. On the main pages, hold it for 2 seconds to leave the app |
| Tab, Left, Right | Switch between Chats, Nodes, Map, Radio and Setup |
| + and - | Zoom the map, 0 to fit everything |
| H, on the radar | Turn the radar with the device, using its compass, or keep north up. Asks to calibrate the compass the first time |
| M, on the map | Switch between the radar, the street map and the topographic map |
| Enter, on the map | Lets the arrows move the street or topographic map. Enter again when done |
| ? | Help |

## Running in the background

The radio stops about 10 seconds after you close the app, so other apps can use
the LoRa cap. To keep receiving messages and relaying for the mesh while it's
closed, turn on Setup > Run in background. While it's on, MeshZero owns the LoRa
cap and the GPS, so other apps can't use them.

## Using it from other software

The package grants access to the radio API and chat history through the
`meshzero` group. On the Cardputer, grant the device's launcher account
access once, then log out and back in or reboot so the launcher picks up
the group membership:

```sh
sudo adduser "$(id -un)" meshzero
```

The command assumes you run it as the launcher account, before `sudo`.
Only grant group membership to accounts you trust with the radio's keys,
settings, and messages. Check the service with `systemctl status meshzero`
if the app cannot connect.

The packaged service uses `/run/meshzero/api.sock` for clients. For a remote
Meshtastic TCP client, point it at the local end of an authenticated SSH tunnel:

```sh
ssh -N -o ExitOnForwardFailure=yes \
  -L 127.0.0.1:4403:/run/meshzero/api.sock YOUR_USER@CARDPUTER_ADDRESS
meshtastic --host 127.0.0.1 --info
```

The SSH account must belong to the `meshzero` group. The address can be the
Cardputer's Tailscale address. The service keeps TCP 4404 in a private
network namespace and refuses to start if it shares the host namespace.
It reads the configured interface's host MAC on every radio start attempt,
including when the interface appears after the service. Set
`MESHZERO_RADIO_MAC` in `/etc/meshzero/meshzero.conf` to override that identity.

The built-in MQTT client cannot reach external brokers. A compatible phone
can provide its own MQTT proxy. File transfer through MeshZero is disabled.
The bundled radio's console output is suppressed to protect credentials, so
use the proxy's service status for startup diagnostics.

This fork does not automatically check upstream for updates. Downloaded map
tiles use a separate cache from manually staged offline tiles.

## Bluetooth (early access)

Set Setup > App connection to Bluetooth and pick the device in the Meshtastic
phone app. The device shows up
as your short name and four digits, like `MZ01_1a2b`. The first time,
a six-digit code appears on the Cardputer to type on the phone, so keep
MeshZero open for that. After pairing, the phone connects by itself, and a
Bluetooth icon shows in the top bar while it is connected.

To unpair, use "Forget the paired phone" on the same page, and forget the
device in the phone's Bluetooth settings too.

## Building

On a desktop, for development:

```sh
sudo apt install libsystemd-dev        # for Bluetooth; without it the service is built without
cmake -S . -B build/host -G Ninja      # add -DMESHZERO_SDL=ON for a window (needs libsdl2-dev)
cmake --build build/host
ctest --test-dir build/host            # the proxy test also wants: pip install meshtastic
```

You don't need the hardware to work on it. `tools/fakeradio.py` pretends to be
a radio with a handful of nodes:

```sh
pip install meshtastic
python3 tools/fakeradio.py &
mkdir -m 700 -p /tmp/mz
MESHZERO_STATE_DIR=/tmp/mz build/host/meshzerod serve --socket /tmp/mz/api.sock &
MESHZERO_STATE_DIR=/tmp/mz build/host/meshzero --host /tmp/mz/api.sock --display sdl
```

The arm64 package is cross-built in Docker:

```sh
packaging/build-deb.sh                 # writes dist/meshzero_<version>_arm64.deb
```

## License

GPL-3.0-only. See [LICENSE](LICENSE) and
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
