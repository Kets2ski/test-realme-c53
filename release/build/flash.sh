#!/bin/bash
# Realme C53 (RMX3760) - Flash KernelSU Boot Image (Android 13 / 5.4.254)

set -e

echo "============================================"
echo "Realme C53 A13 KernelSU Flash Tool"
echo "============================================"
echo ""

adb get-state >/dev/null 2>&1 || { echo "[ERROR] No device detected. Enable USB debugging and connect."; exit 1; }

echo "[1/4] Rebooting to fastboot..."
adb reboot bootloader
sleep 5

echo "[2/4] Testing boot image (fastboot boot)..."
fastboot boot kernelsu_patched_boot.img
echo ""
read -r -p "Did the device boot and work (display, touch, WiFi)? (y/N): " confirm
if [ "$confirm" != "y" ] && [ "$confirm" != "Y" ]; then
    echo "Cancelled. Force reboot phone to return to stock boot."
    exit 0
fi

echo "[3/4] Flashing to both slots..."
fastboot flash boot_a kernelsu_patched_boot.img
fastboot flash boot_b kernelsu_patched_boot.img

echo "[4/4] Rebooting..."
fastboot reboot

echo ""
echo "Done! Install Manager APK if needed:"
echo "  adb install apk/KernelSU_Next.apk"
