---
name: recover-card-photos
description: Recovers photos from a corrupt, unreadable or accidentally formatted SD card or USB stick with ddrescue, PhotoRec and TestDisk, without writing to the card, and sorts them into folders by capture date. Use when a card says it is corrupt or unreadable, the computer offers to format or initialize it, or photos or videos on a camera card have been deleted or lost.
---

# Recover photos from a card

The photos are usually still on the card. Anything that writes to it can lose them.

- Stop using the card: no more photos, not even to test it.
- Never format, initialize or erase it, whatever the computer offers.
- Never write to it. Recovered files, images, logs and temporary files go to a different disk.
- Never run a repair tool on it before the files are recovered (fsck, Disk Utility First Aid, chkdsk). Repairs write.
- If the card has a lock switch, have the user lock it before inserting it.

**If the card may be physically failing** (I/O errors, very slow or stalled reads, the device disappearing and coming back), stop and tell the user to take it to a data recovery professional. Every further read can finish it off.

Explain each step in plain English. Claude can't type a `sudo` password or drive these menu programs, so give the user the `sudo` commands to run in their own terminal.

## 1. Identify the card

macOS: `diskutil list`, then `diskutil info /dev/diskN`. Don't list only external disks; don't assume the card shows as one.

Linux: `lsblk -o NAME,SIZE,MODEL,TRAN,RM,RO,FSTYPE,LABEL,MOUNTPOINTS`

Tell the user the device path, size and name, and wait for them to say it is the card before any command touches it. If in doubt, have them remove the card and list again. Device names change on replug and reboot, so check again after either.

Unmount without ejecting: `diskutil unmountDisk /dev/diskN` on macOS, `umount` for each mounted partition on Linux. On Linux, also `sudo blockdev --setro /dev/sdX`.

## 2. Install

macOS: `brew install testdisk ddrescue exiftool` (PhotoRec comes with `testdisk`).

Debian and Ubuntu: `sudo apt install testdisk gddrescue libimage-exiftool-perl`. The package is `gddrescue`; the command is `ddrescue`.

## 3. Image the card

Pick a new folder `OUT` on another disk. Check with `df -h` that it has room for the image (the card's full size) plus the recovered files (allow the same again). A FAT32 destination can't hold a file over 4 GB. In commands the user runs, write the real path in place of `$OUT`: their terminal doesn't have the variable.

Use `ddrescue`, not `dd`: it records bad areas, can resume, and won't write to a device unless forced. The order is **input (the card), output (the image file), mapfile**. Show the user the filled-in command and have them confirm both ends. Never add `-f` / `--force`.

```bash
sudo ddrescue -n /dev/rdiskN "$OUT/card.img" "$OUT/card.map"   # Linux: /dev/sdX
sudo chown -R "$(id -un)" "$OUT"
```

Use the whole card (`rdisk4`, not `rdisk4s1`). If ddrescue can't tell the size of a macOS raw device, add `--size=<bytes from diskutil info>`. If it reports read errors, stop and let the user choose between working with what was copied and a professional. More passes mean more reads of a weak card.

With no room for an image, say what is at risk (every attempt reads the card again) and, if the user agrees, run PhotoRec on the device itself: `sudo photorec /log /d "$OUT/recup_dir" /dev/rdiskN`.

## 4. Recover with PhotoRec

PhotoRec only reads its source. It finds files by their content, so original names and folders are lost.

```bash
cd "$OUT" && sudo photorec /log /d "$OUT/recup_dir" /cmd "$OUT/card.img" partition_none,wholespace,search
```

Output goes to `recup_dir.1`, `recup_dir.2` and so on. If it stops to ask something, or the user prefers the menus, run `photorec card.img`: pick the media and partition, Search, filesystem type "Other" (unless ext2/3/4), Whole, then the destination folder. Leave the file types at their defaults so raw and video formats aren't missed by a hand-picked list.

**When names and folders matter**, run `testdisk "$OUT/card.img"` too: Analyse, find the partition, press `p`. If the files are listed, copy them out to `OUT`. Don't choose Write or any boot sector or FAT repair on `card.img`. A repair the user wants is tried on a second copy of the image.

## 5. Sort by capture date

Sort on the EXIF capture date. File dates are unreliable: PhotoRec sets them from metadata only when it finds some, and otherwise they are the time of recovery.

PhotoRec ran as root, so have the user run `sudo chown -R "$(id -un)" "$OUT"` again first.

```bash
exiftool -r -o . -if '$DateTimeOriginal' '-FileName<DateTimeOriginal' \
  -d "$OUT/by-date/%Y-%m-%d/%%f%%-c.%%e" "$OUT"/recup_dir.*
```

`-o .` makes it copy rather than move. Files without a capture date (often videos and damaged files) stay in `recup_dir.*`.

## 6. Report

Count the files sorted and left undated, and open a sample to check they display. Expect duplicates, thumbnails (`t*.jpg`), broken or partial files, and old photos deleted long ago. Delete nothing; let the user decide. Keep the card untouched until they have checked their photos and backed them up.
