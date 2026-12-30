### Device info ###
`devices/<codename>.json`, on the `cnb` branch only. Add it once per device and edit it only when something changes.
```
{
  "response": [
    {
      "maintainer": "Name (nickname)",
      "currently_maintained": true/false,
      "oem": "OEM",
      "device": "Device Name",
      "forum": "https://forum link",
      "chat": "https://t.me/ link of the device's group",
      "firmware": "https://firmware link",
      "paypal": "https://donation link",
      "github": "GitHub Username",
      "initial_installation_images": [
        "img files to be flashed before sideloading Synkaeon's zip"
      ],
      "image_links": {
        "boot.img": "https://link of that image"
      },
      "extra_images": [
        "Additional img files that can be flashed"
      ]
    }
  ]
}
```

`device` is the name without the OEM, such as `11T`. Write `POCO` and `REDMI` in capitals. `image_links` is optional: the website links the images listed there in its Recovery tab. `chat` is optional: posts link it next to the Synkaeon chat.

### Build info ###
`builds/<codename>.json`, on `cnb` for builds with Google Apps and on `cnb-vanilla` for builds without.
Every build generates it as `out/target/product/<codename>/<codename>.json`: copy it here, fill in `download` and push.
```
{
  "response": [
    {
      "filename": "Synkaeon-17.0-<date>-<codename>-<version>-Official.zip",
      "download": "https://direct download link",
      "timestamp": 0000000000,
      "md5": "abcdefg123456",
      "sha256": "abcdefg123456",
      "size": 123456789,
      "version": "<version>",
      "buildtype": "user/userdebug/eng"
    }
  ]
}
```
Some files from 1.0 also have the maintainer and links. Ignore that: new ones only have the lines above.

### Changelog ###
`changelogs/<codename>.txt`, shown by the Updater as plain text, so no Markdown.
```
Synkaeon <version>, first official release

Highlights:
==============================
- What's new in this version
- Linux <kernel version> kernel

Notes:
==============================
- Coming from another ROM: back up your files, then format data.
- Firmware: included, or the version needed
- Google Apps are included, do not flash GApps.
- Known issues, if any
- Report bugs with a log in https://t.me/SynkaeonChat

Mirrors:
==============================
- <site>: <link>
```

`Mirrors` is optional: leave it out if there are none, and keep a maintainer's links if there are.

### Picture ###
`images/<codename>.webp`, the phone on a transparent background, under 150 KB. Add it once per device.

### Pull requests ###
| | New device | Update |
|---|---|---|
| `builds/<codename>.json` | the file your build made, plus `download` | the same, replacing the old one |
| `changelogs/<codename>.txt` | yes | yes |
| `devices/<codename>.json` | yes | only if a link or the maintainer changed |
| `images/<codename>.webp` | yes | no |

One commit per release, titled `<codename>: Synkaeon <version> initial release` or `<codename>: Synkaeon <version> update`, with only the files of that device.

Telegram and Discord get a post when a newer build with a download link is pushed. Each build is posted once: the `announced` branch lists what was posted, so fixing or force pushing an update does not post it again.
