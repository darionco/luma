# Luma on the Unihertz Titan 2 Elite

Luma runs on the Titan 2 Elite from a microSD card. The phone keeps Android on
its internal storage and on boot slot a; Luma's kernel goes into boot slot b.
This guide is for people comfortable with a terminal.

This is the **Titan 2 Elite** with the MediaTek MT6878. Other Titan models use
different chips and will not start this kernel.

## What Luma never touches

Luma writes only `boot_b`, and the boot-slot record in `misc`. Never flash,
erase or format any other partition. In particular, these hold the phone's own
radio calibration and identity (its IMEI) and cannot be recreated:

`nvram`, `nvdata`, `nvcfg`, `protect1`, `protect2`, `proinfo`

The bootloader also checks `boot_a`, `init_boot_a`, `dtbo_a`, `vbmeta_a` and
`vendor_boot_a` and stops if they are not Unihertz's own, so the Android boot
chain on slot a stays as shipped. Luma reads the `vendor` and `nvdata`
partitions (read-only) on first boot to copy the Wi-Fi, Bluetooth and speaker
firmware.

## What you need

- A Titan 2 Elite with stock Android, and a USB-C data cable
- A microSD card of 16 GB or more; everything on it is erased
- A computer running macOS or Linux with `adb`, `fastboot` and `zstd`
- The Luma files published for this device: the system image for the card
  (`luma-titan2e-*.zst`), the kernel for `boot_b` (`boot.bin`) and `SHA256SUMS`

## Step 1. Check the files

```
shasum -a 256 -c SHA256SUMS
```

Every file must report `OK`. Never flash a boot image that fails this check.

## Step 2. Unlock the bootloader

Unlocking erases the phone. If your bootloader is already unlocked, skip to
Step 3. In Android, open Settings → About phone and tap Build number seven
times, then turn on Developer options → OEM unlocking and USB debugging.
Connect the phone and run:

```
adb reboot bootloader
fastboot flashing unlock
```

The phone asks for confirmation for only a few seconds: press **Volume Up**.
Then run `fastboot reboot` and let Android start. Unlocking resets the phone: go
through Android's setup again, then turn Developer options and USB debugging
back on before Step 4.

## Step 3. Write the microSD card

Find the card's device with `lsblk` (Linux) or `diskutil list` (macOS) before
and after inserting it; here it is `/dev/sdX`. Write the system to it:

```
zstd -dc luma-titan2e-nightly.zst | sudo dd of=/dev/sdX bs=4M conv=fsync status=progress
```

Put the card in the phone. On first start, Luma grows its partition to fill the
card.

## Step 4. Install the Luma kernel

With Android running and USB debugging on:

```
adb reboot bootloader
fastboot devices
fastboot getvar current-slot
```

The phone has no button combination for fastboot, so `adb reboot bootloader`
from Android is the way in. `current-slot` must say `a`: Android runs from slot
a and Luma goes into slot b. If it says `b`, stop here; installing on such a
phone would write over Luma's own slot. Then:

```
fastboot flash boot_b boot.bin
fastboot set_active b
fastboot reboot
```

## Step 5. First start

Luma starts from the card and shows the lock screen. On the first start, Luma
copies the Wi-Fi, Bluetooth and speaker firmware from the phone's own
partitions. Once Luma has reached the lock screen, it marks slot b as booted
successfully, so a later failed start falls back to Android on slot a instead
of burning slot-b retries.

## Switching between Luma and Android

To start Android, run this in Luma. It tells the bootloader to use slot a next
and restarts the phone:

```
sudo luma-titan2e-boot-android
```

To come back to Luma, start Android with USB debugging on and run:

```
adb reboot bootloader
fastboot set_active b
fastboot reboot
```

From a running Luma you can also reach the fastboot mode of the bootloader
directly:

```
systemctl reboot --reboot-argument=bootloader
```

Check that both directions work on your phone before you rely on them.

## If something goes wrong

- Until Luma has reached its lock screen once, a failed start counts against
  slot b, and the bootloader starts Android on slot a after a few attempts.
- If a Luma update fails to start twice, the previous system starts instead.
- Never flash or erase any partition other than `boot_b`, never relock the
  bootloader, and never change `vbmeta`, `dtbo` or `vendor_boot`.
