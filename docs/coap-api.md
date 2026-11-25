# TRÅDFRI gateway CoAP API reference

Reference for the CoAP(s) API that `pytradfri` speaks to the IKEA TRÅDFRI
gateway (E1526). Verified against gateway firmware **1.21.57** (the final
firmware; IKEA stopped updating the gateway in July 2024 in favour of the
DIRIGERA hub, which this library does not support).

The gateway listens on `coaps://<gateway-ip>:5684` using DTLS with a
pre-shared key. Resource paths are numeric; payload keys are numeric too. The
symbolic names used below are the `ATTR_*` / `ROOT_*` constants from
[`pytradfri/const.py`](../pytradfri/const.py).

> Numbers only have meaning in context — the same key (e.g. `9003` instance id,
> `5850` on/off) appears on many resources. Read each table against the
> resource it documents.

## Contents

- [Authentication](#authentication)
- [Resource map (fw 1.21.57)](#resource-map-fw-12157)
- [Devices (`15001`)](#devices-15001)
- [Groups (`15004`) and reassigning accessories](#groups-15004-and-reassigning-accessories)
- [Moods / scenes (`15005`)](#moods--scenes-15005)
- [Smart tasks (`15010`)](#smart-tasks-15010)
- [Gateway (`15011`)](#gateway-15011)
- [Pairing accessories: gateway-join vs. touchlink](#pairing-accessories-gateway-join-vs-touchlink)
- [Firmware / OTA (read-only findings)](#firmware--ota-read-only-findings)
- [CoAP response / method codes](#coap-response--method-codes)

## Authentication

Two-step. The 16-character security **code** printed on the bottom of the
gateway is used **once** to register a client identity and obtain a long-lived
pre-shared key (PSK); the PSK is used for every subsequent request.

```
# Register: POST to 15011/9063 as the bootstrap identity "Client_identity"
#   using the gateway code as the DTLS key, body {9090: <your-identity>}
# Response: {9091: <PSK>, 9029: <gw-firmware-version>}
```

`pytradfri` exposes this as `Gateway.generate_psk(identity)` (see
`gateway.py`). Store the `(identity, PSK)` pair; the security code is not needed
again. Home Assistant keeps them in its config entry — never log the PSK.

Relevant constants: `ATTR_AUTH="9063"`, `ATTR_IDENTITY/ATTR_CLIENT_IDENTITY_PROPOSED="9090"`,
`ATTR_PSK="9091"`, `ATTR_FIRMWARE_VERSION="9029"`.

## Resource map (fw 1.21.57)

From `GET /.well-known/core` on a live 1.21.57 gateway (`Gateway.get_endpoints()`):

| Path | Const | Purpose |
|------|-------|---------|
| `15001` | `ROOT_DEVICES` | Devices; `15001/<id>` per device |
| `15004` | `ROOT_GROUPS` | Groups; `15004/add`, `15004/remove`, `15004/<id>` |
| `15005` | `ROOT_MOODS` | Moods/scenes, nested under a group id |
| `15006` | `ROOT_NOTIFICATION` | Notifications |
| `15010` | `ROOT_SMART_TASKS` | Smart tasks (wake-up, not-home, on/off) |
| `15011/15012` | `ROOT_GATEWAY` / `ATTR_GATEWAY_INFO` | Gateway details + settings |
| `15011/9030` | `ATTR_GATEWAY_REBOOT` | Reboot (POST) |
| `15011/9031` | `ATTR_GATEWAY_FACTORY_DEFAULTS` | Factory reset (POST) — destroys all pairings |
| `15011/9034` | `ATTR_OTA_UPDATE` | UpdateFirmware trigger (PUT; apply/control, no feed check) |
| `15011/9063` | `ATTR_AUTH` | Register client / generate PSK (POST) |
| `15011/9094` | `ATTR_SEND_CERT_TO_GATEWAY` | Cloud-pairing (Alexa/GH) |
| `15011/9095` | `ATTR_SEND_COGNITO_ID_TO_GATEWAY` | Cloud-pairing |
| `15011/9104` | `ATTR_SEND_GH_COGNITO_ID_TO_GATEWAY` | Google Home pairing |
| `15011/9102, 9110(+add/remove/update), 9124, 9132, 9210` | — | Unmapped on 1.21.57 (cloud/HomeKit/IoT provisioning); not modelled by pytradfri |

A bare-metal `GET /.well-known/core` also shows the currently-instantiated
object ids, e.g. `15001/65536` (first device), `15004/131073` (a group),
`15005/131073/196608` (a mood under that group).

## Devices (`15001`)

`GET 15001` → list of device ids. Device ids start at `65536` and increase.
`GET 15001/<id>` → the device object. `pytradfri`'s `Device` wraps it.

| Key | Const | Meaning |
|-----|-------|---------|
| `9001` | `ATTR_NAME` | Device name |
| `9002` | `ATTR_CREATED_AT` | Creation timestamp |
| `9003` | `ATTR_ID` | Instance id |
| `9019` | `ATTR_REACHABLE_STATE` | Reachable (0/1) |
| `9020` | `ATTR_LAST_SEEN` | Last-seen timestamp |
| `9054` | `ATTR_OTA_UPDATE_STATE` | Per-device OTA state (0 = idle) |
| `3` | `ATTR_DEVICE_INFO` | Sub-object: `0`=mfr, `1`=model, `3`=fw, `6`=power source, `9`=battery % |
| `5750` | `ATTR_APPLICATION_TYPE` | Device type (2 = bulb, …) |
| `3311` | `ATTR_LIGHT_CONTROL` | Light array (see below) |
| `3312` | `ATTR_SWITCH_PLUG` | Socket/plug array |
| `3300` | `ATTR_SENSOR` | Sensor array |
| `15015` | `ATTR_START_BLINDS` | Blind array |
| `15025` | `ROOT_AIR_PURIFIER` | Air-purifier array |

**Light (`3311[0]`):** `5850` on/off, `5851` dimmer (0–254), `5706` hex colour,
`5709/5710` xy colour, `5711` mireds, `5707/5708` hue/sat, `5712` transition,
`5849` **power-on behaviour** (see below).
**Socket (`3312[0]`):** `5850` on/off, `5849` power-on behaviour. **Blind (`15015[0]`):** `5536` position
0–100. See `const.py` for the full set.

**Power-on behaviour (`5849`)** is in every light and socket object, as
`StartupOnOff` (`Light.startup_on_off`, `set_startup_on_off()` on the light and
socket controls). Values: 1 = off, 2 = on, 3 = toggle, 4 = previous state, read
back also 0 (the device never reported it) and 5 (a value the gateway didn't
understand). On the reference gateway the reachable IKEA bulbs report 2,
unreachable devices and an outlet report 0. Writing `PUT 15001/<id>
{"3311":[{"5849":4}]}` makes the gateway send a standard ZCL Write Attributes
for On/Off `0x0006` / StartUpOnOff `0x4003` (values 0x00/0x01/0x02/0xFF), with
no manufacturer check; whether the device keeps it is up to the device. Tuya's
private `0x8002` (0/1/2 = off/on/previous, so `2` means something else) is
not reachable through this path, and no other CoAP writer for it was found.

`DELETE 15001/<id>` unpairs a device (`Gateway.remove_device`, added on the
`gateway-management` fork branch). The physical device must be factory-reset
before it can be paired again.

### Battery accessories are read-mostly

Switches, dimmers, shortcut buttons and motion sensors are **sleepy** Zigbee
end-devices. When present in `15001` they expose identity + `3` (battery) +
`9020` last-seen, but the gateway does **not** surface their button events over
CoAP (there is no event stream), so you cannot read "which button was pressed".
Their job is to drive lights/groups directly inside the Zigbee network. This is
a gateway limitation, not a pytradfri gap.

## Groups (`15004`) and reassigning accessories

`GET 15004` → group ids (6 digits, e.g. `131073`). `GET 15004/<id>`:

| Key | Const | Meaning |
|-----|-------|---------|
| `9001` | `ATTR_NAME` | Group name |
| `9003` | `ATTR_ID` | Group instance id |
| `9018` | `ATTR_GROUP_MEMBERS` | Member links: `{15002: {9003: [<ids>]}}` |
| `5850` / `5851` | — | Group on/off / brightness |
| `9039` | `ATTR_MOOD` | Active mood id |

Membership edits (both PUT, body `{9038: <group-id>, 9003: [<device-id>]}`):

- `PUT 15004/add` → `Gateway.add_group_member`
- `PUT 15004/remove` → `Gateway.remove_group_member`

**Membership adds are a two-phase commit.** The PUT returns `2.04 Changed`
as soon as the change is *queued*; the member list only updates when the
device itself answers a ZCL *Add Group Response* (SUCCESS or
DUPLICATE_EXISTS), roughly 10 s later. A device that is off the network —
powered off at the wall, unplugged — never confirms, and the add **silently
never applies**; there is no error response at any layer (the app shows the
same symptom: the request "succeeds" and the list reverts on refresh).
`9019` (reachable, `0`/`1`) on the device predicts this. Removals, in
contrast, update the gateway's list immediately without device confirmation.
Always verify an add by re-reading `9018` after ~10 s.

Create/delete empty groups: `POST 15004` / `DELETE 15004/<id>`
(`Gateway.create_group` / `delete_group`, `gateway-management` branch). The
gateway only deletes empty groups and ignores members supplied at create time —
create, then add members.

**This is how the IKEA app "lets you reassign which lights a remote controls":**
a gateway-joined accessory belongs to a group; you move its binding by editing
group membership. It only works for accessories the gateway actually
owns — see the next section.

## Moods / scenes (`15005`)

Moods are nested under a group: `GET 15005/<group-id>` → mood ids,
`GET 15005/<group-id>/<mood-id>` → mood. Activate by PUT-ing
`{5850: 1, 9039: <mood-id>}` to `15004/<group-id>`. Keys: `9001` name, `9057`
index, `15013` light-settings array.

## Smart tasks (`15010`)

`GET 15010` → task ids. Task type `9040`: 1 = not-home, 2 = on/off, 4 = wake-up.
Trigger-time keys `9044/9046/9047`, action array `9042`, repeat days `9041`.
See `smart_task.py`.

## Gateway (`15011`)

`GET 15011/15012` → gateway info (`Gateway.get_gateway_info()` →
`GatewayInfo`):

| Key | Const | Meaning |
|-----|-------|---------|
| `9029` | `ATTR_FIRMWARE_VERSION` | e.g. `1.21.57` |
| `9059` / `9060` | `ATTR_CURRENT_TIME_UNIX` / `_ISO8601` | Gateway clock |
| `9061` | `ATTR_COMMISSIONING_MODE` | Pairing-window state / countdown (see below) |
| `9023` | `ATTR_NTP` | NTP server |
| `9066` | `ATTR_OTA_TYPE` | Gateway OTA type |
| `9054` | `ATTR_OTA_UPDATE_STATE` | Gateway OTA state (0 = idle) |
| `9055` | `ATTR_GATEWAY_UPDATE_PROGRESS` | OTA progress |
| `9081` | `ATTR_GATEWAY_ID` | Gateway id |
| `9083` | `ATTR_HOMEKIT_ID` | HomeKit setup id |
| `9103` | `ATTR_IOT_ENDPOINT` | AWS IoT endpoint host |

Control:

- `POST 15011/9030` — reboot (`Gateway.reboot`).
- `POST 15011/9031` — **factory reset** (`Gateway.factory_reset`); wipes every
  pairing, group and task. Use with extreme care.
- `PUT 15011/15012` `{9061: <seconds>, 9064: <group-id>, 9001: <new-name>}` —
  open the pairing window for `<seconds>` (max 240, `Gateway.set_commissioning_timeout`).
  `9061` alone opens permit-join. `9064` (optional) names the group a joining
  controller is placed in; `9001` (optional, string) instead creates a new group
  with that name and uses it as the target. This pair of keys is what the IKEA
  app's add-accessory flow sends (`9061: 180` plus one of the two — APK 1.31.1).
  `9061` reads back `0` when closed, otherwise the remaining countdown.

## Pairing accessories: gateway-join vs. touchlink

There are **two distinct** ways an IKEA remote/switch (e.g. E1743 on/off
switch, E1743/E1744 dimmers, E1810 5-button) can be commissioned, and they have
very different consequences for what the gateway and this library can see.

### 1. Gateway-join (manageable) — permit-join with a target group

When an accessory joins the **gateway's** network, a new object appears in
`15001`, the gateway can bind it to groups, and the IKEA app / Home Assistant
can list and **reassign** it. That is the desirable outcome.

The full protocol (from the IKEA Home smart app's APK, 1.31.1): open the
window with a **target group** — `PUT 15011/15012 {9061: 180, 9064: <gid>}`
(or `9001: <new group name>`) — then reset the remote and hold it near the
gateway: **press the pairing button 4× within 5 s, then press-and-hold ≥10 s**
and watch for the gateway's link light to flash. A `1004` notification on
`/15006` and a new `15001/<id>` signal the join.

**Live test on fw 1.21.57 (E1743): our `9061`-only attempt did not join.** With only
`9061` open (confirmed counting down), holding the remote at the gateway
produced no steady red and no new `15001` object. The remote then joined
through the app's add-accessory flow. The APK shows that flow sends only the
CoAP above (no other pairing call exists in the app), and it differs from the
failed attempt in the `9064` target group and the 4-press-then-hold gesture.
Whether that is the whole difference is **not yet verified**: the combination
has not been tried over pure CoAP without the app (the remote was not reset
again).
pytradfri can then list/reassign it (groups), but it cannot *initiate* the
join.

### 2. Touchlink (ZLL) direct bind — *not* manageable via the gateway

Holding the accessory **≤5 cm from a powered bulb** and doing the 10 s hold
performs a **touchlink** bind: the accessory links **directly to that one
bulb** and acquires the network key from it. The bulb then responds to the
remote — but:

- The coordinator (gateway) is **not** told a device joined, so the accessory
  does **not** appear in `15001`.
- Because the IKEA app and this library both read `15001`, **neither can list
  or reassign it.** There is no CoAP resource for touchlink bindings.

This failure mode has been seen: an E1743 touchlinked to a bulb worked
physically, yet `GET 15001` stayed at its prior count
with no controller object. The fix to make it manageable is to move it onto the
gateway:

1. **Factory-reset the accessory** — press the pairing button **4× within 5 s**
   (LED blinks ~3×). This clears the touchlink bind so it can join fresh.
   (4 presses = reset is a frequent point of confusion; a *single long hold* is
   pair, *4 short presses* is reset.)
2. Do the **gateway-join** procedure above.

> Caveat: IKEA's own E1743 printed manual documents only the
> hold-near-the-device (touchlink) method, and recent IKEA Home smart app
> versions have dropped the standalone on/off switch from the add-accessory
> list. The CoAP gateway-join above is expected to work (see the caveat in
> section 1), but expect the app UI to be inconsistent about it. deCONZ/ZHA/Z2M users commission the same switch
> by putting the coordinator in pairing mode and 4×-pressing near it.

## Firmware / OTA (read-only findings)

Documented so nobody re-probes a dead end. **`pytradfri` deliberately exposes no
"push an image" API, because the gateway has none.**

- `15011/9034` (`ATTR_OTA_UPDATE`, "UpdateFirmware") is a **PUT** (GET → `4.05`; the
  traced handler posts the internal apply/control message). It takes **no image and
  no URL**. A feed check is instead triggered by a reboot or by PUT on
  `9023`/`9032`/`9059` — `9034` does not cause a feed fetch.
- Device OTA is driven entirely inside the gateway: the OTA worker fetches
  `http://fw.ota.homesmart.ikea.net/feed/version_info.json`
  (`URL_OTA_FW` in `const.py`) and serves matching images to devices over the
  Zigbee OTA Upgrade cluster. There is no per-device "update to this image"
  CoAP endpoint; `15001/<id>/9054` only reports state.
- Gateway OTA state lives in `15011/15012`: `9066` ota-type, `9054` state,
  `9055` progress.

A deeper reverse-engineering effort on the gateway's own firmware image (can it
be made to flash a **non-IKEA** Zigbee device via a crafted feed?) has been
done separately. Short version: feed transport is HTTPS pinned to Amazon Root
CA 1, the feed host/HTTPS flag is cloud-locked in NVM with no local CoAP
writer, and `9034` has no URL override — so there is no software lever from
the CoAP side. Use a USB Zigbee coordinator + Zigbee2MQTT/ZHA to flash
non-IKEA devices.

## CoAP response / method codes

Methods: `0.01 GET`, `0.02 POST`, `0.03 PUT`, `0.04 DELETE`.

Common responses: `2.01 Created`, `2.04 Changed`, `2.05 Content`,
`4.00 Bad Request`, `4.01 Unauthorized`, `4.02 Bad Option` (often a malformed
body), `4.04 Not Found`, `4.05 Method Not Allowed` (e.g. GET on a POST-only
resource like `9034`), `4.06 Not Acceptable`, `5.01 Not Implemented`,
`5.05 Proxying Not Supported`.

See RFC 7252 for the full table. For a community coap-client cookbook (bulbs,
colours, plugs, blinds, air purifiers) see
<https://github.com/glenndehaan/ikea-tradfri-coap-docs>.
